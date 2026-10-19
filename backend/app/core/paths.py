"""Shared filesystem locations for uploads and static file serving."""
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
STATIC_DIR = BACKEND_DIR / "static"
RECORDINGS_DIR = STATIC_DIR / "audio" / "recordings"
