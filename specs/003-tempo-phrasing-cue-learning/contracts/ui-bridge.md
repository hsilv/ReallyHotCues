# Contract: UI ↔ Core Bridge (changes in feature 003)

Base contracts: [001](../../001-auto-structure-hotcues/contracts/ui-bridge.md) and
[002](../../002-model-choice-waveform-player/contracts/ui-bridge.md). Their rules still apply:
- results are JSON;
- errors come back as `{"error": "<English text>"}` and are never raised;
- progress is reported by polling.

A candidate is identified by its `time`, rounded to 3 decimals, because no two candidates share
one. Every edit method:
- saves the track before it returns (FR-013);
- sets the status to `analyzed` (FR-014a);
- pushes the previous state on the track's undo stack;
- returns the new `TrackDetail`.

An edit that breaks a rule returns `{"error": ...}` and changes nothing. The rules are: more Hot Cues
than `limits.hot`, more than 10 Memory Cues, more than 16 candidates, or two candidates at one
position.

## Changed

| Method | Args | Returns | Spec |
|---|---|---|---|
| `track(fingerprint)` | str | `TrackDetail` (shape below) | FR-010, FR-014 |
| `waveform(fingerprint)` | str | `{"duration", "peaks": [float × 1000], "detail": [float], "detail_rate": 100}` | FR-010 (research T8) |
| `reanalyze_track(fingerprint, discard_corrections=false)` | str, bool | `TrackDetail`. A corrected track keeps its candidates and `bar_shift` unless `discard_corrections` is true; the beat map, sections and `analyzed_candidates` are always refreshed | FR-004, edge case |

## New: editing (User Story 3)

| Method | Args | Effect | Spec |
|---|---|---|---|
| `move_cue(fingerprint, time, to_time)` | str, float, float | Moves the candidate to the beat nearest `to_time` | FR-011, FR-012 |
| `add_cue(fingerprint, time, label)` | str, float, Label | Adds a candidate on the beat nearest `time`, marked neither hot nor memory | FR-011 |
| `delete_cue(fingerprint, time)` | str, float | Removes the candidate | FR-011 |
| `relabel_cue(fingerprint, time, label)` | str, float, Label | New label; name and color follow (`cue_name`, `COLORS`) | FR-011 |
| `mark_cue(fingerprint, time, hot, memory)` | str, float, bool, bool | Sets both marks | FR-009a, FR-011 |
| `shift_bar(fingerprint, beats)` | str, int | `bar_shift += beats`, normalized to `0..beats_per_bar−1`. Every candidate moves by `beats` beats | FR-012a |
| `undo(fingerprint)` | str | Restores the previous state, or returns an error "Nothing to undo" | FR-013 |
| `reset_cues(fingerprint)` | str | `candidates = analyzed_candidates`, `bar_shift = 0` | FR-013 |
| `reanalyze_tracks(fingerprints)` | [str] | `{}`. Re-analyzes each track in the worker thread; progress comes through `batch_status`. Used for "re-analyze all flagged variable tempo" | FR-004, FR-017a |

## New: learning (User Story 4)

| Method | Args | Returns | Spec |
|---|---|---|---|
| `learning()` | — | `Learning` | FR-021 |
| `reset_learning()` | — | `Learning`, after the corrections are deleted | FR-021 |

`approve(fingerprints)` is unchanged as a call. As a side effect it writes or replaces the
`Correction` of each corrected track and recomputes the rules (research T7).

## Shapes

`TrackDetail`:
- **removes** `cues`;
- **adds**:
  - `candidates: [Candidate]`, in time order;
  - `corrected: bool`;
  - `bar_shift: int`;
  - `beats: [float]`;
  - `downbeats: [float]`, already shifted;
  - `phrase_starts: [float]`;
  - `limits: {hot: int, memory: 10, candidates: 16}`, where `hot` is 8 minus the slots kept under
    Fill;
  - `can_undo: bool`;
  - `labels: [Label]`, every label, for the add and relabel menus.

`Candidate`:
- `{label, name, time, bar, color, hot, memory}`;
- `slot`: `int | null`. This is the Hot Cue slot it will be delivered in, derived (FR-009b), and
  null when not `hot`.

`Learning`:
- `{corrections_used: int, rules: {phrase_bars: int, renames: [{label, prev, next, to}],
  offsets: [{label, bars}]}}`.

`TrackSummary.flags` may also contain `off_phrase`.

`Report.delivery_failures` stays failures only. Serato's "Memory Cues left out" is an `ok`
result with a `reason`, listed under a new `Report.notes: [{path, target, note}]` (FR-009c).

## UI-only behavior (no bridge method)

- **Waveform layers**: overview (whole track) plus a zoomed detail window (8–64 bars,
  default 16). Phrase, bar and beat lines are drawn when ≥ 6 px apart (research T8), using the
  design tokens `--grid-phrase`, `--grid-bar` and `--grid-beat`, which are gray (FR-016).
- **Mouse**: drag a marker to move it, and snap shows during the drag. Double-click empty space
  adds a cue (asks for the label). Click a marker to select it.
- **Keyboard**, for the selected marker:
  - ←/→ moves it by one beat, Shift+←/→ by one bar;
  - `H` toggles Hot and `M` toggles Memory;
  - `L` opens the label menu;
  - Delete removes it;
  - Ctrl/Cmd+Z undoes.
  
  Without a selection, ←/→ still seeks by bar (feature 002).
- **Bar 1**: buttons "◀ Bar 1" / "Bar 1 ▶" call `shift_bar(−1 | +1)`.
- **Candidate list**: next to the waveform, with Hot/Memory checkboxes and the remaining counts
  (e.g. "Hot 7/8 · Memory 10/10").
- **Learning**: the Preferences panel shows the number of corrections used and the active rules,
  with a "Reset learning" button that asks for confirmation.
