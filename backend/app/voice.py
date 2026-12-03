"""Voice-over, kept separate from video generation. Uses edge-tts (free, needs internet).
It relies on Microsoft Edge's online read-aloud service, which could change or stop."""
import asyncio
from pathlib import Path

# code: (name, male voice, female voice)
LANGUAGES = {
    "ta": ("Tamil", "ta-IN-ValluvarNeural", "ta-IN-PallaviNeural"),
    "en": ("English", "en-US-GuyNeural", "en-US-JennyNeural"),
    "hi": ("Hindi", "hi-IN-MadhurNeural", "hi-IN-SwaraNeural"),
    "te": ("Telugu", "te-IN-MohanNeural", "te-IN-ShrutiNeural"),
    "ml": ("Malayalam", "ml-IN-MidhunNeural", "ml-IN-SobhanaNeural"),
    "kn": ("Kannada", "kn-IN-GaganNeural", "kn-IN-SapnaNeural"),
    "es": ("Spanish", "es-ES-AlvaroNeural", "es-ES-ElviraNeural"),
    "fr": ("French", "fr-FR-HenriNeural", "fr-FR-DeniseNeural"),
    "ar": ("Arabic", "ar-SA-HamedNeural", "ar-SA-ZariyahNeural"),
    "de": ("German", "de-DE-ConradNeural", "de-DE-KatjaNeural"),
    "ja": ("Japanese", "ja-JP-KeitaNeural", "ja-JP-NanamiNeural"),
    "ko": ("Korean", "ko-KR-InJoonNeural", "ko-KR-SunHiNeural"),
    "zh": ("Chinese", "zh-CN-YunxiNeural", "zh-CN-XiaoxiaoNeural"),
}


def speak(text: str, language: str, gender: str, out: Path):
    import edge_tts
    _, male, female = LANGUAGES[language]
    voice = male if gender == "male" else female

    async def save():
        await asyncio.wait_for(edge_tts.Communicate(text, voice).save(str(out)), timeout=90)

    asyncio.run(save())
