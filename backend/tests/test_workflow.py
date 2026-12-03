"""Tests the whole pipeline with a TEST-ONLY stand-in provider (colour bars, not AI).
Run from the backend folder: python -m tests.test_workflow"""
import io
import os
import tempfile
import time

os.environ["STUDIO_DATA"] = tempfile.mkdtemp()

from fastapi.testclient import TestClient
from PIL import Image

from app import media, pipeline, voice
from app.main import app
from app.providers import ProviderError, VideoProvider


class Stub(VideoProvider):
    calls, fail_after = 0, 99

    def _clip(self, out):
        Stub.calls += 1
        if Stub.calls > Stub.fail_after:
            raise ProviderError("quota used up (test)")
        media.run("-f", "lavfi", "-i", "testsrc=size=832x448:rate=16", "-frames:v", "81",
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", out)

    def text_to_video(self, prompt, aspect, out):
        self._clip(out)

    def image_to_video(self, image, prompt, aspect, out):
        assert image.exists()
        self._clip(out)


def no_voice(text, language, gender, out):
    media.run("-f", "lavfi", "-i", "sine=frequency=440:duration=3", out)


pipeline.get_provider = lambda: Stub()
voice.speak = no_voice


def wait(client, job_id):
    for _ in range(600):
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("done", "failed"):
            return job
        time.sleep(0.5)
    raise AssertionError("timeout")


def main():
    picture = io.BytesIO()
    Image.new("RGB", (600, 900), "purple").save(picture, "WEBP")
    with TestClient(app) as client:
        for mode, duration, quality, aspect, size in (
                ("text", 5, "720p", "16:9", (1280, 720)),
                ("image", 10, "1080p", "9:16", (1080, 1920)),
                ("text", 15, "720p", "1:1", (720, 720))):
            Stub.calls = 0
            files = {"image": ("a.webp", picture.getvalue(), "image/webp")} if mode == "image" else None
            reply = client.post("/api/jobs", files=files, data=dict(
                mode=mode, prompt="a test scene", duration=duration, quality=quality, aspect=aspect,
                voiceover="true", speech="hello", music="true"))
            assert reply.status_code == 202, reply.text
            job = wait(client, reply.json()["id"])
            assert job["status"] == "done", job
            assert (job["width"], job["height"]) == size, job
            assert abs(job["actual_duration"] - duration) < 0.5, job
            data = client.get(f"/api/jobs/{job['id']}/video?download=1")
            assert data.status_code == 200 and len(data.content) == job["size"]
            print("PASS", mode, duration, quality, aspect, job["actual_duration"], "s")

        base = dict(mode="text", prompt="a test scene")
        for bad in ({"duration": 7}, {"quality": "4k"}, {"prompt": ""}, {"mode": "image"}):
            assert client.post("/api/jobs", data={**base, **bad}).status_code == 422, bad
        bad_file = client.post("/api/jobs", data={**base, "mode": "image"},
                               files={"image": ("a.png", b"not an image", "image/png")})
        assert bad_file.status_code == 422
        assert client.post("/api/jobs", data=base,
                           headers={"origin": "https://evil.example"}).status_code == 403
        print("PASS validation and origin check")

        for fail_after, status in ((0, "failed"), (1, "done")):
            Stub.calls, Stub.fail_after = 0, fail_after
            job = wait(client, client.post("/api/jobs", data={**base, "duration": 15}).json()["id"])
            assert job["status"] == status, job
            if status == "done":
                assert job["actual_duration"] < 6 and any("only" in w for w in job["warnings"]), job
            print("PASS provider failure after", fail_after, "clips ->", status)


if __name__ == "__main__":
    main()
