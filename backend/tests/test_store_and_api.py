"""Tests for the document store and the API surface (no LLM required)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def tmp_store(tmp_path, monkeypatch):
    """Point the store at a throwaway SQLite file."""
    from app import store
    monkeypatch.setattr(store, "_DB_PATH", tmp_path / "documents.db")
    return store


CLS = {"department": "Safety", "doc_type": "Circular",
       "date": "2026-05-01", "subject": "platform doors", "confidence": 0.9}
SUM = {"summary": "A circular about platform door checks.",
       "key_points": ["inspect PSDs weekly", "report faults within 24h"]}


def test_save_and_get_document(tmp_store):
    tmp_store.save_document("abc123", "circ.pdf", CLS, SUM, "# md body", 3)
    doc = tmp_store.get_document("abc123")
    assert doc["department"] == "Safety"
    assert doc["key_points"] == SUM["key_points"]
    assert doc["markdown"] == "# md body"
    assert doc["chunks"] == 3


def test_get_missing_returns_none(tmp_store):
    assert tmp_store.get_document("nope") is None


def test_upsert_same_id_replaces(tmp_store):
    tmp_store.save_document("dup", "a.pdf", CLS, SUM, "v1", 1)
    tmp_store.save_document("dup", "a.pdf", CLS, SUM, "v2", 2)
    docs = tmp_store.list_documents()
    assert len(docs) == 1
    assert tmp_store.get_document("dup")["markdown"] == "v2"


def test_list_filters_by_department(tmp_store):
    tmp_store.save_document("d1", "a.pdf", CLS, SUM, "x", 1)
    tmp_store.save_document(
        "d2", "b.pdf", dict(CLS, department="Finance"), SUM, "y", 1)
    assert len(tmp_store.list_documents(department="Safety")) == 1
    assert len(tmp_store.list_documents()) == 2


def test_save_cad_record(tmp_store):
    meta = {"filename": "p.dxf", "format": "dxf", "layers": ["L1"],
            "text_entities": ["TITLE"], "indexable_text": "p TITLE"}
    tmp_store.save_cad("cad1", "p.dxf", meta, 1)
    doc = tmp_store.get_document("cad1")
    assert doc["kind"] == "cad"
    assert doc["cad_meta"]["layers"] == ["L1"]
    assert "indexable_text" not in doc["cad_meta"]  # not duplicated in store


def test_stats(tmp_store):
    tmp_store.save_document("s1", "a.pdf", CLS, SUM, "x", 1)
    tmp_store.save_document(
        "s2", "b.pdf", dict(CLS, department="Finance"), SUM, "y", 1)
    st = tmp_store.stats()
    assert st["total"] == 2
    assert st["by_department"] == {"Safety": 1, "Finance": 1}


# ---------- API surface ----------

def test_api_root_lists_endpoints():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/")
    assert r.status_code == 200
    for ep in ["/upload", "/search", "/documents", "/organize/plan"]:
        assert ep in r.json()["endpoints"]


def test_api_documents_and_404():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    assert c.get("/documents").status_code == 200
    assert c.get("/documents/does-not-exist").status_code == 404


def test_api_organize_rejects_bad_folder():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).post("/organize/plan",
                             json={"folder": "/no/such/folder"})
    assert r.status_code == 400


def test_api_system_reports_backend_and_taxonomy():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/system")
    assert r.status_code == 200
    body = r.json()
    assert body["llm_backend"] in ("ollama", "mlx")
    assert body["local_only"] is True
    assert "Engineering" in body["taxonomy"]["departments"]
    assert "documents" in body


def test_api_csv_export_has_header():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/documents/export.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.text.splitlines()[0].startswith("doc_id,filename,kind")


def test_api_markdown_download_404_on_missing():
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app).get(
        "/documents/nope/markdown").status_code == 404


def test_update_labels_marks_corrected(tmp_store):
    tmp_store.save_document("fix1", "a.pdf", CLS, SUM, "body", 1)
    doc = tmp_store.update_labels("fix1", department="Finance")
    assert doc["department"] == "Finance"
    assert doc["doc_type"] == "Circular"      # untouched
    assert doc["corrected"] is True
    assert tmp_store.update_labels("nope", department="Finance") is None


def test_corrections_export_shape(tmp_store):
    tmp_store.save_document("fix2", "b.pdf", CLS, SUM, "the text", 1)
    tmp_store.update_labels("fix2", doc_type="Policy")
    rows = tmp_store.list_corrections()
    assert rows == [{"doc_id": "fix2", "filename": "b.pdf",
                     "department": "Safety", "doc_type": "Policy",
                     "markdown": "the text"}]


def test_stats_extended_fields(tmp_store):
    tmp_store.save_document("s1", "a.pdf", CLS, SUM, "x", 1)
    tmp_store.save_document(
        "s2", "b.pdf", dict(CLS, confidence=0.5), SUM, "y", 1)
    s = tmp_store.stats()
    assert set(s) >= {"by_month", "avg_confidence", "low_confidence",
                      "corrected"}
    assert s["low_confidence"] == 1
    assert s["corrected"] == 0
    assert sum(s["by_month"].values()) == 2


def test_api_ask_validates_question():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    assert c.post("/ask", json={}).status_code == 422
    assert c.post("/ask", json={"question": "ab"}).status_code == 422


def test_api_patch_labels_validates_and_404s():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.patch("/documents/xyz/labels", json={})
    assert r.status_code == 422              # nothing to update
    r = c.patch("/documents/xyz/labels", json={"department": "Narnia"})
    assert r.status_code == 422              # unknown department
    r = c.patch("/documents/definitely-missing/labels",
                json={"department": "Finance"})
    assert r.status_code == 404


def test_api_corrections_export_empty_ok():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/documents/corrections/export.jsonl")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/jsonl")


def test_auth_login_roles_and_guards(enforced_auth):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    # no token -> 401 on guarded routes
    assert c.get("/documents").status_code == 401
    # bad creds
    assert c.post("/auth/login", json={"username": "admin",
                                       "password": "wrong"}).status_code == 401
    # viewer can read but not upload or fix labels
    tok = c.post("/auth/login", json={"username": "viewer",
                                      "password": "viewer@2026"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/documents", headers=h).status_code == 200
    assert c.patch("/documents/x/labels", headers=h,
                   json={"department": "Finance"}).status_code == 403
    assert c.get("/auth/audit", headers=h).status_code == 403
    # admin sees the audit trail (login events land there)
    atok = c.post("/auth/login", json={"username": "admin",
                                       "password": "admin@2026"}).json()["token"]
    r = c.get("/auth/audit", headers={"Authorization": f"Bearer {atok}"})
    assert r.status_code == 200
    assert any(e["action"] == "login" for e in r.json()["entries"])


def test_auth_token_tamper_rejected(enforced_auth):
    from app import auth
    tok = auth.make_token("viewer", "viewer")
    assert auth.verify_token(tok)["role"] == "viewer"
    assert auth.verify_token(tok[:-4] + "AAAA") is None
    assert auth.verify_token("garbage") is None


def test_language_detection():
    from app.pipeline.extract import detect_language
    assert detect_language("Platform doors inspection weekly.") == "en"
    assert detect_language("പ്ലാറ്റ്ഫോം വാതിലുകൾ പരിശോധന") == "ml"
    assert detect_language(
        "Circular: പ്ലാറ്റ്ഫോം doors പരിശോധന must follow the "
        "safety manual issued earlier this year") == "ml+en"


def test_chatstore_roundtrip(tmp_store):
    from app import chatstore
    conv = chatstore.create_conversation("alice", "About platform doors")
    chatstore.add_message(conv["id"], "user", "what changed?")
    chatstore.add_message(conv["id"], "assistant", "PSD checks [1]",
                          sources=[{"n": 1, "doc_id": "abc"}])
    convs = chatstore.list_conversations("alice")
    assert convs[0]["messages"] == 2
    msgs = chatstore.get_messages(conv["id"])
    assert msgs[1]["sources"][0]["doc_id"] == "abc"
    assert chatstore.list_conversations("bob") == []
    assert chatstore.delete_conversation(conv["id"], "bob") is False
    assert chatstore.delete_conversation(conv["id"], "alice") is True


def test_entities_persist_roundtrip(tmp_store):
    ents = {"reference_numbers": ["KMRL/SAF/2026/017"], "dates": [],
            "deadlines": [{"date": "2026-08-01", "what": "submit report"}],
            "amounts": [], "addressed_to": ["Station Controllers"]}
    tmp_store.save_document("e1", "a.pdf", CLS, SUM, "x", 1,
                            entities=ents, language="ml+en")
    doc = tmp_store.get_document("e1")
    assert doc["entities"]["deadlines"][0]["date"] == "2026-08-01"
    assert doc["language"] == "ml+en"


def test_api_review_and_actions_shapes():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.get("/documents/review")
    assert r.status_code == 200 and "queue" in r.json()
    r = c.get("/documents/actions")
    assert r.status_code == 200 and "actions" in r.json()


def test_api_calendar_digest_references():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.get("/documents/actions.ics")
    assert r.status_code == 200
    assert r.text.startswith("BEGIN:VCALENDAR")
    r = c.get("/documents/digest.md")
    assert r.status_code == 200 and "KMRL archive digest" in r.text
    assert c.get("/documents/missing-doc/references").status_code == 404


def test_cross_references_matching(tmp_store):
    ents_a = {"reference_numbers": ["KMRL/SAF/2026/001"], "dates": [],
              "deadlines": [], "amounts": [], "addressed_to": []}
    tmp_store.save_document("aaa", "circ_a.pdf", CLS, SUM,
                            "original circular text", 1, entities=ents_a)
    # doc B mentions A's reference in its text
    tmp_store.save_document("bbb", "reply_b.pdf", CLS, SUM,
                            "as per KMRL/SAF/2026/001 the checks were done",
                            1, entities={"reference_numbers": [], "dates": [],
                                         "deadlines": [], "amounts": [],
                                         "addressed_to": []})
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.get("/documents/aaa/references").json()
    assert any(x["doc_id"] == "bbb" for x in r["cited_by"])
    r = c.get("/documents/bbb/references").json()
    assert any(x["doc_id"] == "aaa" for x in r["cites"])
    assert r["cited_by"] == []
