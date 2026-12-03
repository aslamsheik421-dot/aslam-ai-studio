"""Provider adapters. To add a model service, subclass VideoProvider and register it in PROVIDERS."""
import re
import shutil
import time
from pathlib import Path

import httpx

from . import config

SEGMENT_SECONDS = 5
NEGATIVE = "blurry, low quality, distorted, deformed, watermark, text, static frame"
# Native render size requested from the model for each aspect ratio
NATIVE = {"16:9": (832, 448), "9:16": (448, 832), "1:1": (640, 640)}


class ProviderError(Exception):
    """An error message that is safe and useful to show to the user."""


class VideoProvider:
    name = "base"

    def status(self):
        raise NotImplementedError

    def text_to_video(self, prompt, aspect, out: Path):
        raise NotImplementedError

    def image_to_video(self, image: Path, prompt, aspect, out: Path):
        raise NotImplementedError


def explain(error):
    text = str(error)
    for secret in (config.get("HF_TOKEN"), config.get("SELFHOST_URL")):
        if secret:
            text = text.replace(secret, "[hidden]")
    text = re.sub(r"hf_[A-Za-z0-9]{8,}", "[hidden]", text)
    low = text.lower()
    if "quota" in low or "runs limit" in low:
        return ("The free GPU quota is used up. It resets about 24 hours after your first use. "
                f"Nothing was charged. Provider said: {text[:200]}")
    if "401" in low or "unauthorized" in low or "invalid user token" in low:
        return "Hugging Face rejected the token. Create a new Read token and save it in Settings."
    if any(w in low for w in ("connect", "timed out", "timeout", "getaddrinfo", "network")):
        return f"Could not reach the video service. Check your internet and try again. ({text[:160]})"
    return ("The free video service failed or is unavailable right now. Try again later, or choose "
            f"another Space in backend/.env. Details: {text[:240] or type(error).__name__}")


def _video_path(result):
    """Gradio returns a path, a dict, or a tuple that contains one of these."""
    if isinstance(result, (list, tuple)):
        result = result[0]
    if isinstance(result, dict):
        result = result.get("video") or result.get("path")
        if isinstance(result, dict):
            result = result.get("path")
    if not result or not Path(result).is_file():
        raise ProviderError("The video service replied without a video file.")
    return result


class HuggingFaceSpaces(VideoProvider):
    name = "huggingface"

    def status(self):
        token = bool(config.get("HF_TOKEN"))
        return {
            "name": "Hugging Face ZeroGPU Spaces",
            "ready": True,
            "message": (("Token set. Free accounts get about 5 GPU minutes a day, shared by everyone here."
                         if token else "No token set. Anonymous use gets very little GPU time and often fails.")
                        + " Use 'Check connection' in Settings to test the models."),
            "text_model": config.get("HF_T2V_SPACE"),
            "image_model": config.get("HF_I2V_SPACE"),
        }

    def _client(self, space, **extra):
        from gradio_client import Client
        token = config.get("HF_TOKEN") or None
        try:
            return Client(space, token=token, verbose=False, **extra)
        except TypeError:  # older gradio_client versions
            return Client(space, hf_token=token, verbose=False, **extra)

    def check(self):
        """Really contacts both Spaces. Uses no GPU quota and does not prove that generation succeeds."""
        results = []
        for label, kind in (("Text to video", "T2V"), ("Image to video", "I2V")):
            space, api_name = config.get(f"HF_{kind}_SPACE"), config.get(f"HF_{kind}_API")
            try:
                info = self._client(space).view_api(return_format="dict", print_info=False)
                ok = api_name in info.get("named_endpoints", {})
                message = "Reachable." if ok else f"Reachable, but it has no {api_name} endpoint."
            except Exception as error:
                ok, message = False, explain(error)
            results.append({"label": label, "ok": ok, "message": message})
        return results

    def _run(self, space, api_name, out, **kwargs):
        try:
            # Downloads go inside the job's temporary folder, which is deleted afterwards
            client = self._client(space, download_files=str(out.parent / "downloads"))
            job = client.submit(api_name=api_name, **kwargs)
            try:
                result = job.result(timeout=900)
            except TimeoutError:
                job.cancel()
                raise ProviderError("The video service did not answer within 15 minutes. Try again later.")
            video = Path(_video_path(result))
            if video.stat().st_size > config.MAX_PROVIDER_BYTES:
                raise ProviderError("The video service returned a file that is too large.")
            shutil.move(video, out)
        except ProviderError:
            raise
        except Exception as error:
            raise ProviderError(explain(error)) from error

    def text_to_video(self, prompt, aspect, out):
        width, height = NATIVE[aspect]
        self._run(config.get("HF_T2V_SPACE"), config.get("HF_T2V_API"), out,
                  prompt=prompt, negative_prompt=NEGATIVE, height=height, width=width,
                  num_frames=81, guidance_scale=1.0, steps=4, fps=16)

    def image_to_video(self, image, prompt, aspect, out):
        from gradio_client import handle_file
        self._run(config.get("HF_I2V_SPACE"), config.get("HF_I2V_API"), out,
                  input_image=handle_file(str(image)), prompt=prompt, steps=4,
                  negative_prompt=NEGATIVE, duration_seconds=SEGMENT_SECONDS,
                  guidance_scale=1, guidance_scale_2=1, seed=42, randomize_seed=True)


class SelfHosted(VideoProvider):
    """Your own GPU server. Contract: POST {SELFHOST_URL}/generate (multipart form:
    prompt, aspect, seconds, optional file 'image') and reply with the MP4 bytes."""
    name = "selfhost"

    def status(self):
        url = config.get("SELFHOST_URL")
        return {"name": "Self-hosted GPU server", "ready": bool(url),
                "message": "Server address set." if url else "Set SELFHOST_URL in backend/.env.",
                "text_model": url or "-", "image_model": url or "-"}

    def _post(self, prompt, aspect, out, image=None):
        url = config.get("SELFHOST_URL").rstrip("/")
        if not url:
            raise ProviderError("SELFHOST_URL is not set in backend/.env.")
        files = {"image": ("image.png", image.read_bytes(), "image/png")} if image else None
        data = {"prompt": prompt, "aspect": aspect, "seconds": SEGMENT_SECONDS}
        try:
            with httpx.stream("POST", f"{url}/generate", files=files, data=data, timeout=900) as reply:
                reply.raise_for_status()
                size, started = 0, time.monotonic()
                with out.open("wb") as target:
                    for chunk in reply.iter_bytes():
                        size += len(chunk)
                        if size > config.MAX_PROVIDER_BYTES or time.monotonic() - started > 900:
                            raise ProviderError("The server's reply was too large or too slow.")
                        target.write(chunk)
        except httpx.HTTPError as error:
            raise ProviderError(explain(error)) from error

    def text_to_video(self, prompt, aspect, out):
        self._post(prompt, aspect, out)

    def image_to_video(self, image, prompt, aspect, out):
        self._post(prompt, aspect, out, image)


PROVIDERS = {p.name: p for p in (HuggingFaceSpaces, SelfHosted)}


def get_provider():
    name = config.get("VIDEO_PROVIDER")
    if name not in PROVIDERS:
        raise ProviderError(f"Unknown VIDEO_PROVIDER '{name}'. Use: {', '.join(PROVIDERS)}")
    return PROVIDERS[name]()
