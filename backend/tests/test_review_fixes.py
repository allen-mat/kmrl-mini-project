"""Fixes from the 2026-10-08 new-user test pass, with the LLM mocked."""
import json
import queue
import sys
from concurrent.futures import Future
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline import llm  # noqa: E402


def test_label_probability_renormalises_over_allowed_labels():
    content = '{"department": "Maintenance", "doc_type": "Report"}'
    tokens = [{"token": '{"', "logprob": 0.0},
              {"token": "department", "logprob": 0.0},
              {"token": '": "', "logprob": 0.0},
              {"token": "Maintenance", "logprob": -1.2,
               "top_logprobs": [
                   {"token": "Transport", "logprob": -0.5},    # not allowed
                   {"token": "Operations", "logprob": -1.2},
                   {"token": "Maintenance", "logprob": -1.2}]}]
    p = llm._label_probability(content, tokens, "department",
                               ["Operations", "Maintenance", "Safety"])
    assert p == 0.5             # two allowed labels, equally likely


def test_strip_fences_unwraps_a_fenced_reply():
    assert llm.strip_fences("```markdown\n# Noting\n**Subject**\n```") == \
        "# Noting\n**Subject**"
    assert llm.strip_fences("plain answer") == "plain answer"


def test_followup_without_a_rewrite_searches_with_the_previous_question(
        monkeypatch):
    from app.routes import ask

    q = "Did that show up in the September incident log too?"
    monkeypatch.setattr(ask, "chat", lambda *a, **k: q)   # rewriter no-op
    history = [{"role": "user", "content": "Which trainsets had HVAC failures?"},
               {"role": "assistant", "content": "TS-07, TS-11 and TS-19."}]
    out = ask._standalone_question(q, history)
    assert "HVAC" in out and "incident log" in out


def test_counting_questions_are_detected():
    from app.routes import ask

    assert ask._is_aggregate("Which station had the most expired extinguishers?")
    assert ask._is_aggregate("How many stations were audited?")
    assert not ask._is_aggregate("Who issued the CCTV circular?")


def test_prompt_carries_todays_date_only_when_it_matters():
    from app.routes import ask

    assert "Today's date:" in ask._prompt("What applies now?", ["[1] t"], [])
    assert "Today's date:" in ask._prompt(
        "Retention?", ["[1] t\n(Date check: … is AFTER today …)"], [])
    assert "Today's date:" not in ask._prompt("Onam timings?", ["[1] t"], [])


def test_actions_put_upcoming_before_passed(monkeypatch, tmp_path):
    from app import store
    from app.routes import documents

    monkeypatch.setattr(store, "_DB_PATH", tmp_path / "documents.db")
    ents = {"deadlines": [{"date": "2000-01-01", "what": "old"},
                          {"date": "2999-01-01", "what": "future"},
                          {"date": None, "what": "undated"}]}
    store.save_document("d1", "a.txt", {"department": "HR", "doc_type": "Policy",
                                        "date": None, "subject": "x",
                                        "confidence": 1.0},
                        {"summary": "s", "key_points": []}, "text", 1,
                        entities=ents)
    got = documents.upcoming_actions()
    whats = [a["what"] for a in got["actions"] if a["doc_id"] == "d1"]
    assert whats == ["future", "undated", "old"]
    assert [a["passed"] for a in got["actions"] if a["doc_id"] == "d1"] == \
        [False, False, True]


def test_preempted_summary_goes_back_in_the_queue(monkeypatch):
    from app.pipeline import process

    q: "queue.PriorityQueue" = queue.PriorityQueue()
    monkeypatch.setattr(process, "_QUEUE", q)
    calls = {"n": 0}

    def summary():
        calls["n"] += 1
        if calls["n"] == 1:
            raise llm.Preempted()           # an Ask arrived mid-summary
        return "done"

    fut: Future = Future()
    q.put((process._PHASE2, 0, summary, fut))
    worker = __import__("threading").Thread(target=process._work, daemon=True)
    worker.start()
    assert fut.result(timeout=5) == "done"
    assert calls["n"] == 2


