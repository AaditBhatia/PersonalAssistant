"""
Transcription via OpenAI Whisper API
"""

import os
from openai import AsyncOpenAI

client = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY"))


async def transcribe_audio(audio_path: str) -> str:
    """
    Send audio file to Whisper API and return transcript text.
    Supports: webm, mp4, mp3, wav, m4a
    """
    with open(audio_path, "rb") as audio_file:
        response = await client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            language="en",
            response_format="text",
        )
    return response.strip() if response else ""
