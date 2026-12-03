"""The single player, on the same decoded PCM the analysis used (research R9, S6).

A sample cursor read by the stream callback is the one source of truth for the position, so
the waveform fill can follow the audio (SC-004).
"""

import threading

import sounddevice

from reallyhotcues.audio import Decoded, decode


class Player:
    def __init__(self):
        self._lock = threading.Lock()
        self._cached: tuple[str, Decoded] | None = None  # last decoded track: instant replays
        self._stream = None
        self._path: str | None = None
        self._cursor = 0  # next sample handed to the sound card

    def decoded(self, path: str) -> Decoded:
        """Decoded PCM of a track, shared with the waveform (FR-012: one time base)."""
        if not self._cached or self._cached[0] != path:
            self._cached = (path, decode(path))
        return self._cached[1]

    def _callback(self, outdata, frames, time_info, status) -> None:
        pcm = self._cached[1].pcm
        chunk = pcm[self._cursor : self._cursor + frames]
        outdata[: len(chunk)] = chunk
        outdata[len(chunk) :] = 0
        self._cursor += len(chunk)
        if len(chunk) < frames:
            raise sounddevice.CallbackStop

    def _heard(self) -> float:
        """Position the listener hears now: samples handed over minus the output latency."""
        latency = self._stream.latency if self._stream else 0.0
        return max(0.0, self._cursor / self._cached[1].sample_rate - latency)

    def _close(self) -> None:
        if self._stream:
            self._stream.abort()
            self._stream.close()
            self._stream = None

    def play(self, path: str, time: float) -> None:
        """Start at sample round(time x rate); any playback already running stops first."""
        with self._lock:
            self._close()
            decoded = self.decoded(path)
            self._path = path
            self._cursor = min(max(round(time * decoded.sample_rate), 0), len(decoded.pcm))
            self._stream = sounddevice.OutputStream(
                samplerate=decoded.sample_rate,
                channels=decoded.pcm.shape[1],
                dtype="float32",
                callback=self._callback,
            )
            self._stream.start()

    def stop(self) -> float:
        """Stop (the UI's pause) and return the heard position; play() there resumes."""
        with self._lock:
            if not self._stream:
                return self._cursor / self._cached[1].sample_rate if self._cached else 0.0
            position = self._heard()
            self._close()
            self._cursor = round(position * self._cached[1].sample_rate)
            return position

    def state(self) -> dict:
        with self._lock:
            if self._stream and not self._stream.active:  # played to the end
                self._close()
                self._cursor = 0
            playing = self._stream is not None
            position = self._heard() if self._cached else 0.0
            return {"path": self._path, "playing": playing, "position": position}
