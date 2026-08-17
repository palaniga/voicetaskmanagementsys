import importlib.util
import os
from pathlib import Path

module_path = Path(__file__).resolve().parents[1] / "voice_task.py"
spec = importlib.util.spec_from_file_location("voice_task", module_path)
voice_task = importlib.util.module_from_spec(spec)
spec.loader.exec_module(voice_task)


def test_build_task_payload_uses_title_and_description():
    payload = voice_task.build_task_payload("Write weekly report", "Created from voice")

    assert payload["title"] == "Write weekly report"
    assert payload["description"] == "Created from voice"


def test_extract_task_details_uses_title_and_description_from_voice_text():
    title, description = voice_task.extract_task_details("Review deployment\nMake sure staging is ready")

    assert title == "Review deployment"
    assert description == "Make sure staging is ready"


def test_create_task_falls_back_to_local_storage_when_remote_api_rejects_post(monkeypatch, tmp_path):
    class DummyResponse:
        status_code = 405

        def raise_for_status(self):
            raise RuntimeError("405")

    monkeypatch.setattr(voice_task.requests, "put", lambda *args, **kwargs: DummyResponse())
    monkeypatch.setattr(voice_task, "TASKS_FILE", tmp_path / "tasks.json")

    task = voice_task.create_task("Write weekly report", "Created from voice")

    assert task["title"] == "Write weekly report"
    assert task["source"] == "local-fallback"
    assert (tmp_path / "tasks.json").exists()


def test_load_environment_file_sets_values_from_dotenv(monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text("VIKUNJA_BASE_URL=http://127.0.0.1:3456\nVIKUNJA_API_TOKEN=abc123\n", encoding="utf-8")

    monkeypatch.delenv("VIKUNJA_BASE_URL", raising=False)
    monkeypatch.delenv("VIKUNJA_API_TOKEN", raising=False)

    voice_task.load_environment_file(env_path)

    assert os.environ["VIKUNJA_BASE_URL"] == "http://127.0.0.1:3456"
    assert os.environ["VIKUNJA_API_TOKEN"] == "abc123"
