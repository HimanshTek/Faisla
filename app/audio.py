"""Everything that touches ffmpeg."""
import subprocess
from array import array
from pathlib import Path


# Recordings only: playlist formats could point ffmpeg at other files on the server.
FORMATS = "mov,mp3,wav,ogg,matroska,webm,aac,flac,amr,caf,aiff,asf"


class AudioError(Exception):
    pass


def _ff(*args: str, timeout: int = 180) -> bytes:
    try:
        p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args],
                           capture_output=True, timeout=timeout)
    except FileNotFoundError:
        raise AudioError("ffmpeg is not installed on the server.") from None
    except subprocess.TimeoutExpired:
        raise AudioError("The audio took too long to read. Try a shorter recording.") from None
    if p.returncode:
        raise AudioError("This file could not be read as audio. Try an MP3, M4A or WAV file.")
    return p.stdout


def normalise(src: Path, dst: Path, limit_seconds: int | None = None) -> float:
    """Convert any recording to mono 16 kHz MP3 and return its length in seconds."""
    cut = ["-t", str(limit_seconds)] if limit_seconds else []
    _ff("-protocol_whitelist", "file", "-format_whitelist", FORMATS, "-i", str(src), "-vn", *cut, "-ac", "1", "-ar", "16000", "-b:a", "64k", str(dst))
    return seconds(dst)


def seconds(path: Path) -> float:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, timeout=30)
    try:
        return float(p.stdout.strip())
    except ValueError:
        raise AudioError("This file has no audio in it.") from None


def shape(src: Path, most: int = 72) -> list[int]:
    """How loud a short answer is from moment to moment, 0 to 99, without the silence around it. This is what a voice signature is drawn from."""
    x = array("h", _ff("-i", str(src), "-ac", "1", "-ar", "8000", "-f", "s16le", "-", timeout=30)[:480_000])
    loud = [(sum(v * v for v in x[i:i + 320]) / 320) ** .5 for i in range(0, len(x) - 319, 320)]  # one value for every 40 milliseconds
    top = max(loud, default=0)
    if top < 40:
        return []
    heard = [i for i, v in enumerate(loud) if v > top * .06]
    loud = loud[heard[0]:heard[-1] + 1]
    n = -(-len(loud) // most)
    return [round(99 * max(loud[i:i + n]) / top) for i in range(0, len(loud), n)]


def silent(src: Path) -> bool:
    """Nothing in it at all: a muted or broken microphone. Asked before any speech model hears it, because a model given silence can still write "yes"."""
    x = array("h", _ff("-i", str(src), "-ac", "1", "-ar", "4000", "-f", "s16le", "-"))
    return max(x, default=0) < 100 and min(x, default=0) > -100


def clip(src: Path, start: float, end: float, dst: Path) -> Path:
    """Cut one short moment out of a recording."""
    start = max(0.0, start - 0.4)
    length = min(45.0, max(1.0, end + 0.5 - start))
    _ff("-ss", f"{start:.2f}", "-i", str(src), "-t", f"{length:.2f}", "-ac", "1", "-b:a", "64k", str(dst), timeout=30)
    return dst
