---
phase: 2
title: Prompt Citation Contract
status: completed
priority: P1
effort: "0.5h"
---

# Phase 2: Prompt Citation Contract

## Overview
Remove placeholder citation syntax from prompts so Qwen3 never sees `[n]` or `[n1]` as output examples.

## Requirements
- Functional: prompts instruct numeric citations only, for example `[1]`, `[2]`.
- Non-functional: keep Qwen3 prompt compact enough for existing budget tests.

## Architecture
Prompt contract is enforced in `system_prompt_qwen3.txt` and `prompts/templates.yaml`. Template response shape is unchanged.

## Related Code Files
- Modify: `system_prompt_qwen3.txt`
- Modify: `prompts/templates.yaml`
- Modify: `tests/test_streaming_final_render.py`

## Implementation Steps
1. Replace literal placeholder citation instructions with numeric citation wording.
2. Keep examples using concrete `[1]`, `[2]`.
3. Add tests that fail if prompt/template files contain placeholder citation regex.

## Success Criteria
- [x] No placeholder citation remains in Qwen3 prompt/templates.
- [x] Prompt still contains `/no_think`, focus guard, object separation, and condition extraction rules.
- [x] Prompt tests pass.

## Risk Assessment
Over-short prompts can reduce compliance. Mitigation: keep explicit examples and regression tests.
