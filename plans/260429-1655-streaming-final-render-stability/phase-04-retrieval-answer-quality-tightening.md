---
phase: 4
title: Retrieval Answer Quality Tightening
status: completed
priority: P2
effort: 2h
---

# Phase 4: Retrieval Answer Quality Tightening

## Overview

Reduce context noise for the known failing query classes and reinforce prompt rules that separate list numbering from source citations.

## Implementation Steps

1. Keep only relevant Điều 7 subsection for ngoại ngữ/CNTT exemption queries.
2. Exclude voluntary học bù/học tăng cường context from compulsory retake queries.
3. Exclude unrelated violation/graduation policy context from course-exam eligibility queries.
4. Preserve giảng viên-only and các khoa giảng viên scope filtering.
5. Update prompts so `[n]` is source citation only, never list numbering.

## Success Criteria

- [x] CNTT and ngoại ngữ answers use only relevant exemption context.
- [x] Thi lại answers do not mention voluntary fee context unless asked.
- [x] Prompt tests retain Qwen3 compactness and citation rules.
