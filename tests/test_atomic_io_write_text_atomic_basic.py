import os
import pytest
from core._atomic_io import _write_text_atomic

def test_atomic_io_write_text_atomic_basic(tmp_path):
    out_path = tmp_path / "out.json"
    content = '{"a": 1}'
    
    _write_text_atomic(out_path, content)
    
    assert out_path.exists()
    assert out_path.read_text(encoding="utf-8") == content
    
    # Check no tmp files left in directory
    siblings = list(tmp_path.glob("*"))
    assert len(siblings) == 1
    assert siblings[0].name == "out.json"
