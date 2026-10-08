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
  const dot = useRef(null);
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
      if (dot.current) {
        const level = Math.min(1, rms * 12);
        dot.current.style.transform = `scale(${1 + level * 1.6})`;
        dot.current.style.opacity = String(0.55 + level * 0.45);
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
        className="btn btn-quiet btn-sm"
        aria-label="Cancel recording"
      >
        <span className="h-2 w-2 rounded-full bg-ink/30" />
        Starting mic…
      </button>
    );
  }
  if (state === "recording") {
    return (
      <button
        type="button"
        onClick={stop}
        className="btn btn-quiet btn-sm"
        aria-label="Stop recording"
      >
        <span
          ref={dot}
          className="h-2 w-2 rounded-full bg-danger transition-transform duration-75"
        />
        <span className="tabular-nums">{fmt(elapsed)}</span> Listening · Stop
      </button>
    );
  }
  return (
    <button
      type="button"
      onClick={start}
      disabled={disabled || state === "transcribing"}
      className="btn btn-quiet btn-sm"
      aria-label="Ask by voice"
      title="Ask by voice (transcribed on this machine)"
    >
      <MicIcon />
      {state === "transcribing" ? "Transcribing…" : "Speak"}
    </button>
  );
}
