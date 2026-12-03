"""Shows whether the two Hugging Face Spaces are reachable and what inputs they accept. Uses no GPU quota."""
from gradio_client import Client

from app import config

for label, key in (("Text to video", "HF_T2V_SPACE"), ("Image to video", "HF_I2V_SPACE")):
    print(f"\n=== {label}: {config.get(key)} ===")
    try:
        try:
            client = Client(config.get(key), token=config.get("HF_TOKEN") or None)
        except TypeError:
            client = Client(config.get(key), hf_token=config.get("HF_TOKEN") or None)
        client.view_api()
    except Exception as error:
        print("NOT AVAILABLE:", error)
