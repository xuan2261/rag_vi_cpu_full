import pytest
import time
import asyncio
from core.async_helpers import to_thread_safe

def division_by_zero():
    return 1 / 0

def slow_identity(val, delay=0.15):
    time.sleep(delay)
    return val

@pytest.mark.asyncio
async def test_to_thread_safe_propagates_exceptions():
    with pytest.raises(ZeroDivisionError):
        await to_thread_safe(division_by_zero)

@pytest.mark.asyncio
async def test_to_thread_safe_returns_result_and_warns(caplog):
    import logging
    # Set caplog level
    caplog.set_level(logging.WARNING)
    
    res = await to_thread_safe(slow_identity, "hello", delay=0.15, _slow_warn_ms=100)
    assert res == "hello"
    
    # Assert that warning was logged since delay (150ms) > _slow_warn_ms (100ms)
    warnings = [r.message for r in caplog.records if "Slow blocking call" in r.message]
    assert len(warnings) > 0
    assert "slow_identity" in warnings[0]
