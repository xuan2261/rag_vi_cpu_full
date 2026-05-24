import pytest
import sqlite3
import time
from pathlib import Path
from core.shared_store import init_schema, open_durable_connection
from core.conversation_memory import ConversationManager, Message

def test_seq_increments_monotonically_for_session(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)

    mgr = ConversationManager(db_path=str(db_path))
    sess = mgr.get_or_create_session("sess_A")

    # Insert 3 turns (6 messages)
    for i in range(3):
        sess.add_exchange(f"user_{i}", f"assistant_{i}")

    # Read using raw connection to inspect seq
    conn = open_durable_connection(db_path)
    rows = conn.execute(
        "SELECT role, content, seq FROM conversation_messages WHERE session_id='sess_A' ORDER BY id ASC"
    ).fetchall()
    conn.close()

    assert len(rows) == 6
    # Expect: [("user", "user_0", 0), ("assistant", "assistant_0", 1),
    #          ("user", "user_1", 2), ("assistant", "assistant_1", 3), ...]
    for i, (role, content, seq) in enumerate(rows):
        assert seq == i
        if i % 2 == 0:
            assert role == "user"
            assert content == f"user_{i // 2}"
        else:
            assert role == "assistant"
            assert content == f"assistant_{i // 2}"


def test_different_sessions_independent_seq(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)

    mgr = ConversationManager(db_path=str(db_path))
    sess_a = mgr.get_or_create_session("sess_A")
    sess_b = mgr.get_or_create_session("sess_B")

    # Alternating inserts
    sess_a.add_exchange("q_a1", "a_a1")
    sess_b.add_exchange("q_b1", "a_b1")
    sess_a.add_exchange("q_a2", "a_a2")

    # Verify session A has [0, 1, 2, 3] and B has [0, 1]
    conn = open_durable_connection(db_path)
    rows_a = conn.execute(
        "SELECT seq FROM conversation_messages WHERE session_id='sess_A' ORDER BY seq ASC"
    ).fetchall()
    rows_b = conn.execute(
        "SELECT seq FROM conversation_messages WHERE session_id='sess_B' ORDER BY seq ASC"
    ).fetchall()
    conn.close()

    assert [r[0] for r in rows_a] == [0, 1, 2, 3]
    assert [r[0] for r in rows_b] == [0, 1]


def test_get_context_orders_by_seq_not_timestamp(tmp_path):
    db_path = tmp_path / "shared_state.db"
    init_schema(db_path)

    mgr = ConversationManager(db_path=str(db_path))
    sess = mgr.get_or_create_session("sess_A")

    # We manually insert messages with identical timestamp but out-of-order IDs vs seq
    # We will do this by bypassing the add_exchange API to populate out-of-order timestamps
    now = time.time()
    conn = open_durable_connection(db_path)
    # We insert user (seq=1) then assistant (seq=0) but we want them to sort by seq ASC
    # (So seq=0 assistant should show first, then seq=1 user)
    conn.execute(
        "INSERT INTO conversation_messages (session_id, role, content, timestamp, seq) "
        "VALUES (?, ?, ?, ?, ?)",
        ("sess_A", "user", "I am second", now, 1)
    )
    conn.execute(
        "INSERT INTO conversation_messages (session_id, role, content, timestamp, seq) "
        "VALUES (?, ?, ?, ?, ?)",
        ("sess_A", "assistant", "I am first", now, 0)
    )
    conn.commit()
    conn.close()

    context = sess.get_context(max_turns=5)
    # Should sort seq 0 then seq 1:
    # "Assistant: I am first\nUser: I am second"
    expected = "Assistant: I am first\nUser: I am second"
    assert context == expected


def test_legacy_seq_zero_rows_renumbered(tmp_path):
    db_path = tmp_path / "shared_state.db"
    
    # We will construct a legacy DB manually (with APP_SCHEMA_VERSION=1 setup)
    # before we run the init_schema on version 2 which triggers renumbering migration.
    # To do this, we can just connect and initialize schema dynamically
    # without unique index first, insert legacy rows, and then call our init_schema
    conn = sqlite3.connect(str(db_path))
    conn.executescript("""
        CREATE TABLE conversation_sessions (
            session_id  TEXT PRIMARY KEY,
            created_at  REAL,
            last_active REAL,
            metadata    TEXT
        );
        CREATE TABLE conversation_messages (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role       TEXT NOT NULL,
            content    TEXT NOT NULL,
            timestamp  REAL NOT NULL,
            seq        INTEGER NOT NULL DEFAULT 0
        );
        PRAGMA user_version = 1;
    """)
    
    now = time.time()
    # Insert 2 sessions, each with 3 messages all having seq=0
    conn.executemany(
        "INSERT INTO conversation_messages (session_id, role, content, timestamp, seq) VALUES (?, ?, ?, ?, ?)",
        [
            ("s1", "user", "m1", now, 0),
            ("s1", "assistant", "m2", now, 0),
            ("s1", "user", "m3", now, 0),
            ("s2", "user", "x1", now, 0),
            ("s2", "assistant", "x2", now, 0),
        ]
    )
    conn.commit()
    conn.close()

    # Now run our new init_schema (version 2) which must trigger migration renumbering!
    init_schema(db_path)

    # Let's inspect renumbered sequences
    conn = open_durable_connection(db_path)
    s1_rows = conn.execute(
        "SELECT content, seq FROM conversation_messages WHERE session_id='s1' ORDER BY id ASC"
    ).fetchall()
    s2_rows = conn.execute(
        "SELECT content, seq FROM conversation_messages WHERE session_id='s2' ORDER BY id ASC"
    ).fetchall()
    conn.close()

    # s1 should be renumbered: 0, 1, 2
    assert [r[1] for r in s1_rows] == [0, 1, 2]
    assert [r[0] for r in s1_rows] == ["m1", "m2", "m3"]

    # s2 should be renumbered: 0, 1
    assert [r[1] for r in s2_rows] == [0, 1]
    assert [r[0] for r in s2_rows] == ["x1", "x2"]
