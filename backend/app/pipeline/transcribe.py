"""Voice questions: speech -> text with Whisper, on this machine.

The browser records the question (MediaRecorder, webm/opus) and posts it
here; nothing leaves the Mac — the same rule as every other model in the
app. Browser speech recognition (webkitSpeechRecognition) was rejected
because Chrome sends the audio to Google.

base.en with int8 on the CPU: ~150 MB, 7 s of speech in ~0.9 s on the M4
Air, and it keeps the GPU free for the LLM (the same reason the embedder
runs on the CPU — see config.model_device). Loaded on first use, then kept.
"""
import threading
import time

import numpy as np

from app import activity
from app.config import settings

log = activity.get_logger("voice")

_model = None
_lock = threading.Lock()

# Station and system names Whisper would otherwise spell phonetically.
_VOCAB = ("KMRL, Kochi Metro, Aluva, Muttom, Edappally, Palarivattom, "
          "Kalamassery, Vyttila, Ernakulam, PSD, RTI, noting, circular")


def available() -> bool:
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return bool(settings.whisper_model)


def _get_model():
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            t = time.time()
            _model = WhisperModel(settings.whisper_model, device="cpu",
                                  compute_type="int8", cpu_threads=4)
            log.info("Whisper %s loaded in %.1fs", settings.whisper_model,
                     time.time() - t)
        return _model


def decode(path: str, rate: int = 16000) -> np.ndarray:
    """Any browser recording -> 16 kHz mono float32.

    Done here with PyAV directly: faster-whisper's own decoder passes an
    argument PyAV 19 no longer accepts.
    """
    import av
    out = []
    with av.open(path) as container:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
        for frame in container.decode(audio=0):
            out += [f.to_ndarray().reshape(-1) for f in resampler.resample(frame)]
        out += [f.to_ndarray().reshape(-1) for f in resampler.resample(None)]
    if not out:
        return np.zeros(0, np.float32)
    return np.concatenate(out).astype(np.float32) / 32768.0


def transcribe(path: str) -> dict:
    audio = decode(path)
    seconds = len(audio) / 16000
    if seconds < 0.3:
        return {"text": "", "seconds": round(seconds, 1)}
    audio = audio[: 16000 * settings.whisper_max_seconds]
    t = time.time()
    segments, _info = _get_model().transcribe(
        audio, language="en", beam_size=1, vad_filter=True,
        initial_prompt=_VOCAB)
    text = " ".join(s.text.strip() for s in segments).strip()
    took = time.time() - t
    log.info("Transcribed %.1fs of speech in %.1fs", seconds, took)
    return {"text": text, "seconds": round(seconds, 1),
            "took_ms": int(took * 1000)}
