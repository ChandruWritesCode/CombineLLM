from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_conversation_search_matches_titles_and_messages_literally():
    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        store = client.app.state.store
        first = store.create("Straße plans")["id"]
        second = store.create("Notes")["id"]
        with store.connect() as db:
            db.execute(
                """INSERT INTO messages (id,conversation_id,role,content,status,created_at)
                VALUES ('example',?,'user','Plan is 10%_complete','complete','2026-01-01')""",
                (second,),
            )
        url = "/api/v1/conversations/search"
        for term, expected in [("STRASSE", first), ("%_", second)]:
            rows = client.post(url, json={"query": term}).json()
            assert [r["id"] for r in rows] == [expected]
            assert "messages" not in rows[0]
            assert "content" not in rows[0]
            assert rows[0]["match"] == (
                {"message_id": "example", "role": "user", "excerpt": "Plan is 10%_complete"}
                if expected == second
                else None
            )
        with store.connect() as db:
            db.execute(
                """INSERT INTO messages (id,conversation_id,role,content,status,created_at)
                VALUES ('reply',?,'assistant','10%_complete confirmed','complete','2026-01-01')""",
                (second,),
            )
        for role, expected_id in [("assistant", "reply"), ("user", "example")]:
            filtered = client.post(url, json={"query": "%_", "role": role}).json()
            assert [item["match"]["message_id"] for item in filtered] == [expected_id]
        assert client.post(url, json={"query": "STRASSE", "role": "user"}).json() == []
        assert client.post(url, json={"query": "%_", "role": "invalid"}).status_code == 422
        assert client.post(url, json={"query": "missing"}).json() == []
        assert (
            client.post(url, json={"query": " "}).json()
            == client.get("/api/v1/conversations").json()
        )
        assert client.post(url, json={"query": "x" * 201}).status_code == 422


def test_pin_is_persistent_idempotent_and_local_to_workspace():
    from app.storage import Store

    with TestClient(create_app(Settings(_env_file=None, environment="test"))) as client:
        store = client.app.state.store
        older = store.create("Project One")["id"]
        newer = store.create("Project Two")["id"]
        url = f"/api/v1/conversations/{older}/pin"
        for _ in range(2):
            assert client.put(url, json={"pinned": True}).json() == {"pinned": True}
        assert Store(store.path).list()[0]["id"] == older
        results = client.post("/api/v1/conversations/search", json={"query": "project"}).json()
        assert [r["id"] for r in results] == [older, newer]
        assert client.get(f"/api/v1/conversations/{older}").json()["pinned"] is True
        assert "pinned" not in client.get(f"/api/v1/conversations/{older}/export").json()
        client.put(url, json={"pinned": False}).raise_for_status()
        assert store.list()[0]["id"] == newer
        client.put(url, json={"pinned": True}).raise_for_status()
        client.delete(f"/api/v1/conversations/{older}").raise_for_status()
        assert client.put(url, json={"pinned": True}).status_code == 404
        with store.connect() as db:
            assert not db.execute(
                "SELECT 1 FROM preferences WHERE key=?", ("pin:" + older,)
            ).fetchone()


def test_excerpt_centers_unicode_match_in_long_content():
    from app.storage import search_excerpt

    excerpt = search_excerpt("ß" * 300 + "Straße" + "x" * 250, "strasse")
    assert "Straße" in excerpt
    assert excerpt.startswith("…") and excerpt.endswith("…")
    assert len(excerpt) <= 142
