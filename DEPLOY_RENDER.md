# Publish ASLAM AI STUDIO on Render (free plan)

## Before you start
You need free accounts on **GitHub**, **Render** and **Hugging Face**.

## 1. Get the Hugging Face token
huggingface.co → verify your email → Settings → Access Tokens → **Create new token** → type **Read** → copy it.

## 2. Put the code on GitHub
1. Extract this zip into a **new, empty folder**. Do not use a folder where you already ran `start.bat`:
   it contains `.env` (your token) and `.venv`, and browser upload does not skip them.
2. github.com → **New repository** → name `aslam-ai-studio` → **Private** → Create.
3. Click **uploading an existing file**. Open the extracted `aslam-ai-studio` folder, select everything
   inside it, drag it onto the page, and **Commit changes**.
4. Check that `render.yaml`, `backend` and `frontend/dist` appear at the top level of the repository.

## 3. Deploy
1. dashboard.render.com → sign in with GitHub.
2. **New → Blueprint** → choose the repository.
3. Render asks for two values:
   - `APP_PASSWORD`: an access code of at least 10 characters. Use a long, unusual one.
   - `HF_TOKEN`: the token from step 1.
4. **Apply** and wait for the status **Live**.
5. Open the `https://....onrender.com` address shown on the service page.

## 4. First check
1. Enter the access code.
2. **Settings → Check connection**. Both lines should show ✅. This proves the models are reachable, not that they will render.
3. **Text to Video**: 5 seconds, 720p, no voice. Play it and download it.
4. Then try voice-over in Tamil, then Image to Video, then 10 s and 1080p.

If something fails, copy the message on screen and the last lines of **Logs** in Render.

## Settings you can change (Render → Environment)
| Name | Default | Meaning |
|---|---|---|
| APP_PASSWORD | (yours) | Changing it signs everyone out |
| HF_TOKEN | (yours) | Video service key, stays on the server |
| DAILY_JOB_LIMIT | 20 | Videos per day for the whole site |
| DAILY_PER_USER_LIMIT | 5 | Videos per day per internet address |
| RETENTION_HOURS | 24 | Videos are deleted after this |
| MAX_STORED_MB | 300 | Oldest videos are deleted beyond this |
| ALLOWED_HOSTS | empty | Add your own domain, comma separated, if you use one |
| VIDEO_PROVIDER, HF_T2V_SPACE, HF_I2V_SPACE | see backend/.env.example | Change the model |

The `onrender.com` address is allowed automatically. No CORS headers are sent, so other websites cannot call your API.

## Storage: what is lost and what you would need
On the free plan files are erased on every restart, redeploy and sleep.

| Data | Now | To keep it |
|---|---|---|
| History, job status, daily counters | SQLite file | A persistent database (Postgres) |
| Finished MP4 files | Local disk | Object storage (S3-compatible) |
| Uploads and working files | Deleted after each job | Nothing needed |

A paid Render service with a persistent disk also works: point `STUDIO_DATA` at the disk.
Render's free Postgres expires after 30 days. Database and object storage support is **not built** in this project.
Because counters are erased too, daily limits reset after a restart.

## Free plan limits
- The site sleeps after 15 minutes without visits and takes about a minute to wake.
- Keep the tab open while a video is made. A restart or sleep cancels it.
- 512 MB memory and a very small CPU: one video at a time, and 1080p is slow.
- Monthly instance hours and bandwidth are limited.
- Hugging Face quota is shared by everyone who has your access code.

## Sharing
Anyone with the access code can use your quota, so share it only with people you trust.
There is one shared code, not separate user accounts. A person who signs out or whose sign-in expires
(7 days) no longer sees their earlier videos. Prompts and images are sent to Hugging Face, speech text to
Microsoft's speech service.
