# Verification: feature 003

## Reference sets (T001)

Defined in the JSON file given to `RHC_REFERENCE_SETS` (format: tests/integration/test_reference_sets.py).

| Set | Purpose | Tracks | File |
|---|---|---|---|
| A | steady tempo, Latin/trap (SC-001) | _pending: DJ_ | |
| B | real tempo changes (SC-002) | _pending: DJ_ | |
| C | hand-marked section starts (SC-003) | _pending: DJ_ | |

## Baseline (build before feature 003)

The pre-feature source is archived in `baseline-src.tar.gz` (same folder). To measure the baseline:

```bash
mkdir -p /tmp/rhc-baseline && tar xzf specs/003-tempo-phrasing-cue-learning/baseline-src.tar.gz -C /tmp/rhc-baseline
RHC_REFERENCE_SETS=refsets.json PYTHONPATH=/tmp/rhc-baseline/src \
  uv run pytest -m models -s tests/integration/test_reference_sets.py
```

| Measure | Baseline | After |
|---|---|---|
| A flagged variable (SC-001: ≤ 1/30) | _pending_ | _pending_ |
| A BPM within 0.1 of DJ | _pending_ | _pending_ |
| B still flagged (SC-002: ≥ 9/10) | _pending_ | _pending_ |
| C boundaries on phrase start (SC-003: all) | _pending_ | _pending_ |
| C pre/post-chorus/bridge found within 1 bar (SC-003: ≥ 80 %) | _pending_ | _pending_ |

## Learning (SC-005, SC-006, T036)

After the DJ corrects and approves at least 40 tracks:

```bash
uv run python -m reallyhotcues.learning --holdout 20
```

| Measure | Result |
|---|---|
| Cues needing correction on 20 held-out tracks, without → with learning (SC-005: ≥ 25 % fewer) | _pending: DJ corrections_ |
| Never worse (SC-006) | _pending: DJ corrections_ |
| Learning leaves analyzed/approved tracks alone until reanalyzed (FR-017a, FR-019) | _pending_ |
| Reset learning empties the rules and the count (FR-021) | automated: tests/unit/test_learning.py |

## Automated checks done during implementation (2026-12-02)

- Synthetic tempo cases (jitter, off-beat 808 hits, missing beats, half-time, a real ramp and
  step): tests/unit/test_tempo.py.
- Real-model beats and determinism on the fixtures (beat_this, All-In-One, SongFormer, GPU vs CPU):
  tests/integration/test_beats.py, test_determinism.py, 18 passed.
- Editing rules (snap to beat, refusals, limits, bar-1 shift, reset), re-delivery without
  duplicate Serato cues, Fill slots kept, Memory Cues in rekordbox.xml (`Num="-1"`) and .nml
  (`HOTCUE="-1"`), the Serato "left out" note: tests/unit/test_cues.py, test_bridge_edit.py,
  tests/integration/test_serato_tags.py, test_rekordbox_xml.py, test_traktor_nml.py,
  test_batch.py.
- Learning: score, evidence rule, 8-bar phrases, leave-one-out gate, determinism, persistence and
  reset: tests/unit/test_learning.py.
- UI smoke test in headless Chromium with a mocked bridge: the editor loads, a selected cue moves
  one beat with →, the Preferences panel lists the learned rules; no console errors. This is not
  the quickstart §4 run (T030), which needs the real app and the DJ programs.
