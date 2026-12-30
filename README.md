# Telecom AI Operator

A customer can report a connection failure in chat, book a visit by voice, then return to chat to check the appointment. The same session carries the customer record and open request across all three turns. The operator panel shows which tools ran and what they returned.

[Watch the 54-second walkthrough](docs/walkthrough.mp4) · [Run locally](#run-locally) · [Architecture](#architecture) · [Security and data handling](SECURITY.md)

[![Telecom Operator · chat, voice messages and calls](docs/home.png)](docs/walkthrough.mp4)

The **offline demo** runs on fictional data with no API keys. It uses rules for intent recognition and SQLite for account operations. The **connected implementation** includes Groq for language processing, OpenAI Realtime for browser calls and a MySQL adapter. Those services stay disabled in the demo.

## Run locally

Tested with Windows x64, Python 3.12 and Node.js 24. From the repository root in PowerShell, install the chat demo and build the web interface once.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r chat-win-py312.lock
npm.cmd --prefix frontend ci --ignore-scripts
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe demo.py
```

Open [the conversation](http://127.0.0.1:8010/chat). Look for **Démo hors ligne**. The first launch creates a local SQLite database. Stop the server with Ctrl+C. Subsequent launches only need the last command.

### Try the same case

| In the interface | What to check |
| --- | --- |
| Select **Identifier le 06 00 00 00 00** and **Abonnement** | The fictional account has an active Fibre Démo plan at 200 MAD per month. |
| Select **Signaler une panne** | The ticket number in the reply matches the entry under **Opérations**. |
| Select **Prendre rendez-vous** or send the [optional audio sample](#local-speech) | The demo books the next Friday at 09:00 using a fixed rule. It has no technician calendar. |
| Select **Vérifier le rendez-vous** | The app reads back the stored appointment. |
| Select **Demander un conseiller** | The session enters the local queue and stops taking automated actions. No real adviser is contacted. |

Try asking **« Quel est mon abonnement ? »** before identification. Reply **« Comment ? »** and then **0600000000**. The app should repeat the question and resume the original request once it identifies the account.

![French conversation showing the active Fibre Démo subscription, a confirmed outage ticket and the corresponding tool history](docs/ticket.png)

## Architecture

```mermaid
flowchart LR
    UI["React + TypeScript"] -->|Chat or audio| API["FastAPI"]
    UI <-->|Call events| API
    API --> S["Session and pending request"]
    S --> O["Turn orchestrator"]
    O --> I["Intent and escalation"]
    I --> R["Tool registry and role checks"]
    R --> D[("SQLite demo")]
    R --> Q["Local adviser queue"]
    R --> F["Call report"]
    R --> V["Reply from tool results"]
    V -->|Text and optional audio| UI
```

The [orchestrator](src/agents/orchestrator.py) handles one turn at a time. The [registry](src/mcp_server/registry.py) validates arguments and checks which agent may execute each tool. The action agent can create tickets and appointments. Escalation owns handoff, and reporting owns call artifacts. These role checks operate inside the application.

### Why state matters

```mermaid
sequenceDiagram
    participant U as Customer
    participant S as Session
    participant A as Action agent
    participant D as SQLite
    U->>S: Report an outage
    S->>S: Save the complaint while identity is missing
    S-->>U: Ask for the fictional number
    U->>S: Ask to repeat
    S-->>U: Repeat the question without opening a ticket
    U->>S: Supply the number
    S->>A: Identify customer
    A->>D: Look up account
    D-->>A: Customer ID
    A->>D: Create ticket for saved complaint
    D-->>A: Ticket ID
    A-->>U: Confirm the returned number
```

## Local speech

The chat-only installation needs no speech models. To reproduce the video, stop the server, install the voice and test environment, then supply the weights separately.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-win-py312.lock
```

- **Transcription** uses a locally cached Faster-Whisper `small` model. Alternatively set `$env:WHISPER_MODEL` to an absolute path containing the converted CTranslate2 model.
- **Speech output** uses Piper. Under `models/piper/`, place `fr_FR-siwis-medium.onnx` with its matching `.onnx.json`. Arabic output uses `ar_JO-kareem-medium.onnx` and its matching configuration. This voice has a Jordanian accent.
- The demo does not download weights. Check the model licenses before obtaining or redistributing them.

Restart `demo.py`, identify the customer, then select **Audio → Envoyer l’exemple**. The video combines a browser recording with the bundled synthetic caller and the actual local speech outputs. It contains no personal call recordings.

![Audio request and the stored appointment in the operations panel](docs/voice.png)

### Call controls

Open **Appel** to start a microphone session. The signal illustration changes with the channel. The active call meter follows microphone input. The interface respects the system setting for reduced motion. Manrope is served locally with the app.

![Local call controls](docs/call.png)

## Verification

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

The release passed **72 Python tests** using the full environment. The browser walkthrough exercised French speech, ticket creation, appointment retrieval and handoff with fictional records. The test suite also covers refused actions, provider failures and recovery after clarification.

In a small development exercise, the local voice pipeline completed 4 of 4 French requests, 4 of 4 Darija requests and 1 of 4 mixed requests. These synthetic examples were reused while tuning the system. They measure task completion on those clips only. French–Darija code-switching remains the main speech limitation.

![Local handoff queue with the automated conversation paused](docs/handoff.png)

[Setup details and optional integrations](docs/setup.md) · [Local health check](http://127.0.0.1:8010/api/health) · [API reference](http://127.0.0.1:8010/docs)

