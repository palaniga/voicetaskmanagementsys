import argparse
import inspect
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import requests
import asyncio

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional dependency for test environments
    load_dotenv = None

try:
    from googletrans import Translator
except ImportError:  # pragma: no cover - optional dependency for test environments
    Translator = None

try:
    import speech_recognition as sr
except ImportError:  # pragma: no cover - optional dependency for test environments
    sr = None

try:
    import pyaudio  # noqa: F401
except ImportError:  # pragma: no cover - optional dependency for test environments
    pyaudio = None


def load_environment_file(env_path: Optional[Path] = None) -> None:
    path = env_path or Path(__file__).resolve().parent / ".env"
    if not path.exists():
        return

    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_environment_file()

VIKUNJA_BASE_URL = os.getenv("VIKUNJA_BASE_URL", "http://localhost:3456")
VIKUNJA_API_TOKEN = os.getenv("VIKUNJA_API_TOKEN", "")
VIKUNJA_PROJECT_ID = os.getenv("VIKUNJA_PROJECT_ID", "1")
TASKS_FILE = Path(__file__).resolve().parent / "files" / "tasks.json"
DEFAULT_SOURCE_LANGUAGE = os.getenv("SOURCE_LANGUAGE", "hi-IN")
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
SARVAM_BASE_URL = os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai")


def _sarvam_headers() -> dict:
    if not SARVAM_API_KEY:
        raise RuntimeError("SARVAM_API_KEY is not configured. Add it to your .env file.")
    return {"api-subscription-key": SARVAM_API_KEY}


def transcribe_audio(audio_bytes: bytes, filename: str, content_type: str, source_language: str) -> dict:
    """Use Sarvam Saaras v3 to transcribe and translate short recorded audio."""
    if not audio_bytes:
        raise ValueError("Audio is required")

    files = {"file": (filename or "recording.webm", audio_bytes, content_type or "audio/webm")}
    data = {
        "model": "saaras:v3",
        "language_code": source_language or "unknown",
        "mode": "translate",
    }
    try:
        response = requests.post(
            f"{SARVAM_BASE_URL}/speech-to-text", headers=_sarvam_headers(), files=files, data=data, timeout=45
        )
        response.raise_for_status()
        result = response.json()
    except requests.RequestException as exc:
        raise RuntimeError(f"Sarvam speech-to-text request failed: {exc}") from exc
    except ValueError as exc:
        raise RuntimeError("Sarvam speech-to-text returned an invalid response") from exc

    transcript = (result.get("transcript") or "").strip()
    if not transcript:
        raise RuntimeError("Sarvam speech-to-text returned no transcript")
    return {"text": transcript, "language_code": result.get("language_code", source_language)}


def synthesize_speech(text: str, language_code: str = "en-IN") -> str:
    """Return Sarvam Bulbul v3 WAV audio as a base64 string."""
    if not text.strip():
        raise ValueError("Text is required")
    payload = {
        "model": "bulbul:v3",
        "text": text[:2500],
        "language_code": language_code,
        "speaker": "shubh",
        "output_audio_codec": "wav",
    }
    try:
        response = requests.post(f"{SARVAM_BASE_URL}/text-to-speech", headers={**_sarvam_headers(), "Content-Type": "application/json"}, json=payload, timeout=45)
        response.raise_for_status()
        result = response.json()
    except requests.RequestException as exc:
        raise RuntimeError(f"Sarvam text-to-speech request failed: {exc}") from exc
    except ValueError as exc:
        raise RuntimeError("Sarvam text-to-speech returned an invalid response") from exc

    audios = result.get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam text-to-speech returned no audio")
    return audios[0]


def build_task_payload(title: str, description: str) -> dict:
    return {"title": title, "description": description}


def get_auth_headers() -> dict:
    headers = {"Content-Type": "application/json"}
    if VIKUNJA_API_TOKEN:
        headers["Authorization"] = f"Bearer {VIKUNJA_API_TOKEN}"
    return headers


def _ensure_task_store() -> Path:
    TASKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    return TASKS_FILE


def _load_local_tasks() -> list[dict]:
    path = _ensure_task_store()
    if not path.exists():
        return []

    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (json.JSONDecodeError, OSError):
        return []

    if isinstance(data, list):
        return data
    return []


