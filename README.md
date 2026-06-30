# Bengali Audio Transcription Using Whisper

A local browser interface for transcribing Bengali audio with
[Faster Whisper](https://github.com/SYSTRAN/faster-whisper).

The app lets you:

- choose an audio file from your computer
- choose a Faster Whisper model name or local model folder
- choose where to save the transcript
- watch runtime, audio progress, estimated remaining time, and transcript text live
- stop a running transcription job

## Requirements

- Python 3.10 or newer
- A Faster Whisper compatible model
- FFmpeg available to Python through `av`/Faster Whisper

## Install

```powershell
git clone https://github.com/hafizsikder/bengali-audio-transcription-using-wishper.git
cd bengali-audio-transcription-using-wishper
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS/Linux:

```bash
git clone https://github.com/hafizsikder/bengali-audio-transcription-using-wishper.git
cd bengali-audio-transcription-using-wishper
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```powershell
python run_transcriber_app.py
```

Then open:

```text
http://127.0.0.1:8765
```

## Model Choice

For Bengali interviews, small models may produce poor or wrong-script output.
Use a stronger model where possible:

- `large-v3`
- `large-v3-turbo`
- a local CTranslate2/Faster Whisper model folder

You can type a model name directly in the model field, or browse to a local
model folder that contains files such as `model.bin`, `config.json`, and
`tokenizer.json`.

By default the app uses `large-v3-turbo` unless a local folder exists at:

```text
models/faster-whisper-large-v3-turbo
```

Downloaded models can be very large. They are intentionally ignored by Git and
should not be committed to this repository.

## Transcript Output

The app writes a raw timestamped transcript to the output path you choose in
the interface. It does not force a fixed drive or folder.

The raw output format is:

```text
[00:01 - 00:08] transcript text
[00:08 - 00:14] more transcript text
```

Speaker labels and qualitative cleanup still require review, especially for
interviews with multiple speakers.

## Notes

- This app runs locally; audio files are not uploaded to a server.
- Long audio files can take a long time on CPU.
- If you have an NVIDIA GPU and a CUDA-enabled Faster Whisper install, update
  the backend settings in `transcriber_app/transcription.py` to use CUDA.
