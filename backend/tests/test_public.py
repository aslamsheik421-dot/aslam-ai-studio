"""Tests public (Render) mode with the test-only stand-in. Run: python -m tests.test_public"""
import io
import os
import tempfile
import time

os.environ.update(STUDIO_DATA=tempfile.mkdtemp(), RENDER="true", APP_PASSWORD="correct-horse-battery",
                  SECRET_KEY="test-secret", RENDER_EXTERNAL_HOSTNAME="studio.onrender.com",
                  HF_TOKEN="hf_SECRETSECRETSECRET", DAILY_PER_USER_LIMIT="3")

from fastapi.testclient import TestClient
from PIL import Image

from tests import test_workflow as t
from app import cleanup, config, security, store
from app.providers import explain

URL = "https://studio.onrender.com"
FORM = dict(mode="text", prompt="a test scene")


def signed_in():
    client = TestClient(t.app, base_url=URL)
    reply = client.post("/api/login", json={"password": "correct-horse-battery"})
    assert reply.status_code == 200, reply.text
    cookie = reply.headers["set-cookie"].lower()
    assert all(x in cookie for x in ("httponly", "secure", "samesite=strict"))
    return client


def main():
    with TestClient(t.app, base_url=URL) as anon:
        assert anon.get("/healthz", headers={"host": "internal"}).status_code == 200
        assert anon.get("/", headers={"host": "evil.example"}).status_code == 400
        assert anon.get("/", headers={"host": "localhost"}).status_code == 400
        page = anon.get("/")
        assert page.status_code == 200 and "content-security-policy" in page.headers
        for path in ("/api/jobs", "/api/options"):
            assert anon.get(path).status_code == 401
        assert anon.post("/api/jobs", data=FORM).status_code == 401
        assert anon.get("/docs").status_code == 404
        anon.cookies.set(security.COOKIE, "a.9999999999.forged")
        assert anon.get("/api/jobs").status_code == 401
        print("PASS hosts, sign-in required, forged cookie refused")

        one, two = signed_in(), signed_in()
        assert one.post("/api/token", json={"token": ""}).status_code == 403
        text = one.get("/api/options").text
        assert "hf_SECRET" not in text and "correct-horse" not in text
        assert "hf_" not in explain(Exception("bad token hf_SECRETSECRETSECRET"))
        assert one.post("/api/jobs", data=FORM, headers={"origin": "https://evil.example"}).status_code == 403
        preflight = one.options("/api/jobs", headers={"origin": "https://evil.example"})
        assert "access-control-allow-origin" not in preflight.headers
        assert one.post("/api/jobs", content=b"x" * 11_000_000).status_code == 413
        assert one.post("/api/jobs", content=iter([b"x" * 1_000_000] * 11)).status_code == 413
        print("PASS secrets hidden, token locked, origin, CORS and upload limit")

        picture = io.BytesIO()
        Image.new("RGB", (300, 200), "red").save(picture, "JPEG")
        job = one.post("/api/jobs", data={**FORM, "mode": "image"},
                       files={"image": ("../../x.jpg", picture.getvalue(), "image/jpeg")},
                       headers={"origin": URL}).json()
        assert not {"owner", "upload", "speech"} & set(job), job
        done = t.wait(one, job["id"])
        assert done["status"] == "done", done
        time.sleep(0.5)
        assert not list(config.UPLOADS.iterdir()) and not list(config.WORK.iterdir())
        for path in (f"/api/jobs/{job['id']}", f"/api/jobs/{job['id']}/video"):
            assert two.get(path).status_code == 404
        assert two.delete(f"/api/jobs/{job['id']}").status_code == 404
        assert two.get("/api/jobs").json() == [] and len(one.get("/api/jobs").json()) == 1
        part = one.get(f"/api/jobs/{job['id']}/video", headers={"range": "bytes=0-99"})
        assert part.status_code == 206 and len(part.content) == 100
        print("PASS private history, temporary files removed, video streaming")

        for _ in range(2):
            t.wait(one, one.post("/api/jobs", data=FORM).json()["id"])
        one.delete(f"/api/jobs/{job['id']}")
        assert one.post("/api/jobs", data=FORM).status_code == 429
        assert two.post("/api/jobs", data=FORM).status_code == 429  # same address
        print("PASS daily limit")

        kept = store.all_jobs()[0]
        store.update(kept["id"], finished=time.time() - 25 * 3600)
        cleanup.purge()
        assert not store.get(kept["id"]) and not (config.VIDEOS / f"{kept['id']}.mp4").exists()
        print("PASS old videos expire")

        codes = [anon.post("/api/login", json={"password": "wrong"}).status_code for _ in range(8)]
        assert 401 in codes and codes[-1] == 429, codes
        os.environ["APP_PASSWORD"] = "short"
        assert one.get("/api/jobs").status_code == 401
        assert anon.get("/api/session").json()["setup_needed"]
        assert anon.post("/api/login", json={"password": "short"}).status_code == 503
        print("PASS login rate limit, weak or missing access code keeps the site closed")


if __name__ == "__main__":
    main()
