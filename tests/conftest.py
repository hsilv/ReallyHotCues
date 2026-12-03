"""Synthetic fixtures with known downbeats (research R11): no reference set, the truth is built in."""

from dataclasses import dataclass
from pathlib import Path

import av
import numpy as np
import pytest

SR = 44100
FORMATS = {  # extension: (container format, codec, sample format)
    "wav": ("wav", "pcm_s16le", "s16"),
    "aiff": ("aiff", "pcm_s16be", "s16"),
    "flac": ("flac", "flac", "s16"),
    "mp3": ("mp3", "libmp3lame", "fltp"),
    "m4a": ("ipod", "aac", "fltp"),
}


@dataclass(frozen=True)
class Fixture:
    name: str
    beats: np.ndarray  # true beat times (s)
    downbeats: np.ndarray  # true downbeat times (s)
    pcm: np.ndarray  # float32 (samples, 2)
    paths: dict[str, Path]  # extension -> file


def beat_times(bpm_at, start: float, end: float) -> np.ndarray:
    """Beat times when the tempo at time t is bpm_at(t)."""
    times, t = [], start
    while t < end:
        times.append(t)
        t += 60.0 / bpm_at(t)
    return np.array(times)


def render(beats: np.ndarray, duration: float, lead_in: float = 0.0) -> np.ndarray:
    """Pop-like bar: kick on 1 and 3, snare on 2 and 4, soft eighth hats, chord change each bar."""
    n = round(duration * SR)
    out = np.zeros(n, np.float32)
    t = np.arange(round(0.25 * SR)) / SR
    kick = np.sin(2 * np.pi * (50 + 120 * np.exp(-t * 30)) * t) * np.exp(-t * 12)
    rng = np.random.default_rng(0)
    ts = np.arange(round(0.15 * SR)) / SR
    snare = (rng.standard_normal(len(ts)) * 0.6 + np.sin(2 * np.pi * 190 * ts)) * np.exp(-ts * 25)
    th = np.arange(round(0.03 * SR)) / SR
    hat = rng.standard_normal(len(th)) * np.exp(-th * 120)
    chords = [
        (220.0, 277.2, 329.6),
        (196.0, 246.9, 293.7),
        (174.6, 220.0, 261.6),
        (164.8, 207.7, 246.9),
    ]

    def add(sig, at, gain):
        i = round(at * SR)
        seg = sig[: max(0, n - i)]
        out[i : i + len(seg)] += gain * seg

    for k, b in enumerate(beats):
        pos = k % 4
        add(kick if pos in (0, 2) else snare, b, 0.9 if pos == 0 else 0.6)
        nxt = beats[k + 1] if k + 1 < len(beats) else b + 0.5
        add(hat, b, 0.08)
        add(hat, (b + nxt) / 2, 0.05)
        if pos == 0:
            bar_end = beats[k + 4] if k + 4 < len(beats) else duration
            tt = np.arange(round((bar_end - b) * SR)) / SR
            pad = sum(np.sin(2 * np.pi * f * tt) for f in chords[(k // 4) % 4]) / 3
            add(pad * np.minimum(1, tt * 20), b, 0.15)
    out[: round(lead_in * SR)] = 0
    return np.stack([out, out], axis=1) * 0.8


def encode(pcm: np.ndarray, path: Path) -> None:
    fmt, codec, sample_fmt = FORMATS[path.suffix[1:]]
    with av.open(str(path), "w", format=fmt) as container:
        stream = container.add_stream(codec, rate=SR, layout="stereo")
        if codec == "libmp3lame":
            stream.bit_rate = 320_000
        data = (
            pcm.T.copy() if sample_fmt == "fltp" else (np.clip(pcm, -1, 1) * 32767).astype(np.int16)
        )
        for i in range(0, pcm.shape[0], 4096):
            chunk = (
                data[:, i : i + 4096] if sample_fmt == "fltp" else data[i : i + 4096].reshape(1, -1)
            )
            frame = av.AudioFrame.from_ndarray(
                np.ascontiguousarray(chunk), format=sample_fmt, layout="stereo"
            )
            frame.rate = SR
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)


def make_fixture(
    root: Path, name: str, beats: np.ndarray, duration: float, lead_in=0.0, formats=FORMATS
):
    pcm = render(beats, duration, lead_in) if len(beats) else pad_only(duration)
    paths = {}
    for ext in formats:
        p = root / f"{name}.{ext}"
        encode(pcm, p)
        paths[ext] = p
    return Fixture(name, beats, beats[::4], pcm, paths)


def pad_only(duration: float) -> np.ndarray:
    """A beatless, slowly swelling drone (ambient case)."""
    t = np.arange(round(duration * SR)) / SR
    swell = 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t)
    sig = sum(np.sin(2 * np.pi * f * t + p) for f, p in ((110, 0), (164.8, 1), (220.3, 2))) / 3
    mono = (0.3 * swell * sig).astype(np.float32)
    return np.stack([mono, mono], axis=1)


@pytest.fixture(scope="session")
def fixtures(tmp_path_factory) -> dict[str, Fixture]:
    root = tmp_path_factory.mktemp("fixtures")
    d = 60.0
    return {
        "constant": make_fixture(root, "constant", beat_times(lambda t: 120.0, 0.5, d - 1), d),
        "accelerating": make_fixture(
            root, "accelerating", beat_times(lambda t: 100 + 30 * t / d, 0.5, d - 1), d
        ),
        "stepped": make_fixture(
            root, "stepped", beat_times(lambda t: 110.0 if t < 30 else 128.0, 0.5, d - 1), d
        ),
        "beatless": make_fixture(root, "beatless", np.array([]), 30.0),
        "lead_in": make_fixture(
            root, "lead_in", beat_times(lambda t: 120.0, 4.0, d - 1), d, lead_in=4.0
        ),
    }
