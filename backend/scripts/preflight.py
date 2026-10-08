"""Memory preflight, run by scripts/demo*.sh before the backend starts.

    backend/.venv/bin/python backend/scripts/preflight.py --model qwen3:8b --port 8001

Frees what is safe to free and reports the rest:
  * makes sure Ollama runs with a capped prompt cache and one model at a
    time (see tune_ollama) — restarting it as a background server if not;
  * stops the OTHER demo's backend (the two must not run together on 16 GB);
  * unloads every Ollama model except --model;
  * measures free memory and whether the machine is swapping right now,
    and if it is short, names the apps using the most memory.

It never quits anyone's apps or restarts the machine: it says what to close.
Always exits 0 so a demo still starts; the verdict is printed.
"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psutil

# What one demo needs resident: model (~5.9 GB for qwen3:8b with its 4k
# context) + backend (~1.2-1.6 GB with the embedder/reranker on CPU). The
# browser and everything else come out of what is left; macOS compresses
# idle memory, so pressure and swap-ins decide the verdict more than this.
NEED_MB = 7500
DEMO_PORTS = (8000, 8001)
OLLAMA = os.environ.get("KMRL_LLM_BASE_URL", "http://localhost:11434")


def swapins() -> int:
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith("Swapins:"):
            return int(line.split(":")[1].strip().rstrip("."))
    return 0


def pressure() -> str:
    raw = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                         capture_output=True, text=True).stdout.strip()
    return {"1": "normal", "2": "warning", "4": "critical"}.get(raw, "unknown")


# Ollama's engine (llama-server) keeps a RAM cache of past prompts that by
# default grows to 8 GB — on the Air its footprint went 5.7 -> 8.3 GB within
# one session, which alone pushes a 16 GB machine into swap. 1 GB keeps the
# useful hits (the system prompt, the classifier->summary follow-up) without
# the growth. One loaded model at a time stops a stray `ollama run` of a
# second model from ever sharing memory with the demo's.
OLLAMA_ENV = {"LLAMA_ARG_CACHE_RAM": "1024",
              "OLLAMA_MAX_LOADED_MODELS": "1",
              "OLLAMA_KEEP_ALIVE": "30m"}


def _ollama_serve_proc():
    for p in psutil.process_iter(["pid", "cmdline"]):
        cmd = p.info.get("cmdline") or []
        if len(cmd) >= 2 and cmd[0].endswith("ollama") and cmd[1] == "serve":
            env = {}
            try:
                env = p.environ()
            except (psutil.AccessDenied, psutil.ZombieProcess):
                pass
            if "OLLAMA_HOST" in env and not env["OLLAMA_HOST"].endswith(
                    OLLAMA.rsplit(":", 1)[-1]):
                continue                    # some other Ollama, not ours
            return p, env
    return None, {}


def tune_ollama(log_path: Path) -> None:
    """Restart Ollama with OLLAMA_ENV if the running server lacks it.

    The menu-bar Ollama app starts its server with a fixed environment, so
    the settings can't be handed to it; instead it is quit and the same
    binary runs as a background `ollama serve`. Reopen the app any time —
    the next demo start applies the settings again.
    """
    proc, env = _ollama_serve_proc()
    if proc and all(env.get(k) == v for k, v in OLLAMA_ENV.items()):
        print("   ok: Ollama runs with a 1 GB prompt cache, one model at a time")
        return
    binary = (shutil.which("ollama")
              or "/Applications/Ollama.app/Contents/Resources/ollama")
    if proc:
        print("   restarting Ollama with a capped prompt cache (it can grow to "
              "8 GB) and one model at a time")
        # The menu-bar app restarts its server if only the server dies, so
        # the app goes first. It answers AppleScript's quit with "User
        # canceled", hence the plain terminate signal.
        for app in (p for p in psutil.process_iter(["name", "exe"])
                    if p.info.get("name") == "Ollama"):
            try:
                app.terminate()
                app.wait(timeout=10)
            except (psutil.NoSuchProcess, psutil.TimeoutExpired):
                pass
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except (psutil.NoSuchProcess, psutil.TimeoutExpired):
            pass
        for _ in range(20):                 # wait for the port to free up
            try:
                httpx.get(f"{OLLAMA}/api/tags", timeout=0.5)
                time.sleep(0.5)
            except Exception:
                break
    else:
        print("   starting Ollama with a capped prompt cache, one model at a time")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if log_path.exists() and log_path.stat().st_size > 5_000_000:
        log_path.write_bytes(b"")           # keep the log from growing forever
    subprocess.Popen([binary, "serve"], env={**os.environ, **OLLAMA_ENV},
                     stdout=open(log_path, "ab"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    for _ in range(60):
        try:
            httpx.get(f"{OLLAMA}/api/tags", timeout=1)
            print(f"   ok: Ollama back up (log: {log_path})")
            return
        except Exception:
            time.sleep(0.5)
    print("   WARNING: Ollama did not come back — run `ollama serve` by hand")


def stop_other_demo(port: int) -> None:
    for other in DEMO_PORTS:
        if other == port:
            continue
        for p in psutil.process_iter(["pid", "cmdline"]):
            cmd = " ".join(p.info.get("cmdline") or [])
            if "uvicorn" in cmd and "app.main:app" in cmd and f"--port {other}" in cmd:
                print(f"   stopping the other demo's backend on :{other} "
                      f"(pid {p.pid}) — both together don't fit in memory")
                try:
                    os.kill(p.pid, signal.SIGTERM)
                except OSError:
                    pass


def unload_other_models(model: str) -> None:
    want = model if ":" in model else f"{model}:latest"
    try:
        loaded = httpx.get(f"{OLLAMA}/api/ps", timeout=3).json().get("models", [])
    except Exception:
        return
    for m in loaded:
        name = m.get("name") or m.get("model")
        if name and name != want:
            gb = (m.get("size") or 0) / 1e9
            print(f"   unloading {name} from Ollama ({gb:.1f} GB)")
            try:
                httpx.post(f"{OLLAMA}/api/generate",
                           json={"model": name, "keep_alive": 0}, timeout=15)
            except Exception:
                pass


def top_apps(n: int = 5) -> list[tuple[str, int]]:
    by_name: dict[str, int] = {}
    for p in psutil.process_iter(["name", "memory_info"]):
        mi = p.info.get("memory_info")
        if mi and p.info.get("name"):
            by_name[p.info["name"]] = by_name.get(p.info["name"], 0) + mi.rss
    ours = {"ollama", "llama-server", "Ollama"}
    rows = sorted(((k, v) for k, v in by_name.items() if k not in ours),
                  key=lambda kv: -kv[1])
    return [(k, v // 1_048_576) for k, v in rows[:n]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--port", type=int, required=True)
    args = ap.parse_args()
    if sys.platform != "darwin":
        print("   preflight: macOS only, skipped")
        return

    tune_ollama(Path(__file__).resolve().parents[2] / "data" / "ollama.log")
    stop_other_demo(args.port)
    unload_other_models(args.model)
    time.sleep(1)

    s0 = swapins()
    time.sleep(3)
    rate = (swapins() - s0) / 3
    vm = psutil.virtual_memory()
    free_mb = vm.available // 1_048_576
    # this demo's own backend is restarted right after preflight, so the
    # memory it holds now is available to the new one
    for p in psutil.process_iter(["cmdline", "memory_info"]):
        cmd = " ".join(p.info.get("cmdline") or [])
        if ("uvicorn" in cmd and "app.main:app" in cmd
                and f"--port {args.port}" in cmd and p.info.get("memory_info")):
            free_mb += p.info["memory_info"].rss // 1_048_576
    # our model may already be resident; count it as available to us
    try:
        loaded = httpx.get(f"{OLLAMA}/api/ps", timeout=3).json().get("models", [])
        free_mb += sum((m.get("size") or 0) for m in loaded) // 1_048_576
    except Exception:
        pass
    level = pressure()
    print(f"   memory: {free_mb / 1024:.1f} GB available for the demo, pressure "
          f"{level}, {rate:.0f} swap-ins/s")

    if level == "normal" and rate < 100 and free_mb >= NEED_MB:
        print("   ok: enough memory")
        return
    print("   WARNING: memory is tight — answers may take minutes instead of "
          "seconds.")
    print(f"   The demo wants about {NEED_MB / 1024:.1f} GB. Biggest users "
          "right now:")
    for name, mb in top_apps():
        print(f"     {mb / 1024:5.1f} GB  {name}")
    print("   Close what you can (browsers with many tabs, IDEs, other "
          "Python jobs). If it stays tight, restart the Mac before presenting.")


if __name__ == "__main__":
    main()
