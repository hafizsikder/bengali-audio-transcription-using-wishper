from __future__ import annotations

import string
import time
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request

from .transcription import AUDIO_SUFFIXES, TranscriptionJob, ensure_parent_dir, safe_existing_file, sse_encode


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUDIO_DIR = Path.home()
DEFAULT_OUTPUT_DIR = Path.home() / "Documents"
DEFAULT_MODEL_DIR = ROOT / "models" / "faster-whisper-large-v3-turbo"
DEFAULT_MODEL_NAME = "large-v3-turbo"

app = Flask(__name__)
current_job: TranscriptionJob | None = None


def drives() -> list[dict[str, str]]:
    found = []
    for letter in string.ascii_uppercase:
        path = Path(f"{letter}:\\")
        if path.exists():
            found.append({"name": f"{letter}:\\", "path": str(path)})
    return found


def path_item(path: Path) -> dict[str, Any]:
    is_dir = path.is_dir()
    return {
        "name": path.name or str(path),
        "path": str(path),
        "type": "dir" if is_dir else "file",
        "size": path.stat().st_size if path.is_file() else None,
    }


def list_directory(path: str | None) -> dict[str, Any]:
    if not path:
        return {"path": "", "parent": None, "items": [{"name": d["name"], "path": d["path"], "type": "dir"} for d in drives()]}
    base = Path(path).expanduser().resolve()
    if not base.exists() or not base.is_dir():
        raise ValueError(f"Directory does not exist: {path}")
    items = []
    for child in base.iterdir():
        try:
            if child.is_dir() or child.suffix.lower() in AUDIO_SUFFIXES or child.name in {"model.bin", "config.json"}:
                items.append(path_item(child))
        except OSError:
            continue
    items.sort(key=lambda item: (item["type"] != "dir", item["name"].lower()))
    parent = str(base.parent) if base.parent != base else ""
    return {"path": str(base), "parent": parent, "items": items}


@app.get("/")
def index() -> str:
    default_model = str(DEFAULT_MODEL_DIR) if DEFAULT_MODEL_DIR.exists() else DEFAULT_MODEL_NAME
    return render_template(
        "index.html",
        default_audio_dir=str(DEFAULT_AUDIO_DIR if DEFAULT_AUDIO_DIR.exists() else ""),
        default_model_dir=default_model,
        default_output_dir=str(DEFAULT_OUTPUT_DIR),
    )


@app.get("/api/list")
def api_list() -> Response:
    try:
        return jsonify(list_directory(request.args.get("path") or None))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/start")
def api_start() -> Response:
    global current_job
    if current_job and current_job.running:
        return jsonify({"error": "A transcription job is already running"}), 409
    data = request.get_json(force=True)
    try:
        audio_path = safe_existing_file(data.get("audioPath", ""))
        output_path = ensure_parent_dir(data.get("outputPath", ""))
        model_path = data.get("modelPath") or (str(DEFAULT_MODEL_DIR) if DEFAULT_MODEL_DIR.exists() else DEFAULT_MODEL_NAME)
        if Path(model_path).exists():
            model_path = str(Path(model_path).expanduser().resolve())
        current_job = TranscriptionJob(
            audio_path=audio_path,
            model_path=model_path,
            output_path=output_path,
            language=data.get("language", "bn"),
            beam_size=int(data.get("beamSize", 5)),
        )
        current_job.start()
        return jsonify({"ok": True})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/stop")
def api_stop() -> Response:
    if current_job and current_job.running:
        current_job.stop()
        return jsonify({"ok": True})
    return jsonify({"ok": False, "message": "No running job"})


@app.get("/api/events")
def api_events() -> Response:
    def stream():
        last_ping = time.time()
        while True:
            job = current_job
            if not job:
                yield sse_encode({"event": "status", "state": "idle", "message": "No job"})
                break
            try:
                payload = job.event_queue.get(timeout=1)
                yield sse_encode(payload)
                if payload.get("event") == "closed":
                    break
            except Exception:
                if time.time() - last_ping > 10:
                    yield sse_encode({"event": "ping"})
                    last_ping = time.time()
    return Response(stream(), mimetype="text/event-stream")


@app.get("/api/status")
def api_status() -> Response:
    job = current_job
    return jsonify({"running": bool(job and job.running)})


def main() -> None:
    app.run(host="127.0.0.1", port=8765, debug=False, threaded=True)


if __name__ == "__main__":
    main()
