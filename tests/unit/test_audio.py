import shutil

import pytest
from mutagen.flac import FLAC

from reallyhotcues.audio import decode, fingerprint, first_sound


def test_fingerprint_survives_tag_change(fixtures, tmp_path):
    src = fixtures["constant"].paths["flac"]
    copy = tmp_path / "copy.flac"
    shutil.copy(src, copy)
    audio = FLAC(copy)
    audio["title"] = "renamed by a DJ"
    audio.save()
    assert fingerprint(decode(str(copy))) == fingerprint(decode(str(src)))


def test_fingerprint_changes_with_audio(fixtures):
    a = fingerprint(decode(str(fixtures["constant"].paths["wav"])))
    b = fingerprint(decode(str(fixtures["stepped"].paths["wav"])))
    assert a != b


def test_first_sound_after_silent_lead_in(fixtures):
    assert first_sound(decode(str(fixtures["lead_in"].paths["wav"]))) == pytest.approx(
        4.0, abs=0.01
    )


def test_peaks_are_1000_normalized_buckets():
    import numpy as np

    from reallyhotcues.audio import Decoded, peaks

    pcm = np.zeros((40000, 2), np.float32)
    pcm[10000] = 0.5  # a click at 25% of the track
    p = peaks(Decoded(pcm, 8000))
    assert len(p) == 1000 and max(p) == 1.0
    assert p.index(1.0) == 250  # same time base as cues (FR-012)
    assert peaks(Decoded(np.zeros((40000, 2), np.float32), 8000)) == [0.0] * 1000
