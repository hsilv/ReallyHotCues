"""Tempo judged on the whole pulse (feature 003 research T1, FR-001-FR-003). Synthetic, no audio."""

import numpy as np
import pytest

from reallyhotcues.analysis.beats import bar_phase, fit_pulse, regular_grid, tempo_profile
from reallyhotcues.model import TempoProfile

PERIOD = 60 / 95  # 95 BPM, reggaeton
RNG = np.random.default_rng(7)


def pulse(n=400, start=1.0, period=PERIOD):
    return start + period * np.arange(n)


def profile(beats, downbeats=None):
    downbeats = beats[::4] if downbeats is None else downbeats
    return tempo_profile(beats, downbeats, non_silent=float(beats[-1] - beats[0]) + 1)


def test_jitter_is_constant_and_the_grid_finds_the_pulse():
    true = pulse()
    beats = true + RNG.uniform(-0.06, 0.06, len(true))
    assert profile(beats) is TempoProfile.CONSTANT
    t0, period = fit_pulse(beats)
    grid = regular_grid(t0, period, beats[0], beats[-1])
    assert abs(period - PERIOD) < 0.0005
    assert np.max(np.abs(grid[: len(true)] - true)) < 0.03  # jitter averages out


def test_extra_off_beat_hits_are_constant():
    true = pulse()
    extra = true[::8] + PERIOD * 0.5  # a stray 808 detected between beats, once per 2 bars
    beats = np.sort(np.concatenate([true, extra]))
    assert profile(beats) is TempoProfile.CONSTANT
    assert abs(fit_pulse(beats)[1] - PERIOD) < 0.0005


def test_an_off_beat_first_hit_does_not_shift_the_pulse():
    true = pulse()
    beats = np.concatenate([[true[0] - PERIOD / 2], true])
    t0, period = fit_pulse(beats)
    assert abs(period - PERIOD) < 0.0005 and abs(t0 - true[0]) < 0.001


def test_missing_beats_are_constant():
    true = pulse()
    beats = np.delete(true, RNG.choice(len(true), 60, replace=False))
    assert profile(beats) is TempoProfile.CONSTANT
    assert abs(fit_pulse(beats)[1] - PERIOD) < 0.0005


def test_half_time_stretch_is_the_same_pulse():
    true = pulse()
    beats = np.concatenate([true[:100], true[100:200:2], true[200:]])  # half density, same BPM
    assert profile(beats) is TempoProfile.CONSTANT


@pytest.mark.parametrize(
    "beats",
    [
        np.cumsum(60 / np.linspace(97, 100, 400)),  # 3 % ramp
        np.concatenate([pulse(200), pulse(200, 1 + 200 * PERIOD, 60 / 100)]),  # 95 -> 100 BPM
    ],
    ids=["ramp", "step"],
)
def test_real_tempo_changes_are_variable(beats):
    assert profile(beats) is TempoProfile.VARIABLE


def test_bar_phase_votes_through_noisy_downbeats():
    grid = pulse()
    model = grid[1::4].copy()  # bar starts on grid index 1
    model[::5] = grid[2::4][: len(model[::5])]  # every fifth vote is wrong
    assert bar_phase(grid, model) == (1, 4)


def test_three_four_keeps_three_beat_bars():
    grid = pulse()
    assert bar_phase(grid, grid[2::3]) == (2, 3)
