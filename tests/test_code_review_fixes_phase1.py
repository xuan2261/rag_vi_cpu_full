import pytest
from core.text_processing import estimate_tokens
from core.response_validator import validate_and_retry_response
from routes.ask_streaming_handler import create_streaming_response_generator
from core.config_values import RAGConfig
import json

class MockLLM:
    def create_chat_completion(self, **kwargs):
        # mock chat completion
        self.kwargs = kwargs
        return {"choices": [{"message": {"content": "This is a retry response."}}]}

def test_estimate_tokens_ratio():
    text = "012345678912" # 12 chars
    tokens = estimate_tokens(text)
    # Expected: 12 // 3 = 4
    assert tokens == 4, f"Expected 4 tokens, got {tokens}"

def test_max_tokens_in_retry():
    config = RAGConfig()
    config.MAX_TOKENS = 1000 # Larger than 512
    llm = MockLLM()
    
    validate_and_retry_response(
        ans="Echo", # trigger echo retry
        context="Some context",
        question="Echo?",
        ctx_items=[{"text": "Some context", "meta": {"article": "Điều 1", "source": "src", "article_title": "title"}, "rerank_score": 0.95}],
        llm=llm,
        config=config,
        clean_response_text=lambda x, **kw: x,
        nice_title=lambda x: x
    )
    
    assert hasattr(llm, "kwargs")
    assert llm.kwargs["max_tokens"] <= 512, f"Expected max_tokens <= 512, got {llm.kwargs.get('max_tokens')}"

class MockRequest:
    def __init__(self):
        self.kb = "test"
        self.question = "Test question"
        self.llm_model = "test-model"
        self.emb_model = "test-emb"
        self.use_reranker = False
        self.use_hybrid = False
        self.multi_hop = False
        self.include_debug = False

class MockState:
    class MockLogger:
        def info(self, *args, **kwargs): pass
        def start_timer(self, *args, **kwargs): pass
        def end_timer(self, *args, **kwargs): return 1.0
        def track_metric(self, *args, **kwargs): pass
        def llm_generation(self, *args, **kwargs): pass
        def error(self, *args, **kwargs): pass
        def debug(self, *args, **kwargs): pass
        
    class MockDebugger:
        def breakpoint(self, *args, **kwargs): pass
        def end_session(self, *args, **kwargs): pass
        
    class MockTracker:
        def end_session(self, *args, **kwargs): pass

    def __init__(self):
        self.rag_logger = self.MockLogger()
        self.rag_debugger = self.MockDebugger()
        self.model_tracker = self.MockTracker()
        self.clean_response_text = lambda x, **kw: x
        self.nice_title = lambda x: x
        self.current_llm_path = "test"
        self.current_emb_path = "test"

import routes.ask_streaming_handler
routes.ask_streaming_handler.get_app_state = lambda: MockState()

def test_filter_think_in_stream():
    req = MockRequest()
    llm = MockLLM()
    
    def mock_stream():
        chunks = ["<th", "ink>This is ", "thinking process", "</", "th", "ink>\n\nFinal answer"]
        for c in chunks:
            yield {"choices": [{"delta": {"content": c}}]}
    llm.create_chat_completion = lambda **kwargs: mock_stream()
    
    gen = create_streaming_response_generator(
        req, {"max_tokens": 1000}, "debug_id", None, llm, None, None, None, [], "context", "sys", "prompt", "q",
        0.1, "emb_id", "llm_id", 0.0
    )
    
    events = list(gen)
    
    # Extract content from events
    contents = []
    for event in events:
        if event.startswith("data: "):
            try:
                data = json.loads(event[6:])
                if data["type"] == "content":
                    contents.append(data["data"]["content"])
            except:
                pass
                
    full_output = "".join(contents)
    assert "thinking process" not in full_output
    assert "Final answer" in full_output
    assert "<think>" not in full_output
    assert "</think>" not in full_output

