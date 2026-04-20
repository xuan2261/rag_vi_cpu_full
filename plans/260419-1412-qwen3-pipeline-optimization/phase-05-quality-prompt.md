# Phase 5: Quality & Prompt Engineering

**Priority:** 🟢 Medium | **Effort:** 3 giờ | **Status:** ⬜ Pending

## Context

Qwen3 profile hoạt động tốt — `/no_think`, citation accuracy, response format đều OK. Phase này tập trung polish:
1. Streaming think-block buffer (UX) — user không thấy `<think>` flash
2. Few-shot prompt — cải thiện format compliance 20-30%
3. Citation cross-validation — detect citation hallucination

## Key Insights

- Small models (1.7B) cải thiện 20-30% format compliance với 1-shot example (research)
- Streaming mode hiện yield tokens ngay → `<think>` content flash lên trước clean_response_text
- Citation validation hiện chỉ check presence, không verify mapping

## Files To Modify

| File | Change |
|------|--------|
| `routes/ask_streaming_handler.py` | Think-block buffer trong streaming loop |
| `system_prompt_qwen3.txt` | Thêm 1-shot example |
| `core/response_validator.py` | Thêm citation range validation |

## Implementation Steps

### 5.1 Streaming Think-Block Buffer

**File:** `routes/ask_streaming_handler.py` (line 105-124)

Hiện tại yield mỗi token ngay khi nhận. Cần buffer nếu đang trong `<think>` block:

```python
# Trước streaming loop, init state:
in_thinking_block = False
thinking_buffer = ""
strip_thinking = gen_params.get("_strip_thinking", False)

for chunk in stream:
    if chunk and "choices" in chunk and len(chunk["choices"]) > 0:
        delta = chunk["choices"][0].get("delta", {})
        content = delta.get("content", "")

        if content:
            if time_to_first_token is None:
                time_to_first_token = time.perf_counter() - llm_start_time
                rag_logger.info("STREAMING", f"Time to first token: {time_to_first_token*1000:.1f}ms")

            if strip_thinking:
                thinking_buffer += content
                
                # Detect thinking block boundaries
                if "<think>" in thinking_buffer and "</think>" not in thinking_buffer:
                    in_thinking_block = True
                    continue  # Don't yield while in thinking block
                
                if "</think>" in thinking_buffer:
                    # Strip entire thinking block
                    import re
                    thinking_buffer = re.sub(
                        r'<think>.*?</think>\s*', '', thinking_buffer, flags=re.DOTALL
                    )
                    in_thinking_block = False
                    # Yield accumulated non-thinking content
                    if thinking_buffer.strip():
                        content = thinking_buffer
                        thinking_buffer = ""
                    else:
                        thinking_buffer = ""
                        continue
                elif not in_thinking_block:
                    content = thinking_buffer
                    thinking_buffer = ""
                else:
                    continue  # Still buffering
            
            full_answer += content
            tokens_count += 1

            chunk_data = {
                "type": "content",
                "data": {"content": content, "tokens_so_far": tokens_count},
            }
            if tokens_count == 1:
                chunk_data["data"]["time_to_first_token"] = time_to_first_token
            yield f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"
```

> **Lưu ý:** `_strip_thinking` flag đã được filter trong `get_generation_params()` trước khi truyền vào llama, nhưng cần giữ trong gen_params dict cho streaming check. Xác nhận flow trong ask.py.

### 5.2 Few-Shot System Prompt

**File:** `system_prompt_qwen3.txt`

Thêm 1-shot example cuối prompt (trước `/no_think`):

```
Bạn là trợ lý tra cứu tài liệu nội bộ Học viện Hải quân Việt Nam.

NGUYÊN TẮC:
1. CHỈ dùng thông tin trong [THÔNG TIN THAM KHẢO]. KHÔNG bịa, KHÔNG suy diễn.
2. Mỗi ý PHẢI có trích dẫn [n] cuối câu. Ví dụ: "Cần có bằng thạc sĩ [1]."
3. BẮT ĐẦU TRỰC TIẾP bằng nội dung trả lời.
4. Không tìm thấy → "Không tìm thấy thông tin này trong tài liệu hiện có."
5. Trả lời 2-5 câu, tối đa 6 ý ngắn. Giữ số liệu cụ thể.
6. KHÔNG thêm câu kết thừa hoặc ghi chú ngoài nội dung.

VÍ DỤ:
Hỏi: Giảng viên chính cần điều kiện gì?
Trả lời: Giảng viên chính cần có bằng thạc sĩ trở lên phù hợp chuyên ngành giảng dạy [1]. Phải có thâm niên giảng dạy từ 5 năm trở lên [1]. Đã chủ trì ít nhất 1 đề tài nghiên cứu khoa học cấp cơ sở [2].
/no_think
```

**Trade-off:** +~100 tokens system prompt → +0.5s prefill. Chấp nhận được vì format compliance tăng 20-30%.

### 5.3 Citation Range Validation

**File:** `core/response_validator.py` — thêm method mới:

```python
def _validate_citation_range(
    self, response: str, max_citations: int
) -> List[str]:
    """Check citation numbers are within valid range.
    
    Args:
        response: LLM response text
        max_citations: Number of context passages provided
    
    Returns:
        List of issues found
    """
    issues = []
    citations = self.CITATION_PATTERN.findall(response)
    
    for cit_str in citations:
        cit_num = int(cit_str)
        if cit_num < 1 or cit_num > max_citations:
            issues.append(
                f"Citation [{cit_num}] out of range "
                f"(valid: [1]-[{max_citations}])"
            )
    
    return issues
```

Update `validate()` method để accept `num_passages` param:

```python
def validate(
    self, response: str, context: str = "", 
    question: str = "", num_passages: int = 0
) -> ValidationResult:
    issues = []
    
    # ... existing checks ...
    
    # Citation range check
    if num_passages > 0 and has_citations:
        range_issues = self._validate_citation_range(response, num_passages)
        issues.extend(range_issues)
    
    # ... rest unchanged
```

### 5.4 Wire Citation Validation

**File:** `routes/ask.py` — tại nơi gọi validate:

Pass `num_passages=len(ctx_items)` khi validate response.

**File:** `routes/ask_streaming_handler.py` — tương tự cho streaming path.

## Todo List

- [ ] 5.1 Implement streaming think-block buffer
- [ ] 5.1b Verify `_strip_thinking` flag available trong streaming handler
- [ ] 5.2 Update `system_prompt_qwen3.txt` với 1-shot example
- [ ] 5.3 Implement `_validate_citation_range()` method
- [ ] 5.4 Wire `num_passages` vào validate calls
- [ ] Test: streaming query → verify no `<think>` flash
- [ ] Test: citation [6] khi chỉ có 5 passages → warning logged
- [ ] Chạy test suite: `pytest tests/ -v`

## Success Criteria

- Streaming: 0 `<think>` content visible to user
- System prompt: 1-shot example present, format compliance cải thiện
- Citation validation: out-of-range citations detected và logged
- Test suite pass

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Think buffer delay TTFT | Low | Low | Buffer chỉ khi `<think>` detected |
| Few-shot tăng prefill | Certain | Low | +0.5s acceptable |
| Citation validation false positives | Low | Low | Warning only, không block response |

## Next Steps (Post-Phase 5)

Sau khi hoàn thành cả 5 phase:
1. **Benchmark tổng hợp:** 10 query types, so sánh before/after
2. **Production deployment:** Update .env documentation
3. **Documentation:** Update system-architecture.md, CHANGELOG.md
