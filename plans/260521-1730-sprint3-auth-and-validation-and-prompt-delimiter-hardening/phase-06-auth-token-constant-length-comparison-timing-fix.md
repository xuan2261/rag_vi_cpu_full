# Sprint 3 Phase 06 — Auth Token Constant-Length Comparison Timing Fix

**Created:** 2026-05-21
**Status:** pending
**Priority:** Medium (best-effort timing oracle)
**Closes:** A-M-5
**TDD:** Yes

<!-- red-team 2026-05-21: structural test replaces flaky timing; constant_time_equal helper -->

## Context Links

- Defect: `core/auth.py:88-94` — length-mismatch path runs ONE `compare_digest`; correct-length runs TWO. Decoy mitigates inter-length timing but not the additional Python-level branch.
- Real function name: `require_admin` (`core/auth.py:57`) — **NOT** `is_admin`.
- Existing constant `MAX_TOKENS` lives in `core/config_values.py:103` and refers to LLM completion length. Rename the new auth constant to **`MAX_ADMIN_TOKEN_LEN`** to avoid name collision.
- `require_admin` has 13 import sites across the codebase, but signature is unchanged so callers are unaffected by this phase.

## Overview

Token-length leakage via response timing. Attacker sends `Bearer ` + N×'a' for N in {1, 16, 32, ...}, times each 401/403, narrows token length to ±1. Combined with TLS-absent LAN deploy + low jitter → reduces brute-force keyspace.

Fix: pad input to fixed buffer length first, then run exactly ONE `compare_digest`. No early branching on length.

The verification is done with a **structural test** (AST-based) instead of a wall-clock timing test, because timing tests are inherently CI-flaky and tend to be tagged/skipped → effectively dead.

## Key Insights

- Truncate input to `MAX_ADMIN_TOKEN_LEN` (256 chars) BEFORE comparing.
- Pad to exactly that length (e.g. with NUL bytes).
- One `compare_digest` covers padded buffers.
- Constant work regardless of input length.
- Wrap in helper `constant_time_equal(presented, expected, max_len)` so the property is tested in isolation.

## Requirements

### Functional
- Token comparison runs in O(`MAX_ADMIN_TOKEN_LEN`) regardless of input length.
- Wrong-length tokens take same control-flow path as right-length wrong tokens.
- Empty token, oversized token, correct token all path through identical work.

### Non-functional
- Latency overhead: < 100µs (negligible vs network).
- No regression on existing auth tests.
- No flaky timing test in the suite — verification is **structural** (deterministic, CI-safe).

## Architecture

```
BEFORE
─────
def require_admin(presented: str) -> bool:
    expected = config.admin_token
    if len(presented) != len(expected):
        # decoy compare against zeros
        compare_digest(presented, "0" * len(presented))
        return False
    return compare_digest(presented, expected)

AFTER
─────
MAX_ADMIN_TOKEN_LEN = 256

def constant_time_equal(presented: str, expected: str, max_len: int = MAX_ADMIN_TOKEN_LEN) -> bool:
    """Truncate + pad both inputs to exactly max_len, run ONE compare_digest."""
    pres = (presented or "")[:max_len].ljust(max_len, "\x00")
    exp  = (expected  or "")[:max_len].ljust(max_len, "\x00")
    match = compare_digest(pres, exp)
    # Length-equality check AFTER compare_digest does not leak timing
    # (compare_digest already ran for full max_len).
    return match and len(presented or "") == len(expected or "")

def require_admin(presented: str) -> bool:
    return constant_time_equal(presented, config.admin_token)
```

`require_admin` keeps its signature; 13 import sites unchanged.

## Related Code Files

**Modify:**
- `core/auth.py` (add `constant_time_equal`, refactor `require_admin` body, define `MAX_ADMIN_TOKEN_LEN`).

