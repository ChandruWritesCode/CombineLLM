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
        assert client.post(url, json={"query": "missing"}).json() == []
        assert (
            client.post(url, json={"query": " "}).json()
            == client.get("/api/v1/conversations").json()
        )
        assert client.post(url, json={"query": "x" * 201}).status_code == 422
