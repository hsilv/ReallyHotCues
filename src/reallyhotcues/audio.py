"""Decoding (PyAV), PCM fingerprint and first-sound detection (research R4, R5).

One decoder gives one time base for analysis, playback and export.
"""

import hashlib
from dataclasses import dataclass
from itertools import pairwise

import av
import numpy as np

SUPPORTED_EXTENSIONS = frozenset({".mp3", ".m4a", ".aac", ".wav", ".aiff", ".aif", ".flac"})

SILENCE_DBFS = -50.0
FRAME_SECONDS = 0.010


@dataclass(frozen=True)
class Decoded:
    pcm: np.ndarray  # float32, shape (samples, channels)
    sample_rate: int

    @property
    def duration(self) -> float:
        return len(self.pcm) / self.sample_rate

    @property
    def mono(self) -> np.ndarray:
        return self.pcm.mean(axis=1)


def decode(path: str) -> Decoded:
    """Decode every audio frame to float32 PCM at the file's own rate and channel count."""
    with av.open(path) as container:
        stream = container.streams.audio[0]
        resampler = av.AudioResampler(format="flt", layout=stream.layout.name, rate=stream.rate)
        chunks = []
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().reshape(-1, len(stream.layout.channels)))
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1, len(stream.layout.channels)))
        if not chunks:
            raise ValueError("no audio frames could be decoded")
        return Decoded(np.concatenate(chunks).astype(np.float32, copy=False), stream.rate)


def fingerprint(decoded: Decoded) -> str:
    """SHA-256 of the decoded PCM: track identity and the 'audio unchanged' proof (FR-008a)."""
    h = hashlib.sha256()
    h.update(f"{decoded.sample_rate}:{decoded.pcm.shape[1]}:".encode())
    h.update(np.ascontiguousarray(decoded.pcm).tobytes())
    return h.hexdigest()


def frame_dbfs(decoded: Decoded) -> np.ndarray:
    """RMS level in dBFS of consecutive 10 ms frames of the mono mix."""
    size = max(1, round(decoded.sample_rate * FRAME_SECONDS))
    mono = decoded.mono
    usable = len(mono) - len(mono) % size
    if usable == 0:
        return np.array([-np.inf])
    rms = np.sqrt(np.mean(mono[:usable].reshape(-1, size) ** 2, axis=1))
    with np.errstate(divide="ignore"):
        return 20 * np.log10(rms)


def first_sound(decoded: Decoded) -> float | None:
    """Start of the first 10 ms frame above -50 dBFS, or None for a silent file."""
    loud = np.flatnonzero(frame_dbfs(decoded) > SILENCE_DBFS)
    return float(loud[0] * FRAME_SECONDS) if len(loud) else None


def non_silent_seconds(decoded: Decoded) -> float:
    return float(np.count_nonzero(frame_dbfs(decoded) > SILENCE_DBFS) * FRAME_SECONDS)


def loudness_db(decoded: Decoded, start: float, end: float) -> float:
    """RMS level in dBFS of the mono mix between two times."""
    a, b = round(start * decoded.sample_rate), round(end * decoded.sample_rate)
    part = decoded.mono[a:b]
    if len(part) == 0:
        return -np.inf
    rms = float(np.sqrt(np.mean(part**2)))
    return 20 * np.log10(rms) if rms > 0 else -np.inf


def peaks(decoded: Decoded, n: int = 1000) -> list[float]:
    """Waveform overview: mono max |x| per equal time bucket, normalized to max 1 (research S7)."""
    mono = np.abs(decoded.mono)
    edges = np.linspace(0, len(mono), n + 1).astype(int)
    values = np.array([mono[a:b].max() if b > a else 0.0 for a, b in pairwise(edges)])
    top = values.max()
    return (values / top if top > 0 else values).tolist()
