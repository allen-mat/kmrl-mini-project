"""Memory watchdog: notice swapping before it ruins a session, and act.

On the 16 GB Air the model (~5.5 GB), this backend and a browser fit, but
anything extra — a second Ollama model, the other demo, a heavy app — pushes
macOS into swap, and then an answer that takes 8 s takes minutes (once 1,125
s). How full swap is says little: macOS keeps old swap allocated long after
the pressure has passed. What matters is whether the system is *paging right
now*, so this reads two live signals:

  * the kernel's memory-pressure level (normal / warning / critical), the
    same one Activity Monitor's pressure graph shows;
  * swap-ins per second since the last check — pages being read back from
    disk, which is what makes the model crawl.

A thread checks every 20 s. When memory is tight it does the safe things on
its own — unloads any other Ollama model (one stray `ollama run` holds
another 2-6 GB) and frees Python garbage — and logs one line to the Activity
view saying what it did and what a person should do (close apps). It never
closes anyone's apps or restarts anything.
"""
import gc
import subprocess
import sys
import threading
import time

from app import activity
from app.config import settings

log = activity.get_logger("system")

_INTERVAL_S = 20
# Sustained page-ins above this mean the model is being read back from disk.
_SWAPIN_PER_S = 100

_LEVELS = {1: "normal", 2: "warning", 4: "critical"}
_state: dict = {"last_swapins": None, "last_t": None, "rate": 0.0,
                "status": "normal", "evicted": []}


def _sysctl(name: str) -> str | None:
    try:
        return subprocess.run(["sysctl", "-n", name], capture_output=True,
                              text=True, timeout=2).stdout.strip() or None
    except Exception:
        return None


def _pressure() -> str:
    if sys.platform == "darwin":
        raw = _sysctl("kern.memorystatus_vm_pressure_level")
        if raw and raw.isdigit():
            return _LEVELS.get(int(raw), "normal")
    import psutil

    pct = psutil.virtual_memory().percent
    return "critical" if pct > 95 else "warning" if pct > 88 else "normal"


def _swapins() -> int | None:
    """Pages read back from swap since boot (vm_stat's "Swapins").

    Not psutil's `sin`: on macOS that counts every page-in, including
    ordinary file reads, so loading a model would look like swapping.
    """
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["vm_stat"], capture_output=True, text=True,
                                 timeout=2).stdout
            for line in out.splitlines():
                if line.startswith("Swapins:"):
                    return int(line.split(":")[1].strip().rstrip("."))
        except Exception:
            return None
    import psutil

    try:
        return int(psutil.swap_memory().sin) // 4096
    except Exception:
        return None


def snapshot() -> dict:
    """Current memory picture, for /health, /system and the watchdog."""
    import psutil

    now, sin = time.monotonic(), _swapins()
    last, last_t = _state["last_swapins"], _state["last_t"]
    if sin is not None and last is not None and now > last_t:
        _state["rate"] = max(0.0, (sin - last) / (now - last_t))
    _state["last_swapins"], _state["last_t"] = sin, now

    vm, sw = psutil.virtual_memory(), psutil.swap_memory()
    pressure = _pressure()
    swapping = _state["rate"] > _SWAPIN_PER_S
    try:
        backend_mb = psutil.Process().memory_info().rss / 1_048_576
    except Exception:
        backend_mb = None
    return {
        "pressure": pressure,
        "swapping": swapping,
        "tight": pressure != "normal" or swapping,
        "swapins_per_s": round(_state["rate"]),
        "ram_total_mb": round(vm.total / 1_048_576),
        "ram_available_mb": round(vm.available / 1_048_576),
        "swap_used_mb": round(sw.used / 1_048_576),
        "swap_total_mb": round(sw.total / 1_048_576),
        "backend_mb": round(backend_mb) if backend_mb else None,
    }


def evict_other_models() -> list[str]:
    """Unload every Ollama model except the one this app uses."""
    if settings.llm_backend != "ollama":
        return []
    import httpx

    ours = settings.llm_model.split(":")[0] + ":" + (
        settings.llm_model.split(":")[1] if ":" in settings.llm_model
        else "latest")
    evicted = []
    try:
        loaded = httpx.get(f"{settings.llm_base_url}/api/ps",
                           timeout=2).json().get("models", [])
        for m in loaded:
            name = m.get("name") or m.get("model")
            if name and name != ours:
                httpx.post(f"{settings.llm_base_url}/api/generate",
                           json={"model": name, "keep_alive": 0}, timeout=10)
                evicted.append(name)
    except Exception as e:
        log.debug("Could not check Ollama's loaded models: %s", e)
    if evicted:
        log.warning("Unloaded %s from Ollama to free memory for %s",
                    ", ".join(evicted), settings.llm_model)
    return evicted


def _check() -> None:
    snap = snapshot()
    was = _state["status"]
    now = "tight" if snap["tight"] else "normal"
    if now == "tight":
        evicted = evict_other_models()
        gc.collect()
        if was != "tight":
            log.warning(
                "Memory is tight (pressure %s, %d swap-ins/s, %s MB free). "
                "Answers will slow down sharply until memory is freed — close "
                "other apps (browsers, IDEs) or the other demo.%s",
                snap["pressure"], snap["swapins_per_s"],
                f"{snap['ram_available_mb']:,}",
                f" Already unloaded: {', '.join(evicted)}." if evicted else "")
    elif was == "tight":
        log.info("Memory back to normal")
    _state["status"] = now


def _loop() -> None:
    snapshot()                          # prime the swap-in counter
    while True:
        time.sleep(_INTERVAL_S)
        try:
            _check()
        except Exception as e:          # the watchdog must never die loudly
            log.debug("Memory check failed: %s", e)


def start() -> None:
    threading.Thread(target=_loop, name="memory-watchdog",
                     daemon=True).start()