**Tests (NEW — 4 files):**
- `tests/test_auth_constant_time_structure.py` — STRUCTURAL (AST-based) test, replaces flaky timing test.
- `tests/test_auth_token_oversized_input_rejected.py`
- `tests/test_auth_token_short_input_rejected.py`
- `tests/test_auth_token_correct_token_accepted.py`

## Implementation Steps (TDD)

### Step 1 — Failing structural test
1. `tests/test_auth_constant_time_structure.py`:
   ```python
   import ast, inspect
   import core.auth as auth_mod

   def test_require_admin_has_no_length_branch():
       src = inspect.getsource(auth_mod.require_admin)
       tree = ast.parse(src)
       compare_digest_calls = []
       length_branches = []
       for node in ast.walk(tree):
           if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
              and node.func.id == "compare_digest":
               compare_digest_calls.append(node)
           if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
               left = node.test.left
               if isinstance(left, ast.Call) and isinstance(left.func, ast.Name) \
                  and left.func.id == "len":
                   length_branches.append(node)
       # Either require_admin delegates to constant_time_equal (recommended),
       # or it inlines exactly one compare_digest with no len-comparison If branch.
       assert len(length_branches) == 0, \
           "require_admin must not branch on len(...) — leaks timing"
   ```
2. Add a parallel test for `constant_time_equal` itself: assert exactly one `compare_digest` call AND no `len(presented) <op> len(expected)` `If` branch in its body.
3. Run → MUST fail (current `require_admin` body has the asymmetric length-branch).

### Step 2 — Implement `constant_time_equal` helper
1. Add `MAX_ADMIN_TOKEN_LEN = 256`.
2. Add `constant_time_equal(presented, expected, max_len)`.
3. Refactor `require_admin` to delegate.
4. Run structural test → MUST pass.

### Step 3 — Functional regression tests
1. `test_auth_token_correct_token_accepted` — happy path.
2. `test_auth_token_short_input_rejected` — short token returns False.
3. `test_auth_token_oversized_input_rejected` — 1024-char token doesn't accidentally match.
4. Edge: `test_auth_token_empty_input_rejected` (covered inside short-input file).
5. Run → MUST pass.

### Step 4 — Document
1. Code comment near constant: "MAX_ADMIN_TOKEN_LEN bounds the constant-time work; tokens longer than this can't be admin tokens by definition."
2. Document `HVHQ_ADMIN_TOKEN` length recommendation (≥32, ≤256) in INSTALLATION.md.

## Todo List

- [ ] Structural test written, failing
- [ ] Functional tests written
- [ ] `MAX_ADMIN_TOKEN_LEN` and `constant_time_equal` added
- [ ] `require_admin` delegates to helper
- [ ] All tests pass
- [ ] Comment + docs added
- [ ] Existing `tests/test_auth_token_edge_cases.py` still green
- [ ] 13 `require_admin` import sites confirmed unchanged

## Success Criteria

- All 4 tests pass deterministically (no `@pytest.mark.timing` skip).
- Existing auth tests unchanged.
- AST inspection confirms zero len-comparison `If` branches in either `require_admin` or `constant_time_equal`.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Future refactor reintroduces a length branch | Medium | Medium | Structural AST test in CI catches it on PR |
| `MAX_ADMIN_TOKEN_LEN=256` too short for future longer tokens | Low | Low | 256 covers HVHQ admin tokens (random hex/base64, recommended ≥32, max ≤256). Tokens longer than 256 (e.g., long-claim JWTs) are NOT supported — bump only after auditing payload sources. |
| ljust with NUL byte interacts oddly with bytes vs str | Low | Medium | Test with both; current `compare_digest` handles strings; tests cover both code paths |

## Security Considerations

- Best-effort fix; LAN-no-TLS still allows network-side timing observation; acceptable trade-off in this deploy.
- Documentation explicitly says "best effort, recommend HTTPS proxy for full mitigation."
- Structural test prevents regression by codifying the property in code-shape, not in flaky wall-clock measurement.

## Next Steps

- Phase 07 verification.
