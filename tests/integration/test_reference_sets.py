"""Reference-set numbers for SC-001-SC-003 (feature 003, T001/T013/T019).

Set RHC_REFERENCE_SETS to a JSON file:
  {"A": [{"path": "...", "bpm": 95.0}, ...],          # steady tempo, DJ's BPM
   "B": [{"path": "..."}, ...],                        # real tempo changes
   "C": [{"path": "...", "starts": [{"label": "Pre-Chorus", "time": 31.2}, ...]}, ...]}
Skipped without it. Prints the numbers for verification.md; asserts only once calibrated (T013).
"""

import json
import os
from pathlib import Path

import numpy as np
import pytest

from reallyhotcues.analysis import analyze_track
from reallyhotcues.audio import decode, fingerprint
from reallyhotcues.model import Flag

pytestmark = pytest.mark.models
SETS = os.environ.get("RHC_REFERENCE_SETS")
RECALL_LABELS = {"Pre-Chorus", "Post-Chorus", "Bridge"}


@pytest.fixture(scope="module")
def sets():
    if not SETS:
        pytest.skip("RHC_REFERENCE_SETS not set")
    return json.loads(Path(SETS).read_text())


def analyze(path: str):
    decoded = decode(path)
    return analyze_track(decoded, fingerprint(decoded), (path,))


def test_tempo_sets(sets):
    for name in ("A", "B"):
        tracks = [(e, analyze(e["path"])) for e in sets.get(name, [])]
        variable = [e["path"] for e, t in tracks if Flag.VARIABLE_TEMPO in t.flags]
        print(f"\nset {name}: {len(variable)}/{len(tracks)} flagged variable tempo")
        for e, t in tracks:
            bpm = t.beat_map.median_bpm if t.beat_map else None
            off = f" (DJ {e['bpm']}, off {abs(bpm - e['bpm']):.2f})" if "bpm" in e and bpm else ""
            print(f"  {Path(e['path']).name}: {t.tempo_profile} {bpm}{off}")


def phrase_grid(downbeats: np.ndarray, truth: list[float]) -> np.ndarray:
    """4-bar phrase starts, anchored where the DJ's own starts fit best (independent of the app)."""
    best = max(range(4), key=lambda a: sum(_near(downbeats[a::4], t) for t in truth))
    return downbeats[best::4]


def _near(grid: np.ndarray, t: float, tol: float = 0.05) -> bool:
    return len(grid) > 0 and float(np.min(np.abs(grid - t))) <= tol


def test_section_set(sets):
    on_phrase = boundaries = found = wanted = 0
    for e in sets.get("C", []):
        t = analyze(e["path"])
        if not t.beat_map or len(t.beat_map.downbeats) < 2:
            print(f"\n  {Path(e['path']).name}: no beat grid")
            continue
        downbeats = np.array(t.beat_map.downbeats)
        bar = float(np.median(np.diff(downbeats)))
        grid = phrase_grid(downbeats, [s["time"] for s in e["starts"]])
        starts = [s.start for s in t.sections[1:]]
        boundaries += len(starts)
        on_phrase += sum(_near(grid, s) for s in starts)
        for s in (s for s in e["starts"] if s["label"] in RECALL_LABELS):
            wanted += 1
            found += any(
                str(sec.label) == s["label"] and abs(sec.start - s["time"]) <= bar
                for sec in t.sections
            )
    print(f"\nset C: {on_phrase}/{boundaries} boundaries on a phrase start")
    print(f"set C: {found}/{wanted} pre-chorus/post-chorus/bridge starts found within one bar")
