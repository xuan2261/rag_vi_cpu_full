import os
import unittest.mock as mock
import pytest
from core._atomic_io import _write_text_atomic

def test_atomic_io_replaces_target_no_partial_on_crash(tmp_path):
    target = tmp_path / "target.json"
    target.write_text("old", encoding="utf-8")
    
    # We mock os.replace to raise an exception, simulating a failure just before completion
    with mock.patch("os.replace", side_effect=OSError("simulated crash")):
        with pytest.raises(OSError, match="simulated crash"):
            _write_text_atomic(target, "new")
            
    # Target file must still have original "old" content
    assert target.read_text(encoding="utf-8") == "old"
    
    # Check no tmp files left in directory
    siblings = list(tmp_path.glob("*"))
    assert len(siblings) == 1
    assert siblings[0].name == "target.json"
