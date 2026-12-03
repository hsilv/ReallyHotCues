"""Beats and downbeats (beat_this), tempo profile and no-beat check (research R2, R4).

Feature 003 (research T1): tempo is judged on a fit of the whole pulse, so single wrong beats
(off-beat 808s, rolls) cannot flag a steady track; a constant track gets a regular grid.
"""

from functools import cache

import numpy as np

from reallyhotcues.audio import Decoded, first_sound, non_silent_seconds
from reallyhotcues.model import BeatMap, Flag, TempoProfile

WINDOW_BEATS = 8  # no-beat check: IBI spread per window
TEMPO_WINDOW = 32  # beats per local tempo fit
TEMPO_TOLERANCE = 0.01  # local vs global period; start value, calibrated on sets A/B (T013)
MIN_VARIABLE_WINDOWS = 2
PHASE_SECONDS = 0.04  # global phase refinement range
OFF_PULSE = 0.25  # a beat further than this (in pulses) from the grid is an off-beat hit
MIN_COVERAGE = 0.5
MAX_IBI_CV = 0.15
REFINE_SECONDS = 0.08  # beat_this frames are 20 ms and can sit a few frames late
REFINE_SIGMA = 0.04  # prefer attacks close to the model's estimate


@cache
def _model(device: str):
    from beat_this.inference import Audio2Beats

    return Audio2Beats(checkpoint_path="final0", device=device, dbn=False)


def detect(decoded: Decoded, device: str) -> tuple[np.ndarray, np.ndarray]:
    """Raw beat and downbeat times from the model."""
    beats, downbeats = _model(device)(decoded.mono, decoded.sample_rate)
    return np.asarray(beats, float), np.asarray(downbeats, float)


