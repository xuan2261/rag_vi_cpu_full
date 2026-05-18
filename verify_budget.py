from core.search import format_context_with_token_limit
import logging
import sys
sys.stdout.reconfigure(encoding='utf-8')

class DummyLogger:
    def step_debugging(self, msg):
        print(f"DEBUG: {msg}")

items = [
    {
        "meta": {"source": f"source_{i}.txt", "article_title": f"Trường {i}", "article": f"Điều {i}"},
        "text": f"Đây là một đoạn text rất dài cho đoạn {i}. " * 100  # ~4000 characters
    }
    for i in range(1, 4)
]

logger = DummyLogger()
result = format_context_with_token_limit(items, max_tokens=1200, logger=logger, max_passages=3)

print("\n--- OUTPUT ---")
passages = result.split("[1]")
if len(passages) > 1:
    content = "[1]" + passages[1]
    import re
    chunks = re.split(r'(\[\d+\])', content)
    
    current_chunk = ""
    chunk_count = 0
    for chunk in chunks:
        if re.match(r'\[\d+\]', chunk):
            if current_chunk:
                print(f"Chunk có độ dài: {len(current_chunk)} ký tự")
            current_chunk = chunk
            chunk_count += 1
        else:
            current_chunk += chunk
    if current_chunk:
        print(f"Chunk có độ dài: {len(current_chunk)} ký tự")
    
    print(f"\nTổng số passage có trong context: {chunk_count}")
    assert chunk_count == 3, f"Expected 3 passages, got {chunk_count}"
else:
    print("Không tìm thấy passage nào!")

print("TEST PASSED!")
