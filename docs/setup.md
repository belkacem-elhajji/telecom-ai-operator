# Installation profiles

Use the [quick start](../README.md#run-locally) for the simplest installation. The tested host used Windows x64, Python 3.12.16, Node 24.16 and npm 11.13. Use Python and Node from the same machine. The repository excludes virtual environments, compiled frontend assets and model weights.

| Profile | Files | Scope |
| --- | --- | --- |
| Offline chat | `chat-win-py312.lock` | 31 Python packages including transitive dependencies. No microphone, models or credentials required. |
| Local voice and tests | `requirements-win-py312.lock` | 56 packages including the chat dependencies, decoder, speech engines and pytest. Supply weights separately. |
| Direct dependencies | `requirements.txt`, `voice.txt`, `dev.txt` | Inputs for maintainers. The Groq client is imported at startup but disabled in the demo. |
| Optional integrations | `connected.txt`, `mcp.txt` | MySQL, Edge TTS and the standalone FastMCP server. The built-in tool registry runs in process without FastMCP. |

## Speech models

Install the full Python lock first. Download the [converted Whisper small model](https://huggingface.co/Systran/faster-whisper-small) once while online. The following command downloads model files only. No caller data is needed.

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small', local_dir='models/whisper-small')"
$env:WHISPER_MODEL = (Resolve-Path models/whisper-small).Path
```

For spoken replies, download the ONNX file and matching JSON configuration from the [French SIWIS directory](https://huggingface.co/rhasspy/piper-voices/tree/main/fr/fr_FR/siwis/medium) and, optionally, the [Arabic Kareem directory](https://huggingface.co/rhasspy/piper-voices/tree/main/ar/ar_JO/kareem/medium). Review each model card. Keep these files outside version control.

```text
models/
  whisper-small/
  piper/
    fr_FR-siwis-medium.onnx
    fr_FR-siwis-medium.onnx.json
    ar_JO-kareem-medium.onnx
    ar_JO-kareem-medium.onnx.json
```

Start `demo.py` from the same shell. The first audio request loads Whisper on the CPU. If the machine has no speech weights, stay in **Messagerie**. Allow microphone access only for a voice test. The bundled audio example uses a synthetic voice and needs no microphone.

## Development

For hot reload, run the API and frontend in separate terminals at the repository root. Leave offline mode enabled.

```powershell
$env:OFFLINE_DEMO = 'true'
.\.venv\Scripts\python.exe run_api.py
```

```powershell
npm.cmd --prefix frontend run dev
```

Use [the development UI](http://127.0.0.1:5173/chat). The Vite proxy forwards API and WebSocket traffic to port 8010. Stop the combined demo before starting the development backend.

## Connected implementation

The separate development backend reads configuration through [Settings](../config/settings.py). The connected path can send transcripts to Groq and browser audio to OpenAI Realtime. Edge TTS can send reply text to Microsoft. These services may incur charges. The demo launcher forces offline mode, clears provider keys in its process and uses SQLite.

Use a separate test environment with fictional data, local environment variables and a least-privilege database account for integration work. The release does not include credentials, an externally accessible service, a provider quota guarantee or a complete production migration. The connected dependencies were excluded from release acceptance testing.

## Troubleshooting

- If port 8010 is occupied, stop the previous demo or development server.
- If the UI is missing after extraction, run both npm commands from the quick start.
- Start a fresh dataset without deleting existing records by setting `$env:ARTIFACTS_DIR` to an empty private folder before launch.
- A healthy database does not guarantee that Whisper is cached. Verify the model directory and restart the API after changing weights.

