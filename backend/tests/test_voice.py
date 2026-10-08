"""Voice questions: decoding and the transcribe route (no Whisper load)."""
import io
import wave

import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.pipeline import transcribe


def _wav(seconds: float, rate: int = 44100) -> bytes:
    t = np.arange(int(seconds * rate)) / rate
    pcm = (np.sin(2 * np.pi * 440 * t) * 8000).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def test_decode_resamples_to_16k_mono(tmp_path):
    p = tmp_path / "a.wav"
    p.write_bytes(_wav(1.0))
    audio = transcribe.decode(str(p))
    assert audio.dtype == np.float32
    assert abs(len(audio) - 16000) < 400
    assert 0.1 < np.abs(audio).max() <= 1.0


def test_a_click_of_the_mic_returns_no_text(monkeypatch):
    monkeypatch.setattr(transcribe, "_get_model", lambda: 1 / 0)  # never loaded
    r = TestClient(app).post("/ask/transcribe",
                             files={"audio": ("q.wav", _wav(0.1), "audio/wav")})
    assert r.status_code == 200
    assert r.json()["text"] == ""


def test_garbage_audio_is_a_422_not_a_500():
    r = TestClient(app).post("/ask/transcribe",
                             files={"audio": ("q.webm", b"not audio", "audio/webm")})
    assert r.status_code == 422


def test_voice_can_be_switched_off(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "whisper_model", "")
    c = TestClient(app)
    assert c.get("/ask/voice").json()["available"] is False
    r = c.post("/ask/transcribe", files={"audio": ("q.wav", _wav(1), "audio/wav")})
    assert r.status_code == 503
