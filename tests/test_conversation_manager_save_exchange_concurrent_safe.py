import threading
import time
import pytest
from core.conversation_memory import ConversationManager

def test_concurrent_same_session_does_not_interleave_user_assistant():
    # Sử dụng window_size lớn để tránh evict giữa chừng trong test
    manager = ConversationManager(
        max_sessions=10,
        window_size=500,
        storage_dir=None,
        auto_save=False
    )
    
    session_id = "concurrent_test_session"
    
    # Tạo session trước để save_exchange của code nguyên bản tìm thấy
    manager.get_or_create_session(session_id)
    
    errors = []
    
    # 2 threads cùng lưu exchange
    def worker(thread_id):
        for i in range(200):
            try:
                # Mỗi exchange gồm user và assistant message mang nhãn của thread
                manager.save_exchange(session_id, f"user-{thread_id}-{i}", f"asst-{thread_id}-{i}")
            except Exception as e:
                errors.append(e)
                break

    t1 = threading.Thread(target=worker, args=(1,))
    t2 = threading.Thread(target=worker, args=(2,))
    
    t1.start()
    t2.start()
    
    t1.join()
    t2.join()
    
    assert not errors, f"Gặp lỗi khi chạy concurrent save_exchange: {errors}"
    
    history = manager.get_history(session_id)
    # Tổng cộng có 2 threads * 200 exchanges = 400 exchanges = 800 tin nhắn
    assert len(history) == 800, f"Mong đợi 800 tin nhắn nhưng nhận được {len(history)}"
    
    # Kiểm tra xem mỗi cặp tin nhắn kề nhau (2i và 2i+1) có phải từ cùng một thread và cùng chỉ số i hay không
    for i in range(400):
        user_msg = history[2 * i]
        asst_msg = history[2 * i + 1]
        
        assert user_msg.role == "user"
        assert asst_msg.role == "assistant"
        
        # Trích xuất nhãn thread từ nội dung
        # Định dạng: "user-{thread_id}-{index}"
        user_parts = user_msg.content.split("-")
        asst_parts = asst_msg.content.split("-")
        
        assert user_parts[1] == asst_parts[1], f"Cặp exchange thứ {i} bị lệch thread: {user_msg.content} vs {asst_msg.content}"
        assert user_parts[2] == asst_parts[2], f"Cặp exchange thứ {i} bị lệch chỉ số: {user_msg.content} vs {asst_msg.content}"


def test_clear_session_history_does_not_raise_under_concurrent_evict():
    manager = ConversationManager(
        max_sessions=100,
        window_size=10,
        storage_dir=None,
        auto_save=False
    )
    
    # Tạo session trước
    manager.get_or_create_session("shared")
    
    stop_event = threading.Event()
    errors = []
    
    def clear_worker():
        while not stop_event.is_set():
            try:
                # Liên tục xóa history của session "shared"
                manager.clear_session_history("shared")
                time.sleep(0.01)
            except Exception as e:
                errors.append(e)
                break

    def write_worker():
        i = 0
        while not stop_event.is_set():
            try:
                manager.save_exchange("shared", f"q-{i}", f"a-{i}")
                i += 1
            except Exception as e:
                errors.append(e)
                break

    threads = []
    for _ in range(5):
        t = threading.Thread(target=clear_worker)
        threads.append(t)
        t.start()
        
    for _ in range(5):
        t = threading.Thread(target=write_worker)
        threads.append(t)
        t.start()
        
    time.sleep(1.0)
    stop_event.set()
    
    for t in threads:
        t.join()
        
    assert not errors, f"Gặp lỗi khi concurrent clear/save: {errors}"
