"""FR-002, FR-004, SC-002: downbeats on the real audio, tempo changes detected (runs beat_this)."""

import numpy as np
import pytest

from reallyhotcues.analysis.beats import analyze_beats
from reallyhotcues.audio import decode
from reallyhotcues.device import pick_device
from reallyhotcues.model import Flag, TempoProfile

pytestmark = pytest.mark.models
TOLERANCE = 0.010


@pytest.mark.parametrize(
    "name, profile",
    [
        ("constant", TempoProfile.CONSTANT),
        ("lead_in", TempoProfile.CONSTANT),
        ("accelerating", TempoProfile.VARIABLE),
        ("stepped", TempoProfile.VARIABLE),
    ],
)
@pytest.mark.parametrize("ext", ["wav", "mp3", "flac"])
def test_downbeats_and_profile(fixtures, name, profile, ext):
    fx = fixtures[name]
    beat_map, got_profile, flags = analyze_beats(decode(str(fx.paths[ext])), pick_device())
    detected = np.array(beat_map.downbeats)
    errors = [np.min(np.abs(detected - t)) for t in fx.downbeats]
    assert max(errors) <= TOLERANCE, f"worst downbeat off by {max(errors) * 1000:.1f} ms"
    assert got_profile is profile
    assert (Flag.VARIABLE_TEMPO in flags) == (profile is TempoProfile.VARIABLE)


def test_beatless_track_has_no_beat(fixtures):
    beat_map, profile, flags = analyze_beats(
        decode(str(fixtures["beatless"].paths["wav"])), pick_device()
    )
    assert profile is TempoProfile.NO_BEAT and flags == {Flag.NO_BEAT}
    assert beat_map.downbeats == ()


def test_no_beat_in_silent_lead_in(fixtures):
    beat_map, *_ = analyze_beats(decode(str(fixtures["lead_in"].paths["wav"])), pick_device())
    assert beat_map.beats[0] >= 4.0 - TOLERANCE
