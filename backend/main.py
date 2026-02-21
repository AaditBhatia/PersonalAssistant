"""
Voice Assistant Backend — FastAPI
Handles: audio upload → transcription → intent → action
"""

import asyncio
import os
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime

import httpx
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from transcribe import transcribe_audio
from intent import parse_intent
from actions.notes import create_note, list_notes, get_note
from actions.whatsapp import send_whatsapp
from actions.reminders import (
    add_reminder, get_reminders, update_reminder_time,
    delete_reminder, mark_sent, get_due_reminders,
)

WHATSAPP_SERVICE_URL = "http://localhost:3001"


# ── Background reminder scheduler ────────────────────────────────────────────

async def _get_my_phone() -> str | None:
    """Fetch the user's own WhatsApp phone number from the Node service."""
    try:
        async with httpx.AsyncClient(timeout=4.0) as http:
            r = await http.get(f"{WHATSAPP_SERVICE_URL}/me")
            data = r.json()
            return data.get("phone")
    except Exception:
        return None


async def _send_reminder(reminder: dict, phone: str):
    message = f"⏰ Reminder: {reminder['message']}"
    try:
        async with httpx.AsyncClient(timeout=20.0) as http:
            r = await http.post(
                f"{WHATSAPP_SERVICE_URL}/send-direct",
                json={"phone": phone, "message": message},
            )
            if r.status_code == 200 and r.json().get("success"):
                mark_sent(reminder["id"])
                print(f"✅ Reminder sent: {reminder['message']}")
            else:
                print(f"⚠️  Reminder send failed: {r.text}")
    except Exception as e:
        print(f"⚠️  Reminder send error: {e}")


async def reminder_scheduler():
    """Poll every 30 seconds for due reminders and fire them via WhatsApp."""
    while True:
        await asyncio.sleep(30)
        try:
            due = get_due_reminders()
            if not due:
                continue
            phone = await _get_my_phone()
            if not phone:
                print("⚠️  Scheduler: WhatsApp not ready, will retry.")
                continue
            for reminder in due:
                await _send_reminder(reminder, phone)
        except Exception as e:
            print(f"Scheduler error: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(reminder_scheduler())
    yield
    task.cancel()


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(title="Voice Assistant", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="../frontend"), name="static")


# ── Models ────────────────────────────────────────────────────────────────────

class ActionResult(BaseModel):
    success: bool
    transcript: str
    intent: dict
    message: str


class ReminderUpdate(BaseModel):
    scheduled_at: str


class ReminderCreate(BaseModel):
    message: str
    scheduled_at: str


# ── Frontend ──────────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return FileResponse("../frontend/index.html")


# ── Voice pipeline ────────────────────────────────────────────────────────────

@app.post("/process", response_model=ActionResult)
async def process_audio(audio: UploadFile = File(...)):
    suffix = ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await audio.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        transcript = await transcribe_audio(tmp_path)
        if not transcript:
            raise HTTPException(status_code=400, detail="Could not transcribe audio")

        intent = await parse_intent(transcript)
        action = intent.get("action")
        result_message = ""

        if action == "whatsapp":
            contact = intent.get("contact", "")
            message = intent.get("message", "")
            if not contact or not message:
                result_message = "Couldn't extract contact or message."
            else:
                _, result_message = await send_whatsapp(contact, message)

        elif action == "note":
            title = intent.get("title", "Untitled Note")
            content = intent.get("content", transcript)
            result_message = create_note(title, content)

        elif action == "reminder":
            message = intent.get("message", transcript)
            scheduled_at = intent.get("scheduled_at")
            if not scheduled_at:
                result_message = "Couldn't determine a time for the reminder."
            else:
                r = add_reminder(message, scheduled_at)
                # Format the time nicely for the user
                try:
                    dt = datetime.fromisoformat(scheduled_at)
                    time_str = dt.strftime("%b %d at %-I:%M %p")
                except Exception:
                    time_str = scheduled_at
                result_message = f"⏰ Reminder set: \"{message}\" — {time_str}"

        elif action == "unknown":
            result_message = (
                f"I heard: \"{transcript}\" — but didn't recognize an action. "
                "Try 'Text [name] [message]', 'Create a note about…', or 'Remind me to… at [time]'."
            )
        else:
            result_message = f"Unknown action: {action}"

        return ActionResult(success=True, transcript=transcript, intent=intent, message=result_message)

    finally:
        os.unlink(tmp_path)


# ── WhatsApp ──────────────────────────────────────────────────────────────────

@app.get("/wa-status")
async def wa_status():
    from actions.whatsapp import get_whatsapp_status
    return await get_whatsapp_status()


@app.get("/wa-qr")
async def wa_qr():
    try:
        async with httpx.AsyncClient(timeout=5.0) as http:
            r = await http.get(f"{WHATSAPP_SERVICE_URL}/qr")
            return r.json()
    except Exception:
        return {"ready": False, "qr": None, "status": "Service not running"}


# ── Notes ─────────────────────────────────────────────────────────────────────

@app.get("/notes")
async def get_notes_list():
    return list_notes()


@app.get("/notes/{filename}")
async def get_note_by_filename(filename: str):
    note = get_note(filename)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


# ── Reminders ─────────────────────────────────────────────────────────────────

@app.get("/reminders")
async def list_reminders():
    return get_reminders()


@app.post("/reminders", status_code=201)
async def create_reminder(body: ReminderCreate):
    r = add_reminder(body.message, body.scheduled_at)
    return r


@app.patch("/reminders/{reminder_id}")
async def reschedule_reminder(reminder_id: str, body: ReminderUpdate):
    r = update_reminder_time(reminder_id, body.scheduled_at)
    if r is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return r


@app.delete("/reminders/{reminder_id}", status_code=204)
async def remove_reminder(reminder_id: str):
    if not delete_reminder(reminder_id):
        raise HTTPException(status_code=404, detail="Reminder not found")


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}
