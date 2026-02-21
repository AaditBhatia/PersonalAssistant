"""
Intent parsing via Claude
Takes raw transcript → returns structured JSON action
"""

import os
import json
from datetime import datetime
import anthropic

client = anthropic.AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are an intent parser for a voice assistant.
Given a voice command transcript and the current datetime, extract the user's intent and return ONLY valid JSON.

Supported actions:
1. "whatsapp"  — sending a WhatsApp message to someone else
2. "note"      — creating a note
3. "reminder"  — scheduling a WhatsApp message to be sent to the user themselves at a future time
4. "unknown"   — anything else

For "whatsapp", return:
{"action": "whatsapp", "contact": "<person's name>", "message": "<the message to send>"}

For "note", return:
{"action": "note", "title": "<short title>", "content": "<full content>"}

For "reminder", return:
{"action": "reminder", "message": "<what to remind about>", "scheduled_at": "<ISO 8601 datetime>"}

For "reminder": parse the time expression relative to the provided current datetime.
- "in 2 hours" → current time + 2 hours
- "at 3pm" → today at 15:00 (or tomorrow if that time has passed)
- "tomorrow at 9am" → next day at 09:00
- "in 30 minutes" → current time + 30 minutes
scheduled_at must be a full ISO 8601 string like "2025-01-15T15:00:00".

For unknown commands:
{"action": "unknown"}

Examples:
- "Text Mom that I'll be home by 7" → {"action": "whatsapp", "contact": "Mom", "message": "I'll be home by 7"}
- "Create a note about my chess game" → {"action": "note", "title": "Chess Game", "content": "Chess game notes"}
- "Remind me to call the dentist at 3pm" → {"action": "reminder", "message": "Call the dentist", "scheduled_at": "2025-01-15T15:00:00"}
- "Set a reminder in 2 hours to drink water" → {"action": "reminder", "message": "Drink water", "scheduled_at": "2025-01-15T14:30:00"}
- "Remind me tomorrow morning at 9 to check emails" → {"action": "reminder", "message": "Check emails", "scheduled_at": "2025-01-16T09:00:00"}

Return ONLY the JSON object, no explanation, no markdown fences."""


async def parse_intent(transcript: str) -> dict:
    """
    Send transcript to Claude and get structured intent back.
    Falls back to unknown if parsing fails.
    """
    try:
        now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        response = await client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=256,
            system=SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": f"Current datetime: {now}\nTranscript: {transcript}"}
            ],
        )
        raw = response.content[0].text.strip()

        # Strip markdown fences if Claude adds them anyway
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        intent = json.loads(raw)
        return intent

    except (json.JSONDecodeError, Exception) as e:
        print(f"Intent parsing error: {e}")
        return {"action": "unknown"}
