import { useEffect, useRef, useState } from "react";
import { api } from "../api";

// Microphone button for the Ask composer. Records in the browser, then the
// backend transcribes it with Whisper on this machine (no cloud speech API).
// The text lands in the composer to be checked before sending.

function MicIcon() {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
    </svg>
  );
}

function StopIcon() {
  return (
    <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
      <rect width="10" height="10" rx="2.5" fill="currentColor" />
    </svg>
  );
}

// Waveform bars: each one is driven by the live input level in tick(),
// with its own weight so the shape reads as speech rather than a meter.
const BAR_WEIGHTS = [0.45, 0.75, 1, 0.85, 0.6, 0.9, 0.5];

const fmt = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

// The mic takes a moment to come alive after it is granted — longer on
// Bluetooth headsets, which switch profile first — and until then it
// delivers digital silence. Showing "recording" at that point made people
// talk into the gap, so the button says "Starting mic…" until real audio
// arrives, and only then shows the timer. The recorder itself runs from the
// start, so nothing said after the timer appears is lost.
const LIVE_LEVEL = 1e-5; // above digital silence; room noise is ~1e-3
const LIVE_TIMEOUT_MS = 2500; // a device that never reports: show it anyway

export function VoiceButton({ onText, onError, disabled }) {
  const [limit, setLimit] = useState(0); // 0 = voice unavailable
  // idle | starting | recording | transcribing
  const [state, setState] = useState("idle");
  const [elapsed, setElapsed] = useState(0);
  const rec = useRef(null);
  const bars = useRef(null);
  const cancelled = useRef(false);

  useEffect(() => {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) return;
    api
      .voiceStatus()
      .then((r) => r.available && setLimit(r.max_seconds))
      .catch(() => {});
    return () => release();
  }, []);

  function release() {
    const r = rec.current;
    if (!r) return;
    clearInterval(r.timer);
    cancelAnimationFrame(r.frame);
    r.stream.getTracks().forEach((t) => t.stop());
    r.audio?.close().catch(() => {});
  }

  async function start() {
    setState("starting");
    cancelled.current = false;
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      setState("idle");
      onError(
        e.name === "NotAllowedError"
          ? "Microphone access is blocked. Allow it for this site in the browser's settings."
          : "No microphone was found.",
      );
      return;
    }
    if (cancelled.current) {
      // cancelled while the browser was still granting the mic
      stream.getTracks().forEach((t) => t.stop());
      setState("idle");
      return;
    }
    const recorder = new MediaRecorder(stream);
    const chunks = [];
    const r = {
      recorder,
      stream,
      timer: 0,
      frame: 0,
      audio: null,
      live: false,
    };
    rec.current = r;
    recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    recorder.onstop = async () => {
      release();
      rec.current = null;
      if (!r.live) {
        setState("idle"); // stopped before the mic came alive: nothing said
        return;
      }
      const blob = new Blob(chunks, {
        type: recorder.mimeType || "audio/webm",
      });
      setState("transcribing");
      try {
        const res = await api.transcribe(blob);
        if (res.text) onText(res.text);
        else
          onError(
            "Didn't catch any speech. Try again, a little closer to the mic.",
          );
      } catch (e) {
        onError(e.message);
      } finally {
        setState("idle");
      }
    };

    // Watch the input level: it tells us when the mic is really live, and
    // drives the dot so the speaker can see they are being heard.
    let analyser = null;
    let samples = null;
    try {
      r.audio = new AudioContext();
      await r.audio.resume();
      analyser = r.audio.createAnalyser();
      analyser.fftSize = 1024;
      r.audio.createMediaStreamSource(stream).connect(analyser);
      samples = new Float32Array(analyser.fftSize);
    } catch {
      analyser = null; // no Web Audio: fall back to the timeout below
    }
    const t0 = performance.now();
    const goLive = () => {
      r.live = true;
      const began = Date.now();
      setElapsed(0);
      setState("recording");
      r.timer = setInterval(() => {
        const sec = Math.floor((Date.now() - began) / 1000);
        setElapsed(sec);
        if (sec >= limit && recorder.state === "recording") recorder.stop();
      }, 250);
    };
    const tick = () => {
      let peak = 0;
      let rms = 0;
      if (analyser) {
        analyser.getFloatTimeDomainData(samples);
        for (const v of samples) {
          peak = Math.max(peak, Math.abs(v));
          rms += v * v;
        }
        rms = Math.sqrt(rms / samples.length);
      }
      if (
        !r.live &&
        (peak > LIVE_LEVEL || performance.now() - t0 > LIVE_TIMEOUT_MS)
      )
        goLive();
      if (bars.current) {
        const level = Math.min(1, rms * 18);
        const t = performance.now() / 140;
        [...bars.current.children].forEach((bar, i) => {
          // a gentle idle sway so the wave looks alive in a quiet room
          const wobble = 0.5 + 0.5 * Math.sin(t + i * 1.7);
          const h = Math.min(
            1,
            0.28 + 0.26 * wobble * BAR_WEIGHTS[i] + level * BAR_WEIGHTS[i] * (0.6 + 0.4 * wobble) * 0.6,
          );
          bar.style.transform = `scaleY(${h})`;
        });
      }
      r.frame = requestAnimationFrame(tick);
    };
    recorder.start();
    r.frame = requestAnimationFrame(tick);
  }

  function stop() {
    cancelled.current = true;
    const recorder = rec.current?.recorder;
    if (recorder && recorder.state === "recording") recorder.stop();
  }

  if (!limit) return null;
  if (state === "starting") {
    return (
      <button
        type="button"
        onClick={stop}
        className="voice-pill"
        data-state="starting"
        aria-label="Cancel recording"
      >
        <span className="voice-spin" aria-hidden="true" />
        Starting mic…
        <span className="voice-x" aria-hidden="true">×</span>
      </button>
    );
  }
  if (state === "recording") {
    return (
      <button
        type="button"
        onClick={stop}
        className="voice-pill"
        data-state="recording"
        aria-label="Stop recording"
        title="Stop and transcribe"
      >
        <span className="voice-rec" aria-hidden="true" />
        <span ref={bars} className="voice-wave" aria-hidden="true">
          {BAR_WEIGHTS.map((_, i) => (
            <i key={i} />
          ))}
        </span>
        <span className="tabular-nums">{fmt(elapsed)}</span>
        <span className="voice-stop">
          <StopIcon />
        </span>
        <span
          className="voice-progress"
          style={{ transform: `scaleX(${Math.min(1, elapsed / limit)})` }}
          aria-hidden="true"
        />
      </button>
    );
  }
  if (state === "transcribing") {
    return (
      <span className="voice-pill" data-state="transcribing" role="status">
        <span className="voice-wave voice-wave-idle" aria-hidden="true">
          {BAR_WEIGHTS.slice(0, 5).map((_, i) => (
            <i key={i} style={{ animationDelay: `${i * 110}ms` }} />
          ))}
        </span>
        <span className="voice-shimmer">Transcribing…</span>
      </span>
    );
  }
  return (
    <button
      type="button"
      onClick={start}
      disabled={disabled}
      className="btn btn-quiet btn-sm"
      aria-label="Ask by voice"
      title="Ask by voice (transcribed on this machine)"
    >
      <MicIcon />
      Speak
    </button>
  );
}
