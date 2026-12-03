"""Player on a callback stream (research S6, data-model.md "Playback state")."""

import numpy as np
import pytest

from reallyhotcues import playback
from reallyhotcues.audio import Decoded

RATE = 44100
LATENCY = 0.05


class CallbackStop(Exception):
    pass


class FakeStream:
    def __init__(self, samplerate, channels, dtype, callback):
        self.callback, self.channels = callback, channels
        self.latency = LATENCY
        self.active = False
        self.closed = False

    def start(self):
        self.active = True

    def abort(self):
        self.active = False

    def close(self):
        self.closed = True

    def pull(self, frames):
        """What the sound card does: ask the callback for the next frames."""
        out = np.empty((frames, self.channels), np.float32)
        try:
            self.callback(out, frames, None, None)
        except CallbackStop:
            self.active = False
        return out


class FakeSounddevice:
    CallbackStop = CallbackStop

    def __init__(self):
        self.streams = []

    def OutputStream(self, **kwargs):
        self.streams.append(FakeStream(**kwargs))
        return self.streams[-1]


@pytest.fixture
def sd(monkeypatch):
    sd = FakeSounddevice()
    monkeypatch.setattr(playback, "sounddevice", sd)
    ramp = np.arange(RATE * 10, dtype=np.float32)[:, None].repeat(2, axis=1)  # sample i = i
    monkeypatch.setattr(playback, "decode", lambda path: Decoded(ramp, RATE))
    return sd


def test_starts_reading_at_the_requested_sample(sd):
    playback.Player().play("/a.mp3", 2.5)
    assert sd.streams[-1].pull(4)[0, 0] == round(2.5 * RATE)


def test_position_follows_consumed_frames_minus_latency(sd):
    p = playback.Player()
    p.play("/a.mp3", 1.0)
    sd.streams[-1].pull(RATE)  # one second handed to the card
    state = p.state()
    assert state["playing"] and state["path"] == "/a.mp3"
    assert state["position"] == pytest.approx(2.0 - LATENCY)


def test_stop_returns_heard_position_and_resume_continues(sd):
    p = playback.Player()
    p.play("/a.mp3", 1.0)
    sd.streams[-1].pull(RATE)
    assert p.stop() == pytest.approx(2.0 - LATENCY)
    assert not p.state()["playing"]
    p.play("/a.mp3", p.state()["position"])
    assert sd.streams[-1].pull(1)[0, 0] == round((2.0 - LATENCY) * RATE)


def test_one_playback_at_a_time(sd):
    p = playback.Player()
    p.play("/a.mp3", 1.0)
    p.play("/a.mp3", 3.0)
    first, second = sd.streams
    assert not first.active and first.closed and second.active


def test_end_of_track_stops_and_resets_to_start(sd):
    p = playback.Player()
    p.play("/a.mp3", 9.5)
    sd.streams[-1].pull(RATE)  # past the end: callback stops the stream
    assert p.state() == {"path": "/a.mp3", "playing": False, "position": 0.0}
