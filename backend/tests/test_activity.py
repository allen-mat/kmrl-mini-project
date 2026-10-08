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

    def fake_classify(md, trace=None):
        calls["classify"] += 1
        return {"department": "Safety", "doc_type": "Circular",
                "date": "2026-05-01", "subject": "psd checks",
                "confidence": 0.9}

    def fake_summarize(md, followup=None, **kw):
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
    # indexed when read, re-embedded with its labels once classified
    assert stub_pipeline == {"classify": 1, "summarize": 1, "index": 2}

    again = process_file(f)                 # same bytes: no model calls
    assert again["reused"] is True
    assert again["classification"]["department"] == "Safety"
    assert stub_pipeline == {"classify": 1, "summarize": 1, "index": 2}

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


def test_summary_continues_the_classifier_conversation(monkeypatch):
    """The summary is asked as the next turn after classification, with the
    first turns byte-identical, so the server's prompt cache is reused."""
    from app.config import settings
    from app.pipeline import classify, summarize

    monkeypatch.setattr(settings, "llm_backend", "ollama")
    monkeypatch.setattr(settings, "llm_model", "qwen3:8b")
    monkeypatch.setattr(settings, "llm_think", False)
    good = {"department": "Safety", "doc_type": "Circular",
            "date": "2026-05-01", "subject": "psd", "confidence": 0.9}
    monkeypatch.setattr(classify, "chat_json_scored",
                        lambda *a, **k: (dict(good), {}))
    sent = {}

    def fake_messages(messages, temperature=0.2, json_mode=False, schema=None):
        sent["messages"] = messages
        return ('{"summary": "About doors.", "key_points": ["a"], '
                '"entities": {"deadlines": [{"date": "2026-06-01", '
                '"what": "inspect"}]}}')

    monkeypatch.setattr(summarize, "chat_messages", fake_messages)
    md = "Platform screen doors must be checked weekly."
    trace = {}
    classify.classify(md, trace=trace)
    summary, entities = summarize.summarize_and_extract(md, followup=trace)

    msgs = sent["messages"]
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user"]
    assert msgs[:2] == trace["messages"]          # identical prefix
    assert summary["summary"] == "About doors."
    assert entities["deadlines"][0]["what"] == "inspect"


def test_long_documents_do_not_use_the_followup(monkeypatch):
    """The classifier only saw an excerpt, so its conversation can't stand
    in for the full text."""
    from app.config import settings
    from app.pipeline import summarize

    monkeypatch.setattr(settings, "llm_backend", "ollama")
    called = []
    monkeypatch.setattr(summarize, "chat_messages",
                        lambda *a, **k: called.append(1) or "{}")
    monkeypatch.setattr(summarize, "_combined_pass",
                        lambda text, **k: ({"summary": "s", "key_points": []},
                                           {}))
    trace = {"messages": [{"role": "user", "content": "x"}], "reply": "{}"}
    summarize.summarize_and_extract("word " * 1200, followup=trace)  # 6k chars
    assert called == []


def test_ask_context_keeps_top_passages_and_drops_irrelevant(monkeypatch):
    from app.config import settings
    from app.routes import ask

    monkeypatch.setattr(settings, "reranker_model", "x")
    hits = [{"score": s} for s in (0.9, 0.001, 0.0005, 0.3, 0.001, 0.0)]
    kept = ask._prune(hits)
    assert [h["score"] for h in kept] == [0.9, 0.001, 0.3]   # top 2 + relevant
    monkeypatch.setattr(settings, "reranker_model", "")
    assert ask._prune(hits) == hits


def test_phase1_work_jumps_ahead_of_pending_summaries():
    """A new upload's classification runs before earlier files' summaries."""
    import threading

    from app.pipeline import process

    gate, order = threading.Event(), []
    blocker = process._submit(process._PHASE1, gate.wait)  # occupy worker
    s = process._submit(process._PHASE2, lambda: order.append("summary"))
    c = process._submit(process._PHASE1, lambda: order.append("classify"))
    gate.set()
    for f in (blocker, s, c):
        f.result(timeout=5)
    assert order == ["classify", "summary"]


