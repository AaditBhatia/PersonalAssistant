# 🎙 Voice Assistant

A macOS voice assistant that listens to your voice, understands your intent using Claude, and performs actions like sending WhatsApp messages or creating notes.

## Architecture

```
Voice → Whisper API → Claude (intent) → Action
                                    ├── WhatsApp (whatsapp-web.js)
                                    └── Markdown Notes (~/ VoiceAssistantNotes/)
```

## Setup

### 1. Prerequisites

```bash
# Check you have these installed
python3 --version   # 3.11+
node --version      # 18+
npm --version
```

### 2. Set API Keys

Add to your `~/.zshrc` (then `source ~/.zshrc`):

```bash
export OPENAI_API_KEY="sk-..."
export ANTHROPIC_API_KEY="sk-ant-..."
```

### 3. Launch

```bash
chmod +x start.sh
./start.sh
```

The script will:
- Install all Python + Node dependencies on first run
- Start the Python backend on port 8000
- Start the WhatsApp service on port 3001
- Open the app in your browser at http://localhost:8000

### 4. Connect WhatsApp (first run only)

On first run, the terminal running the WhatsApp service will show a QR code.

1. Open WhatsApp on your phone
2. Go to **Settings → Linked Devices → Link a Device**
3. Scan the QR code

After that, your session is saved — no QR needed again.

## Usage

Hold the **mic button** (or press **Space**) and speak:

| What to say | What happens |
|---|---|
| "Text Mom I'll be home by 7" | Sends WhatsApp to Mom |
| "Send Rahul a WhatsApp saying the meeting is at 3" | Sends WhatsApp to Rahul |
| "Create a note about my chess game today" | Creates `~/VoiceAssistantNotes/date-chess-game.md` |
| "Note: Study Ruy Lopez endgame this week" | Creates a titled note |

## File Structure

```
voice-assistant/
├── backend/
│   ├── main.py              # FastAPI server
│   ├── transcribe.py        # Whisper API
│   ├── intent.py            # Claude intent parsing
│   └── actions/
│       ├── notes.py         # Markdown note creation
│       └── whatsapp.py      # Calls Node microservice
├── whatsapp-service/
│   ├── index.js             # Express + whatsapp-web.js
│   └── package.json
├── frontend/
│   └── index.html           # Push-to-talk UI
├── requirements.txt
└── start.sh                 # Launch everything
```

## Adding New Actions

1. Add a new case to `backend/intent.py` system prompt with examples
2. Create `backend/actions/your_action.py`
3. Add the handler in `backend/main.py` `process_audio()` function

Ideas for next features:
- Calendar event creation (macOS Calendar API)
- Browser tab opening
- Reminder setting
- Email drafting
