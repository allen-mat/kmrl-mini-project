"""Activity log, pipeline jobs, record reuse and the fixes that came with them.

No LLM, embedder or vector store: the pipeline's model-backed steps are
stubbed, so these run in milliseconds.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def tmp_store(tmp_path, monkeypatch):
    from app import store
    monkeypatch.setattr(store, "_DB_PATH", tmp_path / "documents.db")
    return store


@pytest.fixture()
def stub_pipeline(monkeypatch):
    """Replace the model-backed steps; count how often each one runs."""
    from app.pipeline import classify, embed, summarize

    calls = {"classify": 0, "summarize": 0, "index": 0}

    def fake_classify(md):
        calls["classify"] += 1
        return {"department": "Safety", "doc_type": "Circular",
                "date": "2026-05-01", "subject": "psd checks",
                "confidence": 0.9}

    def fake_summarize(md):
        calls["summarize"] += 1
        return ({"summary": "About PSDs.", "key_points": ["a", "b"]},
                {"deadlines": [], "reference_numbers": ["KMRL/1"]})

    def fake_index(doc_id, text, meta):
        calls["index"] += 1
        return 2

    monkeypatch.setattr(classify, "classify", fake_classify)
    monkeypatch.setattr(summarize, "summarize_and_extract", fake_summarize)
    monkeypatch.setattr(embed, "index_document", fake_index)
    return calls


def test_logger_lands_in_ring_buffer_with_doc_attribution():
    from app import activity

    log = activity.get_logger("test")
    before = activity.last_event_id()
    log.info("plain line")
    with activity.stage("doc-xyz", "convert"):
        log.info("inside a stage")
    new = activity.events(after=before)
    assert [e["message"] for e in new] == ["plain line", "inside a stage"]
    assert new[0]["doc_id"] is None
    assert new[1]["doc_id"] == "doc-xyz"
    assert new[1]["source"] == "test"
    assert activity.events(after=before, doc_id="doc-xyz")[0]["message"] \
        == "inside a stage"


def test_job_moves_through_stages_and_records_durations():
    from app import activity

    activity.start_job("job-1", "a.pdf", size=10)
    (job,) = [j for j in activity.jobs() if j["doc_id"] == "job-1"]
    assert job["status"] == "queued" and job["queue_position"] >= 1
    with activity.stage("job-1", "convert") as st:
        st["note"] = "1,234 chars"
    with activity.stage("job-1", "classify"):
        pass
    activity.finish_job("job-1")
    (job,) = [j for j in activity.jobs() if j["doc_id"] == "job-1"]
    assert job["status"] == "ready" and job["stage"] == "done"
    assert set(job["stages"]) == {"queued", "convert", "classify"}
    assert all(s["ms"] is not None for s in job["stages"].values())
    assert job["stages"]["convert"]["note"] == "1,234 chars"


def test_failed_stage_marks_job_error():
    from app import activity

    activity.start_job("job-2", "b.pdf")
    with pytest.raises(ValueError):
        with activity.stage("job-2", "convert"):
            raise ValueError("unreadable")
    activity.finish_job("job-2", error="unreadable")
    (job,) = [j for j in activity.jobs() if j["doc_id"] == "job-2"]
    assert job["status"] == "error" and job["error"] == "unreadable"


def test_process_file_reuses_a_finished_record(tmp_store, stub_pipeline,
                                               tmp_path):
    from app.pipeline.process import process_file

    f = tmp_path / "circular.txt"
    f.write_text("Platform screen doors must be checked weekly.")
    first = process_file(f)
    assert first["classification"]["department"] == "Safety"
    assert stub_pipeline == {"classify": 1, "summarize": 1, "index": 1}

    again = process_file(f)                 # same bytes: no model calls
    assert again["reused"] is True
    assert again["classification"]["department"] == "Safety"
    assert stub_pipeline == {"classify": 1, "summarize": 1, "index": 1}

    process_file(f, force=True)             # unless asked to
    assert stub_pipeline["classify"] == 2


def test_empty_extraction_fails_instead_of_indexing_nothing(
        tmp_store, stub_pipeline, tmp_path):
    from app.pipeline.process import process_file

    f = tmp_path / "blank.txt"
    f.write_text("   \n  ")
    with pytest.raises(ValueError, match="no text"):
        process_file(f)
    assert stub_pipeline["classify"] == 0


def test_upload_of_known_content_returns_ready_immediately(
        tmp_store, stub_pipeline, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.pipeline.process import process_file

    f = tmp_path / "known.txt"
    f.write_text("Already processed once.")
    process_file(f)
    r = TestClient(app).post(
        "/upload", files={"file": ("renamed.txt", f.read_bytes())})
    assert r.status_code == 200
    assert r.json()["status"] == "ready" and r.json()["reused"] is True


def test_organize_apply_reports_without_crashing(tmp_store, stub_pipeline,
                                                 tmp_path, monkeypatch):
    """Regression: /organize/apply read result['organized'] (no such key),
    so it copied the files and then answered 500."""
    from fastapi.testclient import TestClient

    from app.config import settings
    from app.main import app

    src = tmp_path / "in"
    src.mkdir()
    (src / "one.txt").write_text("A safety circular about doors.")
    monkeypatch.setattr(settings, "organized_dir", str(tmp_path / "out"))
    r = TestClient(app).post("/organize/apply", json={"folder": str(src)})
    assert r.status_code == 200
    body = r.json()
    assert body["planned"] == 1 and body["entries"][0]["action"] == "copied"
    assert Path(body["entries"][0]["destination"]).exists()


def test_interrupted_uploads_are_failed_on_startup(tmp_store):
    tmp_store.save_pending("p1", "half.pdf")
    assert tmp_store.fail_interrupted() == 1
    doc = tmp_store.get_document("p1")
    assert doc["status"] == "error" and "restart" in doc["error"]


def test_l2_distance_converts_to_cosine_distance():
    from app.pipeline.embed import _to_cos_dist

    # unit vectors with cos = 0.69: squared L2 = 2 - 2*0.69 = 0.62
    assert _to_cos_dist(0.62, "l2") == pytest.approx(0.31)
    assert _to_cos_dist(0.31, "cosine") == pytest.approx(0.31)


def test_activity_endpoints_shapes():
    from fastapi.testclient import TestClient

    from app import activity
    from app.main import app

    activity.get_logger("test").info("endpoint check")
    c = TestClient(app)
    logs = c.get("/activity/logs").json()
    assert logs["last_id"] >= 1
    assert any(e["message"] == "endpoint check" for e in logs["events"])
    jobs = c.get("/activity/jobs").json()
    assert {"jobs", "busy", "active"} <= set(jobs)
