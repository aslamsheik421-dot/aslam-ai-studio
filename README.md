# ASLAM AI STUDIO
Create. Imagine. Generate.

## Run on Windows 11
1. Install **Python 3.12** from https://www.python.org/downloads/ and tick **Add python.exe to PATH**.
2. Right-click the zip, choose **Extract All**.
3. Double-click **start.bat**. The first run installs the libraries (FFmpeg included).
4. The browser opens http://127.0.0.1:8000. Keep the black window open while you use it.
5. In **Settings**, paste a free Hugging Face token (steps are shown on that page).
6. Try Text to Video, 5 seconds, 720p first.

Node.js is not needed to run it. To change the design: install Node.js, then in `frontend` run `npm install` and `npm run build`.

## Not yet verified
The build environment could not reach Hugging Face or the speech service. The app was tested end to end
with a test-only stand-in that draws colour bars. **Real AI generation and real voice-over have not been run.**
The Space names and inputs were taken from their public pages. Double-click **check-provider.bat**
(after start.bat has installed once) to confirm both Spaces respond. It uses no GPU quota.
If a Space is gone or its inputs differ, change `backend/.env` and, if input names differ,
`HuggingFaceSpaces` in `backend/app/providers.py`.

## Limits
- **Not unlimited.** Hugging Face gives about 2 GPU minutes a day without an account and 5 with a free account.
  How many videos that makes depends on the model and queue. 10 s and 15 s use 2 and 3 clips.
  The app has no credits or payments of its own.
- Longer videos are stitched clips; motion can jump at the joins.
- 720p and 1080p are FFmpeg upscales of a smaller render.
- Voice uses edge-tts: free, but it depends on Microsoft's online service (not an open-source model).
- Background music is a simple generated chord, or your own mp3 in `backend/music`.
- On your computer the site opens only locally. To publish it, follow **DEPLOY_RENDER.md**.

## Unlimited generation
Only your own GPU removes the daily limit. A server must accept
`POST /generate` (form fields `prompt`, `aspect`, `seconds`, optional file `image`) and return MP4 bytes.
Set `VIDEO_PROVIDER=selfhost` and `SELFHOST_URL=` in `backend/.env`. The server itself is not included.

## Structure
    backend/app/   main.py (API), providers.py (models), pipeline.py, media.py (FFmpeg), voice.py, store.py (SQLite)
    backend/tests/ python -m tests.test_workflow  and  python -m tests.test_public
    frontend/      React + Tailwind source and the built site in dist/