def test_document_is_ready_before_its_summary(tmp_store, stub_pipeline,
                                              tmp_path, monkeypatch):
    import threading

    from app.pipeline import process, summarize

    release = threading.Event()
    real = summarize.summarize_and_extract

    def slow_summary(md, followup=None, **kw):
        release.wait(5)
        return real(md, followup)

    monkeypatch.setattr(summarize, "summarize_and_extract", slow_summary)
    f = tmp_path / "early.txt"
    f.write_text("Track inspection circular.")
    rec = process.process_file(f, wait="searchable")
    doc = tmp_store.get_document(rec["doc_id"])
    assert doc["status"] == "ready" and doc["chunks"] == 2   # searchable
    assert doc["summary"] is None                      # not yet
    release.set()
    import time
    deadline = time.time() + 5
    while (tmp_store.get_document(rec["doc_id"])["summary"] is None
           and time.time() < deadline):
        time.sleep(0.02)
    assert tmp_store.get_document(rec["doc_id"])["summary"] == "About PSDs."


def test_select_passages_keeps_ends_deadlines_and_order():
    from app.pipeline import summarize

    chunks = [{"i": i, "text": f"passage {i} " + "x" * 900,
               "embedding": [1.0, float(i % 3), float(i % 5)]}
              for i in range(30)]
    chunks[17]["text"] = "Bids must be submitted by 15/03/2026. " + "y" * 900
    chosen = summarize._select_passages(chunks)
    idx = [c["i"] for c in chosen]
    assert idx[0] == 0 and idx[-1] == 29          # opening and closing
    assert 17 in idx                              # the deadline passage
    assert idx == sorted(idx)                     # reading order
    assert len(idx) < 30                          # a selection, not all
    total = sum(min(len(c["text"]), summarize._EXCERPT_CHARS) for c in chosen)
    assert total <= summarize._FAST_BUDGET + summarize._EXCERPT_CHARS


def test_harvest_refs_finds_codes_not_dates():
    from app.pipeline.extract import harvest_refs

    text = ("See KMRL/OPS/CIR/2026/063 and KMRL-SAF-CIR-2026-014; dated "
            "2026-03-15. Also KMRL/OPS/CIR/2026/063 again and ABC-DEF-GHI.")
    assert harvest_refs(text) == ["KMRL/OPS/CIR/2026/063",
                                  "KMRL-SAF-CIR-2026-014"]


def test_long_pdfs_take_the_fast_reader(tmp_path, monkeypatch):
    import pymupdf

    from app.config import settings
    from app.pipeline import convert

    pdf = pymupdf.open()
    for n in range(8):
        page = pdf.new_page()
        page.insert_text((72, 80), f"Section {n + 1}", fontsize=20)
        page.insert_text((72, 120), f"Body text for section {n + 1} about "
                         "platform screen doors and their inspection.",
                         fontsize=10)
    path = tmp_path / "long.pdf"
    pdf.save(path)

    def no_docling():
        raise AssertionError("Docling should not run for a long PDF")

    monkeypatch.setattr(convert, "_docling", no_docling)
    monkeypatch.setattr(settings, "fast_pdf_min_pages", 6)
    md = convert.to_markdown(path)
    assert "# Section 1" in md and "# Section 8" in md
    assert "platform screen doors" in md


def test_queued_work_waits_while_someone_is_asking():
    import time

    from app.pipeline import process

    order = []
    with process.interactive():
        s = process._submit(process._PHASE2, lambda: order.append("summary"))
        c = process._submit(process._PHASE1, lambda: order.append("classify"))
        time.sleep(0.5)
        assert order == []                  # nothing starts during a question
    c.result(timeout=5)
    s.result(timeout=5)
    assert order == ["classify", "summary"]     # then in priority order
