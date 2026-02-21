"""
Notes action — creates local Markdown files
Notes are saved to ~/VoiceAssistantNotes/ by default
"""

import os
import re
from datetime import datetime
from pathlib import Path

NOTES_DIR = Path.home() / "VoiceAssistantNotes"


def _ensure_notes_dir():
    NOTES_DIR.mkdir(parents=True, exist_ok=True)


def _safe_filename(title: str) -> str:
    """Convert title to a safe filename."""
    safe = re.sub(r"[^\w\s-]", "", title.lower())
    safe = re.sub(r"[\s]+", "-", safe.strip())
    return safe[:60]  # Max 60 chars


def create_note(title: str, content: str) -> str:
    """
    Create a markdown note file.
    Returns a human-readable result message.
    """
    _ensure_notes_dir()

    timestamp = datetime.now()
    date_str = timestamp.strftime("%Y-%m-%d")
    time_str = timestamp.strftime("%H:%M")
    filename = f"{date_str}-{_safe_filename(title)}.md"
    filepath = NOTES_DIR / filename

    # Handle duplicate filenames
    counter = 1
    while filepath.exists():
        filename = f"{date_str}-{_safe_filename(title)}-{counter}.md"
        filepath = NOTES_DIR / filename
        counter += 1

    # Write markdown content
    markdown = f"""# {title}

*Created: {date_str} at {time_str}*

---

{content}
"""

    filepath.write_text(markdown, encoding="utf-8")
    return f"✅ Note saved: \"{title}\"\n📁 {filepath}"


def list_notes(limit: int = 50) -> list[dict]:
    """List recent notes with preview text."""
    _ensure_notes_dir()
    files = sorted(NOTES_DIR.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    result = []
    for f in files[:limit]:
        try:
            raw = f.read_text(encoding="utf-8")
            # Extract title from first # heading
            title = f.stem.replace("-", " ").title()
            for line in raw.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            # Build preview: strip markdown markers, take first ~120 chars of body
            body_lines = [
                l for l in raw.splitlines()
                if l and not l.startswith("#") and not l.startswith("*Created") and l != "---"
            ]
            preview = " ".join(body_lines)[:120].strip()
            if len(" ".join(body_lines)) > 120:
                preview += "…"
        except Exception:
            title = f.stem
            preview = ""

        result.append({
            "filename": f.name,
            "title": title,
            "preview": preview,
            "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
            "size": f.stat().st_size,
        })
    return result


def get_note(filename: str) -> dict | None:
    """Return full content of a single note by filename."""
    _ensure_notes_dir()
    # Sanitize: only allow plain filenames, no path traversal
    safe_name = Path(filename).name
    filepath = NOTES_DIR / safe_name
    if not filepath.exists() or filepath.suffix != ".md":
        return None
    content = filepath.read_text(encoding="utf-8")
    return {
        "filename": safe_name,
        "content": content,
        "modified": datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
    }
