"""FR-013 and research R6: same file, same cues; GPU and CPU give the same cues."""

import pytest

from reallyhotcues.analysis import analyze_track
from reallyhotcues.audio import decode, fingerprint
from reallyhotcues.device import pick_device
from reallyhotcues.model import SectionModel

pytestmark = pytest.mark.models


# both section models must be deterministic and device-equivalent (Constitution VII, T010)
MODELS = pytest.mark.parametrize("model", list(SectionModel))


def analyze(path, device, model=SectionModel.ALL_IN_ONE):
    d = decode(str(path))
    t = analyze_track(d, fingerprint(d), (str(path),), device=device, section_model=model)
    return [(c.label, c.time, c.name, c.hot, c.memory) for c in t.candidates], t.tempo_profile


@MODELS
def test_same_file_twice_gives_same_cues(fixtures, model):
    path = fixtures["stepped"].paths["wav"]
    assert analyze(path, pick_device(), model) == analyze(path, pick_device(), model)


@pytest.mark.device_equivalence
@pytest.mark.skipif(pick_device() == "cpu", reason="no GPU on this machine")
@MODELS
def test_gpu_and_cpu_give_same_cues(fixtures, model):
    path = fixtures["accelerating"].paths["wav"]
    assert analyze(path, pick_device(), model) == analyze(path, "cpu", model)