def test_amounts_without_a_number_are_dropped():
    from app.pipeline import extract

    got = extract.clean_entities({"amounts": ["Rs crore", "Rs. 2.4 crore"]})
    assert got["amounts"] == ["Rs. 2.4 crore"]


def test_issued_on_is_kept_from_the_summary_reply():
    from app.pipeline import summarize

    _, ents = summarize._parse_combined(json.loads(
        '{"summary": "s", "key_points": [], "issued_on": "2026-10-02", '
        '"entities": {}}'))
    assert ents["issued_on"] == "2026-10-02"


def test_effect_notes_flag_only_future_changes():
    from app.routes import ask

    assert "AFTER today" in ask.effect_notes(
        "45 days instead of 30 with effect from 01 November 2999.")
    assert ask.effect_notes("effective from 1 October 2001") == ""
    assert ask.effect_notes("no dates here") == ""


def test_ground_drops_unstated_dates_and_the_issuer():
    from app.pipeline import extract

    md = ("Metro services extended until 11:30 PM from 4 to 7 September 2026. "
          "Failures peaked in April and May. Issued by the General Manager "
          "(Operations). To: All station controllers")
    got = extract.ground({"dates": ["2026-09-04", "2025-04-01"],
                          "addressed_to": ["General Manager (Operations)",
                                           "All station controllers"]}, md)
    assert got["dates"] == ["2026-09-04"]
    assert got["addressed_to"] == ["All station controllers"]


def test_organize_skips_hidden_folders(monkeypatch, tmp_path):
    from app.routes import organize

    (tmp_path / ".raw").mkdir()
    (tmp_path / ".raw" / "draft.md").write_text("draft")
    (tmp_path / "real.txt").write_text("real document")
    seen = []
    monkeypatch.setattr(organize, "process_file",
                        lambda p, **k: seen.append(p.name) or (_ for _ in ()).throw(RuntimeError("stop")))
    organize._plan_folder(tmp_path, apply=False)
    assert seen == ["real.txt"]


def test_login_throttle_is_per_username(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from app.config import settings
    from app.main import app
    from app.routes import auth_routes

    monkeypatch.setattr(settings, "chroma_dir", str(tmp_path / "c"))
    monkeypatch.setattr(settings, "warm_pipeline", False)
    auth_routes._fails.clear()
    c = TestClient(app)
    codes = [c.post("/auth/login", json={"username": "ghost", "password": "x"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
    # another user on the same machine can still sign in
    ok = c.post("/auth/login", json={"username": "officer", "password": "officer@2026"})
    assert ok.status_code == 200
    auth_routes._fails.clear()


def test_reference_notes_flag_missing_annexures():
    from app.routes import ask

    passage = "All payments through the bank account (details given in Annexure 1)."
    assert "Annexure 1" in ask.reference_notes(passage, passage)
    with_annex = passage + "\n\nAnnexure 1\nRent: Rs. 20,000 per month"
    assert ask.reference_notes(passage, with_annex) == ""
    titled = passage + "\n\n## ANNEXURE 1: List of services\nWorkstations: 4"
    assert ask.reference_notes(passage, titled) == ""
    # a sentence wrapped onto a new line is not the annexure itself
    wrapped = ("services listed in\nAnnexure 1 for the purpose of business "
               "incubation for a period of 11 months")
    assert "Annexure 1" in ask.reference_notes(passage, passage + "\n" + wrapped)


def test_two_part_questions_keep_more_passages(monkeypatch):
    from app.config import settings
    from app.routes import ask

    monkeypatch.setattr(settings, "reranker_model", "x")
    hits = [{"score": s} for s in (0.9, 0.5, 0.01, 0.01, 0.0)]
    assert len(ask._prune(hits, question="When is it due?")) == 2
    assert len(ask._prune(hits, question="When is it due, and who are the parties?")) == 4


def test_missing_annexure_note_only_when_answer_found_nothing():
    from app.routes import ask

    cov = {"refs": ["this passage refers to Annexure 1, which is not part of "
                    "this document's text in the archive"]}
    assert "Annexure 1" in ask._coverage_note(cov, "The rent is not mentioned.")
    assert ask._coverage_note(cov, "The rent is Rs. 20,000 a month [1].") == ""
