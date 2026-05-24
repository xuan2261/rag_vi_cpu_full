import pytest
import os
from pathlib import Path
from core.atomic_write import _write_text_atomic

def test_atomic_write_helper_extraction_preserves_sprint1_behavior(tmp_path):
    target = tmp_path / "test_atomic.json"
    content = '{"key": "value"}'
    
    # Write atomically
    _write_text_atomic(target, content)
    
    # Assert file exists and content matches
    assert target.exists()
    assert target.read_text(encoding="utf-8") == content
    
    # Rewrite atomically
    new_content = '{"key": "new_value"}'
    _write_text_atomic(target, new_content)
    
    assert target.exists()
    assert target.read_text(encoding="utf-8") == new_content
    
    # No tmp file should linger
    tmp_files = list(tmp_path.glob("*.tmp"))
    assert len(tmp_files) == 0
