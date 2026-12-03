"""Settings. Secrets live in backend/.env and are never sent to the browser."""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent
ENV_FILE = BASE / ".env"
DATA = Path(os.environ.get("STUDIO_DATA") or BASE / "data")
UPLOADS, VIDEOS, WORK = DATA / "uploads", DATA / "videos", DATA / "work"
MUSIC_DIR = BASE / "music"
for folder in (UPLOADS, VIDEOS, WORK):
    folder.mkdir(parents=True, exist_ok=True)

DEFAULTS = {
    "VIDEO_PROVIDER": "huggingface",
    "HF_TOKEN": "",
    "HF_T2V_SPACE": "Heartsync/WAN2-1-fast-T2V-FusioniX",
    "HF_T2V_API": "/generate_video",
    "HF_I2V_SPACE": "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "HF_I2V_API": "/generate_video",
    "SELFHOST_URL": "",
}
# Public mode switches on automatically on Render (which sets RENDER=true)
PUBLIC = bool(os.environ.get("RENDER") or os.environ.get("PUBLIC_MODE"))
MIN_PASSWORD = 10
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_000_000
MAX_PROVIDER_BYTES = 200 * 1024 * 1024
MAX_PROMPT = 800
MAX_SPEECH = 600


def _file_values():
    values = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def get(key):
    return os.environ.get(key) or _file_values().get(key) or DEFAULTS.get(key, "")


def number(key, default):
    try:
        return max(int(get(key) or default), 0)
    except ValueError:
        return default


def allowed_hosts():
    names = [os.environ.get("RENDER_EXTERNAL_HOSTNAME", ""), *get("ALLOWED_HOSTS").split(",")]
    hosts = {n.strip().lower() for n in names if n.strip() and "*" not in n}
    if not PUBLIC:
        hosts |= {"localhost", "127.0.0.1", "testserver"}
    return hosts


def save(key, value):
    values = _file_values()
    values[key] = value
    ENV_FILE.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
