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