def _save_local_tasks(tasks: list[dict]) -> None:
    path = _ensure_task_store()
    with path.open("w", encoding="utf-8") as handle:
        json.dump(tasks, handle, indent=2)
        handle.write("\n")


def _create_local_task(title: str, description: str, reason: str) -> dict:
    tasks = _load_local_tasks()
    task_id = max((task.get("id", 0) for task in tasks), default=0) + 1
    task = {
        "id": task_id,
        "title": title,
        "description": description,
        "source": "local-fallback",
        "reason": reason,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    tasks.append(task)
    _save_local_tasks(tasks)
    return task


def create_task(title: str, description: str) -> dict:
    payload = build_task_payload(title, description)
    headers = get_auth_headers()

    try:
        response = requests.put(
            f"{VIKUNJA_BASE_URL}/api/v1/projects/{VIKUNJA_PROJECT_ID}/tasks",
            json=payload,
            headers=headers,
            timeout=10,
        )
    except requests.RequestException as exc:
        return _create_local_task(title, description, f"request_error:{exc}")

    if response.status_code == 401:
        raise RuntimeError("Vikunja authentication failed. Set a valid VIKUNJA_API_TOKEN or configure the app credentials.")

    if response.status_code >= 400:
        return _create_local_task(title, description, f"remote_status:{response.status_code}")

    try:
        response.raise_for_status()
    except requests.HTTPError:
        return _create_local_task(title, description, f"remote_status:{response.status_code}")

    try:
        data = response.json()
    except ValueError:
        data = {}

    if isinstance(data, dict):
        data.setdefault("source", "vikunja")
    return data


def translate_to_english(text: str, source_language: str) -> str:
    if source_language.lower().startswith("en"):
        return text
    if Translator is None:
        raise RuntimeError("Translation support is not installed. Install the project dependencies and try again.")

    language = source_language.split("-", 1)[0].lower()
    translator = Translator()
    try:
        result = translator.translate(text, src=language, dest="en")
        if inspect.isawaitable(result):
            result = asyncio.run(result)
        translated_text = getattr(result, "text", "").strip()
        if not translated_text:
            raise RuntimeError("The translation service returned no text.")
        return translated_text
    except Exception as exc:
        raise RuntimeError(f"Could not translate the recognized speech to English: {exc}") from exc


def listen_for_speech(source_language: str, timeout: int = 10) -> str:
    if sr is None:
        raise RuntimeError("speech_recognition is not installed")
    if pyaudio is None:
        raise RuntimeError("PyAudio is not installed. Install it with: pip install pyaudio")

    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        print("Listening for your task request...")
        audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=10)

    return transcribe_audio(audio.get_wav_data(), "recording.wav", "audio/wav", source_language)["text"]


def speak(text: str) -> str:
    """Generate confirmation speech through Sarvam (used by API consumers)."""
    return synthesize_speech(text)


def extract_task_details(voice_text: str) -> tuple[str, str]:
    normalized = voice_text.strip()
    if not normalized:
        raise ValueError("Voice text is empty")

    if "\n" in normalized:
        title, description = normalized.split("\n", 1)
    else:
        title = normalized
        description = normalized

    title = title.strip().strip(".-: ")
    description = description.strip()
    if not title:
        title = "Voice task"
    if not description:
        description = f"Created from voice input: {title}"

    title = title[:80].strip()
    return title, description


def process_voice_text(voice_text: str, source_language: str = "en-US") -> dict:
    english_text = translate_to_english(voice_text, source_language)
    title, description = extract_task_details(english_text)
    task = create_task(title, description)
    return {"task": task, "recognized_text": voice_text, "english_text": english_text}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a Vikunja task from speech or text")
    parser.add_argument("--source-language", default=DEFAULT_SOURCE_LANGUAGE, help="Speech source language code, e.g. hi-IN")
    parser.add_argument("--timeout", type=int, default=10, help="Seconds to listen for speech")
    parser.add_argument("--no-speak", action="store_true", help="Skip spoken confirmation")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    raw_text = listen_for_speech(args.source_language, timeout=args.timeout)

    print(f"Recognized text: {raw_text}")

    # Saaras v3 returns English text because listen_for_speech uses mode="translate".
    result = process_voice_text(raw_text, "en-IN")
    print(f"English version: {result['english_text']}")
    print("Task created successfully")

    if not args.no_speak:
        speak("Task created successfully")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # pragma: no cover - CLI safety
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
