"""T001 spike, kept as a regression test: SongFormer runs on our stack (research S1)."""

import pytest

from reallyhotcues.analysis.labels import DIRECT, IGNORED, INSTRUMENTAL
from reallyhotcues.analysis.sections import detect_sections
from reallyhotcues.audio import decode
from reallyhotcues.device import make_deterministic, pick_device
from reallyhotcues.model import SectionModel

pytestmark = pytest.mark.models


@pytest.mark.device_equivalence
@pytest.mark.skipif(pick_device() == "cpu", reason="no GPU on this machine")
def test_gpu_and_cpu_give_the_same_segments(fixtures):
    make_deterministic()
    decoded = decode(str(fixtures["constant"].paths["wav"]))
    gpu = detect_sections(decoded, pick_device(), SectionModel.SONGFORMER)
    cpu = detect_sections(decoded, "cpu", SectionModel.SONGFORMER)
    assert gpu == cpu
    assert {s.label for s in gpu} <= DIRECT.keys() | INSTRUMENTAL | IGNORED