def _onset(decoded: Decoded) -> tuple[np.ndarray, int]:
    """Attack strength per 1 ms frame, and the frame length in samples."""
    hop = max(1, decoded.sample_rate // 1000)
    mono = np.diff(decoded.mono, prepend=0.0)  # pre-emphasis: sharp attacks, less bass ripple
    usable = len(mono) - len(mono) % hop
    energy = np.square(mono[:usable]).reshape(-1, hop).sum(axis=1)
    envelope = np.convolve(energy, np.ones(11) / 11, mode="same")  # 11 ms, removes bass ripple
    return np.maximum(np.diff(envelope, prepend=0.0), 0.0), hop


def refine(times: np.ndarray, decoded: Decoded) -> np.ndarray:
    """Move each time to the strongest attack near it (±80 ms, weighted toward the estimate)."""
    if len(times) == 0:
        return times
    sr = decoded.sample_rate
    onset, hop = _onset(decoded)
    radius = round(REFINE_SECONDS * sr / hop)
    out = []
    for t in times:
        c = round(t * sr / hop)
        lo, hi = max(0, c - radius), min(len(onset), c + radius + 1)
        if hi <= lo:
            out.append(t)
            continue
        offsets = (np.arange(lo, hi) - c) * hop / sr
        weight = np.exp(-0.5 * (offsets / REFINE_SIGMA) ** 2)
        out.append((lo + int(np.argmax(onset[lo:hi] * weight))) * hop / sr)
    return np.maximum(np.array(out), 0.0)


def keep_audible(times: np.ndarray, decoded: Decoded) -> np.ndarray:
    """Drop beats the model extrapolated into leading silence (a beatless intro has no beat)."""
    start = first_sound(decoded)
    if start is None:
        return times[:0]
    return times[times >= start - 0.02]


def build_beat_map(beats: np.ndarray, downbeats: np.ndarray) -> BeatMap:
    """Downbeats snapped onto the nearest beat so they are a subset of beats."""
    beats = np.unique(np.round(beats, 4))
    if len(beats) == 0:
        return BeatMap((), (), 0.0)
    idx = np.unique([int(np.argmin(np.abs(beats - d))) for d in downbeats])
    ibi = np.diff(beats)
    bpm = float(60 / np.median(ibi)) if len(ibi) else 0.0
    return BeatMap(tuple(beats.tolist()), tuple(beats[idx].tolist()), round(bpm, 2))


def index_beats(beats: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Beats with an integer pulse index. Off-pulse beats (an 808 between two beats: about half a
    pulse away from the grid of the last kept beat) are dropped; missing beats leave a gap, and
    half-time stretches step by 2 (FR-003)."""
    ibi = float(np.median(np.diff(beats)))
    gaps = np.diff(beats) / ibi
    # anchor on the first beat whose neighbour is one pulse away, so an off-beat first hit
    # cannot shift the whole index
    first = next((i for i, g in enumerate(gaps) if abs(g - 1) <= OFF_PULSE), 0)
    kept, idx = [beats[first]], [0]
    for b in beats[first + 1 :]:
        pulses = (b - kept[-1]) / ibi
        step = round(pulses)
        if step >= 1 and abs(pulses - step) <= OFF_PULSE:
            kept.append(b)
            idx.append(idx[-1] + step)
    return np.array(kept), np.array(idx, float)


def _theil_sen(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    i, j = np.triu_indices(len(x), 1)
    slope = float(np.median((y[j] - y[i]) / (x[j] - x[i])))
    return float(np.median(y - slope * x)), slope


def fit_pulse(beats: np.ndarray) -> tuple[float, float]:
    """(t0, period) of the best constant pulse through the beats."""
    kept, idx = index_beats(beats)
    return _theil_sen(idx, kept)


def regular_grid(t0: float, period: float, start: float, end: float) -> np.ndarray:
    """Every pulse t0 + k * period from the one nearest `start` to the one nearest `end`."""
    k = np.arange(round((start - t0) / period), round((end - t0) / period) + 1)
    return t0 + k * period


def bar_phase(grid: np.ndarray, downbeats: np.ndarray) -> tuple[int, int]:
    """(grid index of a bar start mod beats per bar, beats per bar) by the model's majority."""
    k = np.unique([int(np.argmin(np.abs(grid - d))) for d in downbeats])
    per_bar = int(np.median(np.diff(k))) if len(k) > 1 else 4
    per_bar = max(per_bar, 1)
    return int(np.bincount(k % per_bar, minlength=per_bar).argmax()), per_bar


def tempo_profile(beats: np.ndarray, downbeats: np.ndarray, non_silent: float) -> TempoProfile:
    if len(beats) < WINDOW_BEATS + 1 or len(downbeats) < 2:
        return TempoProfile.NO_BEAT
    kept, idx = index_beats(beats)
    steps = np.diff(idx)
    if len(kept) < WINDOW_BEATS + 1:
        return TempoProfile.NO_BEAT
    pulse = np.diff(kept) / steps  # per-pulse interval: extra and missing beats do not count
    covered = np.diff(kept)[steps <= 2].sum()
    windows = np.lib.stride_tricks.sliding_window_view(pulse, WINDOW_BEATS)
    cv = windows.std(axis=1) / windows.mean(axis=1)
    if covered < MIN_COVERAGE * non_silent or np.mean(cv > MAX_IBI_CV) > 0.5:
        return TempoProfile.NO_BEAT
    period = _theil_sen(idx, kept)[1]
    deviating = 0
    for lo in range(0, int(idx[-1]) + 1, TEMPO_WINDOW):
        inside = (idx >= lo) & (idx < lo + TEMPO_WINDOW)
        if inside.sum() >= TEMPO_WINDOW // 2:
            local = np.polyfit(idx[inside], kept[inside], 1)[0]
            deviating += abs(local / period - 1) > TEMPO_TOLERANCE
    return TempoProfile.VARIABLE if deviating >= MIN_VARIABLE_WINDOWS else TempoProfile.CONSTANT


def refine_phase(grid: np.ndarray, decoded: Decoded) -> np.ndarray:
    """Shift the whole grid (±40 ms) to where attacks line up best over all its beats."""
    onset, hop = _onset(decoded)
    rate = decoded.sample_rate / hop
    radius = round(PHASE_SECONDS * rate)
    frames = np.round(grid * rate).astype(int)
    scores = []
    for off in range(-radius, radius + 1):
        f = frames + off
        f = f[(f >= 0) & (f < len(onset))]
        scores.append(onset[f].mean() if len(f) else 0.0)
    return grid + (int(np.argmax(scores)) - radius) / rate


PROFILE_FLAGS = {TempoProfile.VARIABLE: {Flag.VARIABLE_TEMPO}, TempoProfile.NO_BEAT: {Flag.NO_BEAT}}


def analyze_beats(decoded: Decoded, device: str) -> tuple[BeatMap, TempoProfile, frozenset[Flag]]:
    raw_beats, raw_downbeats = detect(decoded, device)
    beats = keep_audible(np.unique(np.round(raw_beats, 4)), decoded)
    downbeats = keep_audible(raw_downbeats, decoded)
    profile = tempo_profile(beats, downbeats, non_silent_seconds(decoded))
    if profile is TempoProfile.NO_BEAT:
        beat_map = BeatMap((), (), 0.0)
    elif profile is TempoProfile.CONSTANT:
        t0, period = fit_pulse(beats)
        grid = refine_phase(regular_grid(t0, period, beats[0], beats[-1]), decoded)
        grid = keep_audible(grid[grid >= 0], decoded)
        phase, per_bar = bar_phase(grid, downbeats)
        grid = np.round(grid, 4)
        beat_map = BeatMap(
            tuple(grid.tolist()), tuple(grid[phase::per_bar].tolist()), round(60 / period, 2)
        )
    else:  # variable: per-beat path as before feature 003
        beat_map = build_beat_map(
            keep_audible(refine(raw_beats, decoded), decoded),
            keep_audible(refine(raw_downbeats, decoded), decoded),
        )
    return beat_map, profile, frozenset(PROFILE_FLAGS.get(profile, ()))
