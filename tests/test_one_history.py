"""Dr. Krishi sees old Fosholi chats; every query still checks the owner."""
from chashibondhu.web import repo_ai2


def test_drkrishi_includes_fosholi_chats(monkeypatch):
    calls = []
    monkeypatch.setattr(repo_ai2, "fetch_all", lambda sql, args: calls.append((sql, args)) or [])
    monkeypatch.setattr(repo_ai2, "fetch_one", lambda sql, args: calls.append((sql, args)))
    repo_ai2.conversations(7, "drkrishi")
    repo_ai2.messages(1, 7, "drkrishi")
    repo_ai2.owns(1, 7, "drkrishi")
    repo_ai2.rename(1, 7, "drkrishi", "x")
    repo_ai2.hide(1, 7, "drkrishi")
    for sql, args in calls:
        assert "user_id = %s" in sql and "assistant = ANY(%s)" in sql
        assert 7 in args and ["drkrishi", "fosholi"] in args
