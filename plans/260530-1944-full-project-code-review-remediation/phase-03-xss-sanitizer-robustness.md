---
phase: 03
title: "XSS sanitizer robustness"
status: complete
priority: P1
effort: 3-4h
dependencies: []
---

# Phase 03 — XSS sanitizer robustness

Finding: **H5 (HIGH)**. Decision (user 2026-05-30): **regex-only is the production path; do NOT add the `bleach` dependency.**

## Overview
`core/output_safety.py` prefers `bleach` when present, else a regex fallback. **bleach is NOT in any requirements*.txt** (verified, grep exit 1), so production runs the regex fallback — and that is the intended state on this offline-CPU tool. The fallback's event-handler regex requires leading whitespace (`\s+on[a-z]+`), so `<img src=x/onerror=alert(1)>` (handler glued to a `/`) slips through. Frontend DOMPurify is the real second line of defense; the server regex is hardened to be the authoritative server boundary.

**Reviewer conflict resolved (user decision):** the security-adversary reviewer (F6) argued bleach should be made REQUIRED (allowlist > denylist). The scope-critic (F5) argued regex-only, no new dependency on an offline tool. User chose **F5**: harden the regex as the production path, keep bleach strictly optional (used only if already present). The residual denylist-vs-allowlist risk is accepted in writing here, with client-side DOMPurify as the complementary defense-in-depth layer.

## Requirements
- Hardened regex is the authoritative server sanitizer (bleach NOT required, NOT added to requirements).
- Sanitizer neutralizes event handlers even without leading whitespace (e.g. after `/`, `"`, `'`).
- Unclosed dangerous tags are handled: an unclosed `<svg onload=...>` (no `</svg>`) must still have its handler stripped — `_SVG_TAG_RE` (`:45-48`, requires closing tag, DOTALL) will NOT match it, so the event-handler regex is the sole defense for that vector and must catch it.
- Self-closing/void dangerous tags are handled.
- Both code paths are tested: bleach-absent (production) AND bleach-present (defensive, in case an environment has it).

## Architecture
Data flow: LLM answer / chunk text → `sanitize_answer()` → client. `output_safety.py:16-21` selects path at import; `:37-40` is the event-handler regex. Harden `_EVENT_HANDLER_RE` so `on...=` is stripped when preceded by `/`, `"`, `'`, or tag boundaries — not only `\s+`. bleach branch left intact but unused in prod.

## Related Code Files
**Modify:**
- `core/output_safety.py:37-40` — broaden `_EVENT_HANDLER_RE` to match handlers without leading whitespace (e.g. `(?:^|[\s/"'])on[a-z]+\s*=`), preserving safe attributes.
- `core/output_safety.py:33-36` — confirm `_SELF_CLOSING_BLOCK_RE` covers the `<img .../onerror>` shape; add `img`/`svg` self-closing handler stripping if needed.
**Do NOT modify:**
- `requirements.txt` — do not add `bleach` (explicit user decision).
**Read for context:**
- `core/output_safety.py:16-21` (bleach import guard — keep), `:23-32` (block-tag regexes), `:41-48` (protocol/SVG regexes — note `_SVG_TAG_RE` only matches CLOSED svg).
**Create:**
- `tests/test_output_sanitizer_xss_vectors.py`

## Implementation Steps
1. **(TDD first)** Write `tests/test_output_sanitizer_xss_vectors.py`:
   - `test_strips_onerror_without_leading_space` — input `<img src=x/onerror=alert(1)>` → output has no `onerror`.
   - `test_strips_onload_after_quote` — `<svg onload=alert(1)>` and `<x a="b"onmouseover=alert(1)>` → no handler.
   - `test_strips_handler_on_unclosed_svg` — input `<svg onload=alert(1)>` with NO closing tag → handler stripped (guards the gap that `_SVG_TAG_RE` can't cover).
   - `test_preserves_allowed_tags` — `<b>x</b>` survives.
   - `test_preserves_prose_with_on_word` — plain prose `"toggle on=true in config"` is NOT corrupted (negative test for over-greedy match).
   - Run the vector tests under BOTH paths via `monkeypatch` on `_BLEACH_AVAILABLE`: `test_vectors_with_regex_fallback_path` (force False — the production path) and `test_vectors_with_bleach_path` (force True only if bleach importable; else skip).
   Run → regex-fallback cases fail.
2. Harden `_EVENT_HANDLER_RE` (and self-closing block regex if the img/svg vector needs it). Keep allowed tags intact.
3. Do NOT touch `requirements.txt`.
4. Run `pytest tests/test_output_sanitizer_xss_vectors.py -v` → green (regex path mandatory; bleach path if available).

## Todo List
- [ ] Write failing XSS vector tests (regex path mandatory, bleach path conditional)
- [ ] Harden event-handler regex (handles `/`,`"`,`'` separators)
- [ ] Verify/strengthen self-closing + unclosed dangerous-tag handler stripping
- [ ] Add prose negative test (no over-strip)
- [ ] Green tests
- [ ] (NOT doing: add bleach dependency — explicit user decision)

## Success Criteria
- The regex (production) path strips all new vectors incl. unclosed `<svg onload>`; allowed tags + plain prose preserved; full suite green. bleach path also passes where bleach is importable.

## Risk Assessment
- **Likelihood Med / Impact Med:** an over-greedy handler regex could corrupt legitimate text containing `on...=` (e.g. prose "...on=true..."). Mitigation: anchor the match to a tag-attribute boundary; `test_preserves_prose_with_on_word` guards it.
- **Accepted residual (user decision):** a denylist regex is parser-differential-prone (nested/mutation payloads like `<scr<script>ipt>` are a class a single regex can't fully cover). Accepted because (a) this is an offline-CPU tool where adding `bleach` increases install surface, and (b) client-side DOMPurify is the complementary allowlist layer. Documented, not silently ignored.
