"""One job from start to finish. Progress is reported only when a real step finishes."""
import logging
import math
import shutil
import time

from . import cleanup, config, media, store, voice
from .providers import SEGMENT_SECONDS, ProviderError, get_provider

log = logging.getLogger("studio")


def run_job(job_id):
    job = store.get(job_id)
    if not job:
        return
    work = config.WORK / job_id
    try:
        cleanup.purge()
        work.mkdir(exist_ok=True)
        _make(job, work)
    except ProviderError as error:
        store.update(job_id, status="failed", stage="Failed", error=str(error))
    except Exception:
        log.exception("Job %s failed", job_id)
        store.update(job_id, status="failed", stage="Failed",
                     error="Video processing failed on the server. Try 720p and 5 seconds.")
    finally:
        shutil.rmtree(work, ignore_errors=True)
        if job.get("upload"):  # the uploaded picture is not needed after the job
            (config.UPLOADS / job["upload"]).unlink(missing_ok=True)
        if (store.get(job_id) or {}).get("status") != "done":
            (config.VIDEOS / f"{job_id}.mp4").unlink(missing_ok=True)
        store.update(job_id, finished=time.time())
        try:
            cleanup.purge()
        except Exception:
            log.exception("Cleanup failed")


def _make(job, work):
    job_id, aspect, wanted = job["id"], job["aspect"], job["duration"]
    size = media.SIZES[job["quality"]][aspect]
    expected = math.ceil(wanted / SEGMENT_SECONDS)
    steps = expected + 2  # clips, assembly, audio
    provider = get_provider()
    warnings, parts, total, native = [], [], 0.0, None

    start_image = None
    if job["mode"] == "image":
        start_image = work / "start.png"
        media.frame_image(config.UPLOADS / job["upload"], aspect, start_image)

    # Longer videos are chains of clips: each one continues from the previous last frame
    for number in range(expected + 1):
        if total >= wanted - 0.15:
            break
        store.update(job_id, status="running", step=min(number, expected), steps=steps,
                     stage=f"Generating clip {number + 1} of {max(expected, number + 1)} "
                           "(waiting in the free GPU queue can take several minutes)")
        raw, clean = work / f"raw{number}.mp4", work / f"part{number}.mp4"
        try:
            if start_image:
                provider.image_to_video(start_image, job["prompt"], aspect, raw)
            else:
                provider.text_to_video(job["prompt"], aspect, raw)
            info = media.probe(raw)
            native = native or (info["width"], info["height"])
            media.normalise(raw, clean, size, skip_first_frame=bool(parts))
            length = media.probe(clean)["duration"]
            parts.append(clean)
            total += length
            if total < wanted - 0.15:
                start_image = work / f"last{number}.png"
                media.last_frame(clean, start_image)
        except Exception as error:
            if not parts:
                raise
            log.warning("Extension stopped: %s", error)
            reason = str(error) if isinstance(error, ProviderError) else "A clip could not be processed."
            warnings.append(f"Extension stopped early: {reason}")
            break

    store.update(job_id, step=expected, stage="Joining clips and resizing with FFmpeg")
    silent = work / "silent.mp4"
    media.join(parts, silent, wanted)
    final = config.VIDEOS / f"{job_id}.mp4"

    store.update(job_id, step=expected + 1, stage="Adding sound")
    speech, speech_cut = None, False
    if job["voiceover"]:
        speech = work / "speech.mp3"
        try:
            voice.speak(job["speech"], job["language"], job["voice"], speech)
            speech_cut = media.audio_seconds(speech) > media.probe(silent)["duration"] + 0.2
        except Exception as error:
            log.warning("Voice failed: %s", error)
            speech = None
            warnings.append("Voice-over could not be created, so there is no speech. The speech service may be unavailable.")
    if speech or job["music"]:
        tracks = sorted(config.MUSIC_DIR.glob("*.mp3"))
        try:
            media.add_audio(silent, final, speech, tracks[0] if tracks else None, job["music"])
        except Exception as error:
            log.warning("Audio mix failed: %s", error)
            speech, speech_cut = None, False
            warnings.append("Sound could not be added, so this video is silent.")
            shutil.move(silent, final)
    else:
        shutil.move(silent, final)

    info = media.probe(final)
    if info["duration"] < wanted - 0.5:
        warnings.append(f"You asked for {wanted} s but only {info['duration']:.1f} s could be generated.")
    if wanted > SEGMENT_SECONDS and len(parts) > 1:
        warnings.append(f"Made by stitching {len(parts)} clips, so motion may change at the joins.")
    if native and (native[0] < size[0] or native[1] < size[1]):
        warnings.append(f"The model rendered {native[0]}×{native[1]}. FFmpeg upscaled it to "
                        f"{size[0]}×{size[1]}, which does not add real detail.")
    if speech_cut:
        warnings.append("The speech was longer than the video, so its end is cut off. Use shorter text.")
    store.update(job_id, status="done", stage="Finished", step=steps, steps=steps,
                 actual_duration=round(info["duration"], 1), width=info["width"],
                 height=info["height"], size=final.stat().st_size, warnings=warnings)
