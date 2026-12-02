"""Temporary opt-in runtime diagnostics for cursor-transition analysis."""

import json
import os
import atexit
import queue
import threading
import time


_ENABLED_VALUES = {"1", "true", "yes", "on"}
_enabled = os.getenv("AXIS_DIAGNOSTICS", "").strip().lower() in _ENABLED_VALUES
_path = os.getenv("AXIS_DIAGNOSTICS_LOG", "axis_diagnostics.jsonl")
_records = queue.Queue(maxsize=2048)
_writer = None
_writer_lock = threading.Lock()


def _write_records() -> None:
    try:
        with open(_path, "a", encoding="utf-8", buffering=1) as stream:
            while True:
                payload = _records.get()
                if payload is None:
                    return
                stream.write(payload + "\n")
    except Exception:
        # Diagnostics must never affect runtime control or action execution.
        return


def _ensure_writer() -> None:
    global _writer
    if _writer is not None:
        return
    with _writer_lock:
        if _writer is None:
            _writer = threading.Thread(
                target=_write_records,
                name="axis-diagnostics-writer",
                daemon=True,
            )
            _writer.start()


def _stop_writer() -> None:
    if _writer is not None:
        try:
            _records.put_nowait(None)
            _writer.join(timeout=1.0)
        except Exception:
            pass


if _enabled:
    atexit.register(_stop_writer)


def emit(event: str, **fields) -> None:
    """Append one compact JSON record when diagnostics are enabled."""
    if not _enabled:
        return

    record = {
        "event": event,
        "monotonic": time.monotonic(),
        **fields,
    }
    try:
        payload = json.dumps(record, separators=(",", ":"), default=str)
        _ensure_writer()
        _records.put_nowait(payload)
    except queue.Full:
        # Drop diagnostics under sustained load rather than blocking actions.
        pass
    except Exception:
        # Diagnostics must never affect runtime control or action execution.
        pass
