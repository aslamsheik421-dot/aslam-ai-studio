"""Removes temporary files and, on a public server, old videos."""
import shutil
import time

from . import config, store

ACTIVE = ("queued", "running")


def remove_job(job):
    (config.VIDEOS / f"{job['id']}.mp4").unlink(missing_ok=True)
    if job.get("upload"):
        (config.UPLOADS / job["upload"]).unlink(missing_ok=True)
    store.delete(job["id"])


def purge():
    """Public mode only: expire old jobs, then drop the oldest videos if the disk budget is passed."""
    if not config.PUBLIC:
        return
    oldest_allowed = time.time() - config.number("RETENTION_HOURS", 24) * 3600
    budget = config.number("MAX_STORED_MB", 300) * 1024 * 1024
    used = 0
    for number, job in enumerate(store.all_jobs()):  # newest first
        if job["status"] in ACTIVE:
            continue
        used += job.get("size", 0)
        finished = job.get("finished", job["created"])
        if finished < oldest_allowed or (used > budget and number > 0) or number >= 200:
            remove_job(job)


def startup():
    """Nothing is running yet, so everything not belonging to a finished job is leftover."""
    shutil.rmtree(config.WORK, ignore_errors=True)
    config.WORK.mkdir(parents=True, exist_ok=True)
    for path in config.UPLOADS.iterdir():
        path.unlink(missing_ok=True)
    done = {job["id"] for job in store.all_jobs() if job["status"] == "done"}
    for path in config.VIDEOS.glob("*.mp4"):
        if path.stem not in done:
            path.unlink(missing_ok=True)
    purge()
