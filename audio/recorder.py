import os
import tempfile
import numpy as np

SAMPLE_RATE = 16000  # Whisper expects 16kHz


def record_audio(duration: int = 7) -> str:
    """
    Record audio from the default microphone.
    Returns path to a temporary WAV file.
    Requires: sounddevice, scipy
    """
    try:
        import sounddevice as sd
        from scipy.io.wavfile import write as wav_write
    except ImportError:
        raise ImportError("Install sounddevice and scipy: pip install sounddevice scipy")

    audio = sd.rec(
        int(duration * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="int16"
    )
    sd.wait()

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    wav_write(tmp.name, SAMPLE_RATE, audio)
    return tmp.name


def save_uploaded_audio(uploaded_file) -> str:
    """Save a Streamlit UploadedFile to a temp WAV and return path."""
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.write(uploaded_file.read())
    tmp.flush()
    return tmp.name
