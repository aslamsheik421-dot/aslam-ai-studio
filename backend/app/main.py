"""ASLAM AI STUDIO API. Runs on your own computer."""
import io
import logging
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from threading import Lock

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from . import cleanup, config, media, security, store, voice
from .pipeline import run_job
from .providers import ProviderError, get_provider

log = logging.getLogger("studio")
queue = ThreadPoolExecutor(max_workers=1)  # one job at a time suits a small server
image_lock = Lock()  # decode one upload at a time to limit memory
job_lock = Lock()


@asynccontextmanager
async def lifespan(_app):
    store.init()
    cleanup.startup()
    if config.PUBLIC:
        if not security.password_ready():
            log.error("APP_PASSWORD is missing or shorter than %s characters. Sign-in is disabled.",
                      config.MIN_PASSWORD)
        if not config.allowed_hosts():
            log.error("No allowed host. Set ALLOWED_HOSTS to your site's domain name.")
    yield


app = FastAPI(title="ASLAM AI STUDIO", lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(security.Guard)


@app.exception_handler(RequestValidationError)
async def invalid(_request, _error):
    return JSONResponse({"detail": "Some settings are missing or invalid."}, status_code=422)


@app.get("/healthz")
def health():
    return {"ok": True}


def user_of(request: Request):
    return security.session_user(request.headers.get("cookie", ""))


def ip_of(request: Request):
    return request.client.host if request.client else "unknown"


@app.get("/api/session")
def session(request: Request):
    return {"public": config.PUBLIC, "signed_in": bool(user_of(request)),
            "setup_needed": config.PUBLIC and not security.password_ready()}


class Login(BaseModel):
    password: str = Field(max_length=200)


@app.post("/api/login")
def login(body: Login, request: Request, response: Response):
    if not security.password_ready():
        raise HTTPException(503, "The site owner has not set an access code yet.")
    if not (security.allow(("login", ip_of(request)), 6, 300) and security.allow("login-all", 60, 600)):
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    if not security.password_matches(body.password):
        raise HTTPException(401, "That access code is not correct.")
    response.set_cookie(security.COOKIE, security.new_session(), max_age=security.SESSION_SECONDS,
                        httponly=True, samesite="strict", secure=config.PUBLIC)
    return {"signed_in": True}


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie(security.COOKIE)
    return {"signed_in": False}


@app.get("/api/options")
def options():
    try:
        provider = get_provider().status()
    except ProviderError as error:
        provider = {"name": "Not configured", "ready": False, "message": str(error),
                    "text_model": "-", "image_model": "-"}
    return {"public": config.PUBLIC, "retention_hours": config.number("RETENTION_HOURS", 24),
            "provider": provider, "has_token": bool(config.get("HF_TOKEN")),
            "languages": [{"code": c, "name": v[0]} for c, v in voice.LANGUAGES.items()]}


class Token(BaseModel):
    token: str


@app.post("/api/token")
def save_token(body: Token):
    if config.PUBLIC:
        raise HTTPException(403, "On a public site, set HF_TOKEN in the Render dashboard.")
    value = body.token.strip()
    if value and not re.fullmatch(r"hf_[A-Za-z0-9]{10,200}", value):
        raise HTTPException(422, "A Hugging Face token starts with hf_ and has only letters and numbers.")
    config.save("HF_TOKEN", value)
    return {"has_token": bool(value)}


@app.post("/api/provider-check")
def provider_check():
    if not security.allow("provider-check", 3, 300):
        raise HTTPException(429, "The connection was checked recently. Wait a few minutes.")
    try:
        provider = get_provider()
    except ProviderError as error:
        raise HTTPException(503, str(error))
    if not hasattr(provider, "check"):
        raise HTTPException(400, "This provider has no connection test. Try a 5 second video.")
    return provider.check()


def store_image(data: bytes):
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The image is larger than 10 MB.")
    try:
        with image_lock, Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
            w, h = image.size
            if w * h > config.MAX_IMAGE_PIXELS or min(w, h) < 64:
                raise ValueError
            exif = image.getexif().get(274, 1)
            image.thumbnail((2048, 2048))
            clean = image.convert("RGB")
            # keep only the camera rotation; drop location and other private metadata
            turn = {2: 0, 3: 3, 4: 1, 5: 5, 6: 4, 7: 6, 8: 2}.get(exif)
            if turn is not None:
                clean = clean.transpose(Image.Transpose(turn))
            clean.info.clear()
            name = f"{uuid.uuid4().hex}.png"
            clean.save(config.UPLOADS / name)
    except Exception:
        raise HTTPException(422, "Upload a valid JPG, PNG or WEBP image (64 px or more, up to 16 megapixels).")
    return name


def check_limits(user, ip):
    active = [j for j in store.all_jobs() if j["status"] in cleanup.ACTIVE]
    if len(active) >= 3:
        raise HTTPException(429, "Three videos are already waiting. Try again when one finishes.")
    if not config.PUBLIC:
        return
    if any(j.get("owner") == user for j in active):
        raise HTTPException(429, "Your last video is still being made. Wait for it to finish.")
    if store.uses_today() >= config.number("DAILY_JOB_LIMIT", 20):
        raise HTTPException(429, "This site has reached its daily video limit. Try again tomorrow.")
    if store.uses_today(ip) >= config.number("DAILY_PER_USER_LIMIT", 5):
        raise HTTPException(429, "You have reached your daily video limit. Try again tomorrow.")


@app.post("/api/jobs", status_code=202)
async def create_job(
    request: Request, mode: str = Form(...), prompt: str = Form(...), duration: int = Form(5),
    quality: str = Form("720p"), aspect: str = Form("16:9"), language: str = Form("en"),
    voice_type: str = Form("natural"), voiceover: bool = Form(False), speech: str = Form(""),
    music: bool = Form(False), image: UploadFile | None = File(None),
):
    prompt, speech = prompt.strip(), speech.strip()
    checks = [
        (mode in ("text", "image"), "Choose text-to-video or image-to-video."),
        (3 <= len(prompt) <= config.MAX_PROMPT, f"The prompt must be 3 to {config.MAX_PROMPT} characters."),
        (duration in (5, 10, 15), "Duration must be 5, 10 or 15 seconds."),
        (quality in media.SIZES, "Quality must be 720p or 1080p."),
        (aspect in media.SIZES["720p"], "Aspect ratio must be 16:9, 9:16 or 1:1."),
        (language in voice.LANGUAGES, "That language is not supported."),
        (voice_type in ("male", "female", "natural"), "Unknown voice."),
        (not voiceover or 0 < len(speech) <= config.MAX_SPEECH,
         f"Voice-over needs speech text of up to {config.MAX_SPEECH} characters."),
        (mode != "image" or image is not None, "Upload an image first."),
    ]
    for passed, message in checks:
        if not passed:
            raise HTTPException(422, message)
    user, ip = user_of(request), ip_of(request)
    check_limits(user, ip)  # refuse early, before processing any picture
    upload = None
    if mode == "image":
        data = await image.read(config.MAX_UPLOAD_BYTES + 1)
        upload = await run_in_threadpool(store_image, data)
    try:
        with job_lock:  # check again and create in one step
            check_limits(user, ip)
            job = store.create(uuid.uuid4().hex, owner=user, mode=mode, prompt=prompt, duration=duration,
                               quality=quality, aspect=aspect, language=language, voice=voice_type,
                               voiceover=voiceover, speech=speech if voiceover else "", music=music,
                               upload=upload, status="queued", stage="Waiting to start", step=0,
                               steps=1, warnings=[], error=None)
            store.record_use(ip)
    except HTTPException:
        if upload:
            (config.UPLOADS / upload).unlink(missing_ok=True)
        raise
    queue.submit(run_job, job["id"])
    return public_view(job)


def public_view(job):
    return {k: v for k, v in job.items() if k not in ("owner", "upload", "speech")}


@app.get("/api/jobs")
def list_jobs(request: Request):
    cleanup.purge()
    user = user_of(request)
    return [public_view(j) for j in store.all_jobs() if j.get("owner", "local") == user]


def find(job_id, request):
    job = store.get(job_id)
    if not job or job.get("owner", "local") != user_of(request):
        raise HTTPException(404, "That video was not found.")
    return job


@app.get("/api/jobs/{job_id}")
def one_job(job_id: str, request: Request):
    return public_view(find(job_id, request))


@app.get("/api/jobs/{job_id}/video")
def video(job_id: str, request: Request, download: bool = False):
    job = find(job_id, request)
    path = config.VIDEOS / f"{job['id']}.mp4"
    if job["status"] != "done" or not path.exists():
        raise HTTPException(404, "There is no video for this job.")
    name = f"aslam-ai-{job['id'][:8]}.mp4" if download else None
    return FileResponse(path, media_type="video/mp4", filename=name)


@app.delete("/api/jobs/{job_id}")
def remove(job_id: str, request: Request):
    job = find(job_id, request)
    if job["status"] in cleanup.ACTIVE:
        raise HTTPException(409, "Wait for this video to finish before deleting it.")
    cleanup.remove_job(job)
    return {"deleted": True}


DIST = config.ROOT / "frontend" / "dist"
if (DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="site")
elif config.PUBLIC:
    raise RuntimeError("frontend/dist is missing. Run 'npm run build' in frontend and commit the result.")
