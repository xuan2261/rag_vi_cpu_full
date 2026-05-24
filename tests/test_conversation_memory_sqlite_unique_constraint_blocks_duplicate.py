import pytest
import sqlite3
import time
from pathlib import Path
from core.shared_store import init_schema, open_durable_connection

def test_unique_constraint_blocks_duplicate_seq(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)

    conn = open_durable_connection(db_path)
    now = time.time()
    
    # Pre-insert sessions to satisfy FOREIGN KEY constraint
    conn.execute(
        "INSERT INTO conversation_sessions (session_id, created_at, last_active, metadata) "
        "VALUES (?, ?, ?, ?)",
        ("X", now, now, "{}")
    )
    conn.execute(
        "INSERT INTO conversation_sessions (session_id, created_at, last_active, metadata) "
        "VALUES (?, ?, ?, ?)",
        ("Y", now, now, "{}")
    )
    
    # 1. Insert first row with seq=5 for session X
    conn.execute(
        "INSERT INTO conversation_messages (session_id, role, content, timestamp, seq) "
        "VALUES (?, ?, ?, ?, ?)",
        ("X", "user", "first message", now, 5)
    )
    conn.commit()

    # 2. Attempt to insert second row with duplicate seq=5 for same session X
    # This MUST raise sqlite3.IntegrityError because of the uq_messages_session_seq unique index
    with pytest.raises(sqlite3.IntegrityError) as exc_info:
        conn.execute(
            "INSERT INTO conversation_messages (session_id, role, content, timestamp, seq) "
            "VALUES (?, ?, ?, ?, ?)",
            ("X", "assistant", "duplicate message", now, 5)
        )
        conn.commit()

    assert "UNIQUE constraint failed" in str(exc_info.value)
    
    # 3. Inserting duplicate seq=5 for a different session Y MUST succeed
    conn.execute(
        "INSERT INTO conversation_messages (session_id, role, content, timestamp, seq) "
        "VALUES (?, ?, ?, ?, ?)",
        ("Y", "user", "different session Y", now, 5)
    )
    conn.commit()
    conn.close()
