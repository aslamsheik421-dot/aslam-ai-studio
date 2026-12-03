"""Starts the server. On Render it listens on 0.0.0.0:$PORT; on your computer only on 127.0.0.1."""
import os

import uvicorn

from app import config

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0" if config.PUBLIC else "127.0.0.1",
        port=int(os.environ.get("PORT") or (10000 if config.PUBLIC else 8000)),
        workers=1,  # the job queue and rate limits live in this one process
        proxy_headers=config.PUBLIC,
        forwarded_allow_ips="*" if config.PUBLIC else "127.0.0.1",  # Render's proxy sits in front
        limit_concurrency=40,
        server_header=False,
    )
