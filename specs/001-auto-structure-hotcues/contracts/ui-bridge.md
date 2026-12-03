# Contract: UI ↔ Core Bridge

The web UI calls these Python methods through `pywebview`'s `window.pywebview.api`. All calls
return JSON-serializable data; errors are returned as `{"error": "<user-facing English text>"}`,
never raised into the UI.

| Method | Args | Returns | Spec |
|---|---|---|---|
| `device()` | — | `{"device": "cuda"\|"mps"\|"cpu"}` for the header | Constitution VII |
| `choose_folder()` | — | `{"folder": str}` or `{"folder": null}` (cancelled) | FR-001 |
| `start_batch(folder, reanalyze=False)` | str, bool | `{"batch_id": str}`; skips analyzed/approved/delivered, re-analyzes rejected; `reanalyze=True` re-analyzes all | FR-001, FR-012 |
| `reanalyze_track(fingerprint)` | str | `TrackDetail` | FR-012 |
| `batch_status(batch_id)` | str | `{"phase": "scanning"\|"analyzing"\|"done", "done": int, "total": int, "tracks": [TrackSummary], "skipped": [{path, reason}]}` | FR-011 |
| `track(fingerprint)` | str | `TrackDetail` | FR-009 |
| `play(fingerprint, slot)` | — | Replaced by `play(fingerprint, time)`: see [feature 002 ui-bridge.md](../../002-model-choice-waveform-player/contracts/ui-bridge.md) | FR-009 |
| `stop()` | — | Now returns `{position}`: see [feature 002 ui-bridge.md](../../002-model-choice-waveform-player/contracts/ui-bridge.md) | FR-009 |
| `set_existing_cue_choice(fingerprint, choice)` | str, `skip\|fill\|redo` | `TrackDetail` (cues recomputed) | FR-008b |
| `approve(fingerprints)` | list[str] | `{}` | FR-010 |
| `reject(fingerprints)` | list[str] | `{}` | FR-010 |
| `choose_output_folder()` | — | `{"folder": str}` or `{"folder": null}` (cancelled) | FR-014 |
| `deliver(batch_id, out_folder=None)` | str, str\|null | `Report`; null ⇒ `<folder>/ReallyHotCues export` | FR-007, FR-011, FR-014 |

## Shapes

- `TrackSummary`: `{fingerprint, paths, status, flags: [variable_tempo|no_beat|partially_filled|has_existing_cues]}`
- `TrackDetail`: `TrackSummary` + `{duration, median_bpm, choice: skip|fill|redo|null, cues: [{slot, label, name, time, bar, color}], existing_cues: [...], replaced_cues: [...]}`
  - `bar` = 1-based index of the cue's downbeat (FR-009).
  - `replaced_cues` is non-empty only under `redo` (FR-008b).
- `Report`: `{processed, approved, rejected, flagged, skipped: [{path, reason}], duplicates: [{fingerprint, paths}], delivery_failures: [{path, target, reason}], outputs: [{path, warning}]}`
  - `warning`: per import file, the FR-008c notice that importing may replace Hot Cues already set inside that program.

Polling `batch_status` (every 500 ms while a batch runs) is the only progress mechanism.
