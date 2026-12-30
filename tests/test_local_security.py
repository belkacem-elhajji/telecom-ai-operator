"""Checks for local access, limited audio processing and safe report names."""
import base64

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from api.main import app
from api.routers.call_ws import _save_audio_b64
from src.artifacts.store import call_dir


@pytest.mark.parametrize("name", ["..", "a/b", r"a\b", "a:b", ".env", " "])
def test_bad_report_name(name):
    with pytest.raises(ValueError):
        call_dir(name)


def test_local_access():
    with TestClient(app, base_url="http://127.0.0.1:8010") as client:
        origin = {"Origin": "https://example.invalid"}
        assert client.get("/api/health", headers=origin).status_code == 403
        assert client.get("/api/health", headers={"Host": "example.invalid"}).status_code == 403
        assert client.get("/api/health", headers={"Origin": "http://127.0.0.1:5173"}).is_success
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/ws/call/demo", headers=origin):
                pass


@pytest.mark.asyncio
async def test_bad_socket_extension():
    with pytest.raises(ValueError):
        await _save_audio_b64(base64.b64encode(b"fixture").decode(), ".txt")


def test_upload_limits_and_cleanup(monkeypatch):
    from api.routers import audio
    from pathlib import Path
    seen = []

    async def fail(session, audio_path, channel):
        seen.append(Path(audio_path))
        assert seen[0].is_file()
        raise RuntimeError("fixture")

    monkeypatch.setattr(audio, "run_turn_blocking", fail)
    with TestClient(app) as c:
        def upload(name, data):
            return c.post("/api/audio", files={"audio_file": (name, data)}).status_code
        assert upload("a.txt", b"fixture") == 415
        assert upload("a.wav", bytes(8 * 1024 * 1024 + 1)) == 413
        assert upload("a.wav", b"fixture") == 500
        assert len(seen) == 1 and not seen[0].exists()

