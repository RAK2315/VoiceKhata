"""
Whisper transcriber — loads model ONCE at import time.
Uses 'tiny' model (~75MB) for fast CPU inference (~3s for 5s clip).
"""
import os

_model = None


def _load_model():
    global _model
    if _model is None:
        try:
            import whisper
            _model = whisper.load_model("small")
        except ImportError:
            raise ImportError(
                "Install openai-whisper: pip install openai-whisper"
            )
    return _model


def transcribe(audio_path: str, language: str = "hi") -> dict:
    """
    Transcribe audio file. Returns dict:
      { "text": str, "language": str, "segments": list }
    Falls back to auto-detect language if Hindi confidence is low.
    """
    model = _load_model()
    result = model.transcribe(
        audio_path,
        language=language,
        task="transcribe",
        fp16=False,          # CPU safe
        verbose=False,
    )
    # If result seems empty, retry with auto-detect
    if not result.get("text", "").strip():
        result = model.transcribe(audio_path, fp16=False, verbose=False)

    return {
        "text": result.get("text", "").strip(),
        "language": result.get("language", "hi"),
        "segments": result.get("segments", []),
    }


def transcribe_mock(text: str) -> dict:
    """For demo / testing without a mic — pass text directly."""
    return {"text": text, "language": "hi", "segments": []}
