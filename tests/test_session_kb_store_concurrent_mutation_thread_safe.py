import threading
import time
import numpy as np
import pytest
from core.session_kb_state import SessionKBStore, SessionKBState
from core.kb_router import RoutingMode

def test_cleanup_does_not_raise_when_update_concurrent():
    # Khởi tạo store với TTL rất nhỏ để dễ cleanup
    store = SessionKBStore(ttl_minutes=1)
    # Tắt TTL thực tế để chúng ta tự kiểm soát thời gian cleanup
    store.ttl_seconds = 0.05  # 50ms TTL

    stop_event = threading.Event()
    errors = []

    def update_worker():
        i = 0
        while not stop_event.is_set():
            try:
                emb = np.random.rand(384).astype(np.float32)
                store.update(f"session_{i % 10}", "default", RoutingMode.SILENT, emb)
                i += 1
            except Exception as e:
                errors.append(e)
                break

    def cleanup_worker():
        while not stop_event.is_set():
            try:
                store.cleanup_expired()
                time.sleep(0.01)
            except Exception as e:
                errors.append(e)
                break

    threads = []
    # 25 threads update, 25 threads cleanup
    for _ in range(25):
        t = threading.Thread(target=update_worker)
        threads.append(t)
        t.start()

    for _ in range(25):
        t = threading.Thread(target=cleanup_worker)
        threads.append(t)
        t.start()

    # Chạy trong 1.5 giây
    time.sleep(1.5)
    stop_event.set()

    for t in threads:
        t.join()

    # Đảm bảo không phát sinh bất kỳ lỗi nào, đặc biệt là RuntimeError
    assert not errors, f"Gặp lỗi khi chạy concurrent update/cleanup: {errors}"


def test_compound_update_does_not_lose_concurrent_writes():
    store = SessionKBStore(ttl_minutes=30)
    stop_event = threading.Event()
    errors = []
    
    # 20 threads cùng ghi đè một key duy nhất 100 lần
    def writer(thread_idx):
        for i in range(100):
            try:
                emb = np.random.rand(384).astype(np.float32)
                store.update("shared_session", f"kb_{thread_idx}_{i}", RoutingMode.SILENT, emb)
            except Exception as e:
                errors.append(e)
                break

    threads = []
    for idx in range(20):
        t = threading.Thread(target=writer, args=(idx,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    assert not errors, f"Gặp lỗi khi concurrent write: {errors}"
    
    # Đảm bảo store có đúng 1 entry cho key 'shared_session'
    state = store.get("shared_session")
    assert state is not None
    assert len(state.recent_routes) <= 3  # Centroid window là 3
