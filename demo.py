"""Serve the built React UI and FastAPI together with fictional local data."""
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "frontend" / "dist"


def create_demo():
    if not (DIST / "index.html").is_file():
        raise SystemExit("Build the UI first: npm --prefix frontend run build")
    os.chdir(ROOT)
    os.environ.update(OFFLINE_DEMO="true", LIVE_TRIAL="false", GROQ_API_KEY="",
                      OPENAI_API_KEY="", HF_HUB_OFFLINE="1", USE_LOCAL_WHISPER="true",
                      VOICE_PROVIDER="local_whisper", PATH=str(Path(sys.executable).parent)
                      + os.pathsep + os.environ["PATH"])
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
    from api.main import app
    from config import settings

    if not settings.offline_demo or not settings.sqlalchemy_url.startswith("sqlite:"):
        raise RuntimeError("Demo isolation check failed")
    app.mount("/assets", StaticFiles(directory=DIST / "assets"))

    @app.get("/chat", include_in_schema=False)
    @app.get("/audio", include_in_schema=False)
    @app.get("/call", include_in_schema=False)
    async def page():
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-store"})

    return app


if __name__ == "__main__":
    import uvicorn
    print("Open http://127.0.0.1:8010/chat    Ctrl+C to stop", flush=True)
    uvicorn.run(create_demo(), host="127.0.0.1", port=8010, access_log=False,
                ws_max_size=12 * 1024 * 1024, proxy_headers=False)

