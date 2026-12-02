from app.services.memory import ConversationMemory


def make(clock, **kw):
    return ConversationMemory(max_messages=kw.get("m", 4), max_sessions=kw.get("s", 2), ttl_seconds=10, clock=clock)


def test_window_keeps_latest_messages_starting_with_user():
    mem = make(lambda: 0, m=3)
    for i in range(3):
        mem.append_turn("a", f"q{i}", f"r{i}")
    history = mem.get("a")
    assert history[0]["role"] == "user"
    assert history[-1] == {"role": "assistant", "content": "r2"}
    assert len(history) <= 3


def test_sessions_are_isolated_and_lru_evicted():
    mem = make(lambda: 0)
    mem.append_turn("a", "1", "1")
    mem.append_turn("b", "2", "2")
    mem.get("a")
    mem.append_turn("c", "3", "3")
    assert mem.get("b") == []
    assert mem.get("a") and mem.get("c")


def test_ttl_expiry():
    now = [0.0]
    mem = make(lambda: now[0])
    mem.append_turn("a", "q", "r")
    now[0] = 11
    assert mem.get("a") == []


def test_get_returns_copy():
    mem = make(lambda: 0)
    mem.append_turn("a", "q", "r")
    mem.get("a")[0]["content"] = "tampered"
    assert mem.get("a")[0]["content"] == "q"
