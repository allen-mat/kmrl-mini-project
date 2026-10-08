"""Fixes from the 2026-10-08 final review, before the presentation."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CLS = {"department": "Safety", "doc_type": "Circular",
       "date": "2026-05-01", "subject": "platform doors", "confidence": 0.9}
SUM = {"summary": "A circular about platform door checks.", "key_points": []}


@pytest.fixture()
def tmp_store(tmp_path, monkeypatch):
    from app import store
    monkeypatch.setattr(store, "_DB_PATH", tmp_path / "documents.db")
    return store


# ---- re-reading a document keeps people's decisions ----------------------

def test_reread_keeps_corrected_labels_and_removal(tmp_store):
    tmp_store.save_document("d1", "c.pdf", CLS, SUM, "# body", 3)
    tmp_store.update_labels("d1", department="Operations", doc_type="Notice")
    tmp_store.set_removed("d1", True)

    # what process_file does on a re-read: save unclassified, then classify
    unclassified = dict.fromkeys(CLS)
    tmp_store.save_document("d1", "c.pdf", unclassified,
                            {"summary": None, "key_points": []}, "# new", 4)
    tmp_store.set_classification("d1", CLS)

    doc = tmp_store.get_document("d1")
    assert (doc["department"], doc["doc_type"]) == ("Operations", "Notice")
    assert doc["corrected"] and doc["hidden"]
    assert doc["markdown"] == "# new" and doc["chunks"] == 4
    assert doc["date"] == "2026-05-01"          # model fields still refresh


def test_reread_of_an_uncorrected_document_takes_new_labels(tmp_store):
    tmp_store.save_document("d2", "c.pdf", CLS, SUM, "# body", 3)
    tmp_store.save_document("d2", "c.pdf", dict.fromkeys(CLS), SUM, "# b", 3)
    tmp_store.set_classification("d2", dict(CLS, department="Finance"))
    assert tmp_store.get_document("d2")["department"] == "Finance"


def test_reprocessing_a_failed_upload_clears_the_error(tmp_store):
    tmp_store.save_pending("d3", "c.pdf")
    tmp_store.mark_error("d3", "boom")
    tmp_store.save_document("d3", "c.pdf", CLS, SUM, "# body", 3)
    doc = tmp_store.get_document("d3")
    assert doc["status"] == "ready" and doc["error"] is None


# ---- deadlines must be stated in the document ----------------------------

def test_deadline_dates_the_text_never_states_are_dropped():
    from app.pipeline.extract import ground

    text = ("Claims must be submitted within 14 days of the incident. "
            "Submit any further clarifications by 20th April 2026.")
    out = ground({"deadlines": [
        {"date": "2026-04-30", "what": "Submit claims"},
        {"date": "2026-04-20", "what": "Further clarifications"}],
        "dates": [], "addressed_to": []}, text)
    assert out["deadlines"] == [
        {"date": None, "what": "Submit claims"},
        {"date": "2026-04-20", "what": "Further clarifications"}]


def test_undated_deadlines_sharing_a_word_both_stay():
    from app.pipeline.extract import tidy_deadlines

    dls = [{"date": None, "what": "Report faults within 24 hours"},
           {"date": None, "what": "Submit quarterly reliability report"}]
    assert tidy_deadlines(dls) == dls


def test_dates_written_with_a_month_abbreviation_and_dashes_match():
    from app.pipeline.classify import date_in_text

    assert date_in_text("2026-10-15", "Payment due: 15-Oct-2026")
    assert date_in_text("2026-10-15", "due on 15/Oct/2026")
    assert not date_in_text("2026-10-15", "ref 115-Oct-20267")


# ---- organize never overwrites a different file --------------------------

def test_two_files_with_the_same_proposed_name_both_survive(tmp_path):
    from app.pipeline import organize

    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(b"first")
    b.write_bytes(b"second")
    dest = tmp_path / "out" / "2026-05-01_Finance_Invoice_energy.pdf"
    taken: set = set()
    first = organize.unique_destination(dest, a, taken)
    second = organize.unique_destination(dest, b, taken)
    assert first == dest and second.name.endswith("_energy_2.pdf")

    # a later apply: the same file reuses its copy, a new one gets _2
    dest.parent.mkdir()
    dest.write_bytes(b"first")
    assert organize.unique_destination(dest, a, set()) == dest
    assert organize.unique_destination(dest, b, set()).name.endswith("_2.pdf")


def test_an_undated_document_is_filed_as_undated():
    from app.pipeline import organize

    cls = dict(CLS, date=None)
    assert organize.proposed_name(cls, Path("x.pdf")).startswith("undated_")
    assert organize.proposed_folder(cls).name == "undated"


# ---- API edges -----------------------------------------------------------

def test_markdown_download_with_a_non_latin_filename(tmp_store):
    from fastapi.testclient import TestClient
    from app.main import app

    tmp_store.save_document("m1", "report – കെഎംആർഎൽ.pdf", CLS, SUM, "# x", 1)
    r = TestClient(app).get("/documents/m1/markdown")
    assert r.status_code == 200 and r.text == "# x"
    assert "filename*=UTF-8''report%20%E2%80%93" in r.headers[
        "content-disposition"]


def test_digest_leaves_out_deadlines_of_removed_documents(tmp_store):
    from fastapi.testclient import TestClient
    from app.main import app

    ent = {"deadlines": [{"date": "2099-01-01", "what": "Removed thing"}]}
    tmp_store.save_document("r1", "gone.pdf", CLS, SUM, "# x", 1, entities=ent)
    tmp_store.set_removed("r1", True)
    r = TestClient(app).get("/documents/digest.md")
    assert "Removed thing" not in r.text


def test_deleting_someone_elses_conversation_keeps_its_messages(tmp_store):
    from app import chatstore

    conv = chatstore.create_conversation("alice", "Question")
    chatstore.add_message(conv["id"], "user", "Question")
    assert chatstore.delete_conversation(conv["id"], "mallory") is False
    assert len(chatstore.get_messages(conv["id"])) == 1


def test_a_demoted_user_loses_the_old_role_at_once(enforced_auth):
    from fastapi.testclient import TestClient
    from app import auth
    from app.main import app

    c = TestClient(app)
    tok = c.post("/auth/login", json={"username": "officer",
                                      "password": "officer@2026"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/auth/me", headers=h).json()["role"] == "officer"
    with auth._conn() as conn:
        conn.execute("UPDATE users SET role = 'viewer' WHERE username = ?",
                     ("officer",))
    assert c.get("/auth/me", headers=h).json()["role"] == "viewer"
    assert c.get("/documents/removed", headers=h).status_code == 403
