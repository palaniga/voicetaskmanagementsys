import importlib.util
from pathlib import Path

import pytest

module_path = Path(__file__).resolve().parents[1] / "app.py"
spec = importlib.util.spec_from_file_location("app", module_path)
app_module = importlib.util.module_from_spec(spec)

try:
    spec.loader.exec_module(app_module)
except FileNotFoundError as exc:  # pragma: no cover - expected until app.py exists
    pytest.skip("app.py is not available yet", allow_module_level=True)


@pytest.fixture
def client():
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as client:
        yield client


def test_voice_task_endpoint_returns_created(monkeypatch, client):
    monkeypatch.setattr(
        app_module,
        "process_voice_text",
        lambda text, source_language: {"task": {"id": 123, "title": text}},
    )

    response = client.post(
        "/api/voice",
        json={"text": "Review deployment", "source_language": "en-US"},
    )

    assert response.status_code == 201
    assert response.get_json()["result"]["task"]["title"] == "Review deployment"


def test_transcribe_endpoint_uses_sarvam_service(monkeypatch, client):
    monkeypatch.setattr(
        app_module,
        "transcribe_audio",
        lambda audio, filename, content_type, language: {"text": "Review deployment", "language_code": language},
    )

    response = client.post(
        "/api/transcribe",
        data={"audio": (__import__("io").BytesIO(b"audio"), "recording.webm"), "source_language": "hi-IN"},
    )

    assert response.status_code == 200
    assert response.get_json()["text"] == "Review deployment"


def test_speak_endpoint_returns_sarvam_audio(monkeypatch, client):
    monkeypatch.setattr(app_module, "synthesize_speech", lambda text, language: "base64-audio")

    response = client.post("/api/speak", json={"text": "Task created"})

    assert response.status_code == 200
    assert response.get_json()["audio"] == "base64-audio"
