"""Voice for Eevee on Windows, with no extra packages.

speak(text)         -> Eevee talks (Windows built-in voice)
start_recording()   -> starts recording from the default microphone
stop_recording()    -> stops and returns the recording as WAV bytes
(Eevee sends the WAV to Gemini to be transcribed, which is much more accurate than Windows dictation.)
"""
import base64
import ctypes
import os
import re
import subprocess
import sys
import tempfile

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
UTF8 = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
ALIAS = "eeveemic"


def available() -> bool:
    return sys.platform == "win32"


# ---------- speaking ----------
def _ps(script: str, env: dict | None = None, timeout: int = 60) -> subprocess.CompletedProcess:
    enc = base64.b64encode((UTF8 + script).encode("utf-16-le")).decode()
    return subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env={**os.environ, **(env or {})}, timeout=timeout, creationflags=NO_WINDOW,
    )


def _clean(text: str, limit: int = 500) -> str:
    text = re.sub(r"```.*?```", " (code omitted). ", text, flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*#>~|]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        cut = text[:limit]
        end = cut.rfind(". ")
        text = cut[: end + 1] if end > 100 else cut
    return text


SPEAK_PS = (
    "Add-Type -AssemblyName System.Speech; "
    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "if ($env:EEVEE_VOICE_NAME) { try { $s.SelectVoice($env:EEVEE_VOICE_NAME) } catch {} }; "
    "$s.Speak($env:EEVEE_SAY)"
)


def speak(text: str) -> None:
    text = _clean(text)
    if not text or not available():
        return
    try:
        _ps(SPEAK_PS, {"EEVEE_SAY": text}, timeout=120)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        pass


# ---------- recording (Windows MCI via ctypes) ----------
def _mci(command: str) -> str:
    winmm = ctypes.windll.winmm
    buf = ctypes.create_unicode_buffer(255)
    err = winmm.mciSendStringW(command, buf, 254, 0)
    if err:
        msg = ctypes.create_unicode_buffer(255)
        winmm.mciGetErrorStringW(err, msg, 254)
        raise RuntimeError(msg.value or f"Microphone error {err}")
    return buf.value


def start_recording() -> None:
    try:
        _mci(f"close {ALIAS}")  # clean up any earlier session
    except Exception:
        pass
    _mci(f"open new type waveaudio alias {ALIAS}")
    try:  # 16 kHz mono 16-bit is ideal for speech; fall back to the default if refused
        _mci(f"set {ALIAS} time format ms bitspersample 16 channels 1 samplespersec 16000 alignment 2 bytespersec 32000")
    except Exception:
        pass
    _mci(f"record {ALIAS}")


def stop_recording() -> bytes:
    path = os.path.join(tempfile.gettempdir(), "eevee_recording.wav")
    try:
        _mci(f"stop {ALIAS}")
        _mci(f'save {ALIAS} "{path}"')
    finally:
        try:
            _mci(f"close {ALIAS}")
        except Exception:
            pass
    try:
        with open(path, "rb") as f:
            return f.read()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass