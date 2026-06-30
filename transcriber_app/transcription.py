from __future__ import annotations

import json
import queue
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from faster_whisper import WhisperModel


AUDIO_SUFFIXES = {".wav", ".mp3", ".mpeg", ".mpg", ".m4a", ".mp4", ".flac", ".ogg", ".aac", ".wma"}


def format_seconds(seconds: float | int | None) -> str:
    if seconds is None:
        return "--:--"
    total = max(0, int(round(float(seconds))))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def safe_existing_file(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    if not resolved.is_file():
        raise ValueError(f"File does not exist: {path}")
    return resolved


def ensure_parent_dir(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved


@dataclass
class ProgressEstimator:
    total_audio_seconds: float

    def estimate(self, elapsed_seconds: float, audio_seconds_done: float) -> int | None:
        if self.total_audio_seconds <= 0 or audio_seconds_done <= 0 or elapsed_seconds <= 0:
            return None
        rate = audio_seconds_done / elapsed_seconds
        if rate <= 0:
            return None
        remaining_audio = max(0.0, self.total_audio_seconds - audio_seconds_done)
        return int(round(remaining_audio / rate))


@dataclass
class TranscriptionJob:
    audio_path: Path
    model_path: str
    output_path: Path
    language: str = "bn"
    device: str = "cpu"
    compute_type: str = "int8"
    beam_size: int = 5
    event_queue: queue.Queue[dict[str, Any]] = field(default_factory=queue.Queue)
    stop_event: threading.Event = field(default_factory=threading.Event)
    started_at: float = field(default_factory=time.time)
    thread: threading.Thread | None = None
    running: bool = False

    def publish(self, event: str, **payload: Any) -> None:
        self.event_queue.put({"event": event, **payload})

    def start(self) -> None:
        self.running = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.publish("status", state="stopping", message="Stopping after current segment")

    def run(self) -> None:
        try:
            self.publish("status", state="loading", message="Loading model")
            model = WhisperModel(self.model_path, device=self.device, compute_type=self.compute_type)
            if self.stop_event.is_set():
                self.publish("status", state="stopped", message="Stopped before transcription")
                return

            self.publish("status", state="transcribing", message="Transcribing audio")
            segments, info = model.transcribe(
                str(self.audio_path),
                language=self.language or None,
                task="transcribe",
                beam_size=self.beam_size,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 250},
                word_timestamps=False,
                condition_on_previous_text=True,
            )
            estimator = ProgressEstimator(info.duration)
            ensure_parent_dir(self.output_path)
            with self.output_path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write("# Raw Faster Whisper transcript\n")
                handle.write(f"Audio: {self.audio_path}\n")
                handle.write(f"Model: {self.model_path}\n")
                handle.write(f"Language: {info.language} (probability {info.language_probability:.3f})\n")
                handle.write(f"Duration: {format_seconds(info.duration)}\n\n")
                handle.flush()
                self.publish(
                    "metadata",
                    duration=info.duration,
                    durationText=format_seconds(info.duration),
                    language=info.language,
                    languageProbability=info.language_probability,
                    outputPath=str(self.output_path),
                )
                for segment in segments:
                    if self.stop_event.is_set():
                        self.publish("status", state="stopped", message="Stopped by user")
                        return
                    text = " ".join(segment.text.strip().split())
                    if not text:
                        continue
                    line = f"[{format_seconds(segment.start)} - {format_seconds(segment.end)}] {text}"
                    handle.write(line + "\n")
                    handle.flush()
                    elapsed = time.time() - self.started_at
                    eta = estimator.estimate(elapsed, segment.end)
                    self.publish(
                        "segment",
                        line=line,
                        text=text,
                        start=segment.start,
                        end=segment.end,
                        progress=segment.end / info.duration if info.duration else 0,
                        elapsed=elapsed,
                        elapsedText=format_seconds(elapsed),
                        eta=eta,
                        etaText=format_seconds(eta),
                    )
            self.publish("status", state="done", message="Transcription complete", outputPath=str(self.output_path))
        except Exception as exc:
            self.publish("error", message=str(exc))
        finally:
            self.running = False
            self.publish("closed")


def sse_encode(payload: dict[str, Any]) -> str:
    event = payload.get("event", "message")
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
