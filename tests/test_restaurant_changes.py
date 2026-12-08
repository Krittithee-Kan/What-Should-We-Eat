from app.data import restaurant_changes
from app.logic.restaurant_changes import result_message


def test_expiring_a_proposal_returns_expired_status_and_result(monkeypatch):
    calls = []

    def query(statement):
        calls.append(statement)
        return 2

    monkeypatch.setattr(restaurant_changes, "query", query)
    assert restaurant_changes.expire() == 2

    assert calls == ["SELECT public.expire_restaurant_changes();"]


def test_expired_result_message_is_exact_and_outdated_message_is_preserved():
    assert result_message({"state": "expired"}, "vote") == (
        "not used — 7-day duration limit reached")
    assert "restaurant had already changed" in result_message(
        {"state": "outdated", "result": "restaurant had already changed"}, "vote")


def test_pending_expires_due_proposals_and_exposes_server_clock(monkeypatch):
    monkeypatch.setenv("TRUSTED_VOTER_IDS", "4")
    calls = []
    result = {
        "pending": [{
            "id": 8, "action": "delete", "expires_at": "2030-01-08T00:00:00+00:00",
        }],
        "recent": [],
    }

    def query(statement):
        calls.append(statement)
        return 1 if len(calls) == 1 else result

    monkeypatch.setattr(restaurant_changes, "query", query)
    response = restaurant_changes.pending({"id": 4})

    assert calls[0] == "SELECT public.expire_restaurant_changes();"
    assert "'expires_at', expires_at" in calls[1]
    assert "'server_now', clock_timestamp()" in calls[1]
    assert response["pending"][0]["action_label"] == "Delete"
