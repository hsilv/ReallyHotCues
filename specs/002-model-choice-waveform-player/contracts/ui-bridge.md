# Contract: UI ↔ Core Bridge (changes in feature 002)

Base contract: [feature 001 ui-bridge.md](../../001-auto-structure-hotcues/contracts/ui-bridge.md).
The same rules apply:
- results are JSON;
- errors come back as `{"error": "<English text>"}`, never raised;
- progress is reported by polling.

## Changed

| Method | Args | Returns | Spec |
|---|---|---|---|
| `play(fingerprint, time)` | str, float seconds | `{}`. Replaces `play(fingerprint, slot)`. Starts the single player at `time`; any playback already running stops first. Used by the cue buttons, the waveform and the markers. | FR-013, FR-015 |
| `stop()` | — | `{"position": float}`. Stops and returns the heard position; the UI's pause. | FR-013 |
| `track(fingerprint)` | str | `TrackDetail` with the new fields below | FR-005, FR-017 |

## New

| Method | Args | Returns | Spec |
|---|---|---|---|
| `player_state()` | — | `{"fingerprint": str\|null, "playing": bool, "position": float}`. Polled every 250 ms while playing. | FR-014, SC-004 |
| `waveform(fingerprint)` | str | `{"duration": float, "peaks": [float × 1000]}`. Analyzed tracks only; otherwise an error. | FR-011, FR-016a |
| `preferences()` | — | `Preferences` | FR-001, FR-007 |
| `set_section_model(model)` | `allinone\|songformer` | `Preferences`. If the model is installed, it becomes active at once. Otherwise a download starts and the active model is unchanged. | FR-003 |
| `cancel_download()` | — | `Preferences` | FR-003 |

`preferences()` is polled every 500 ms while `download` is not idle.

## Shapes

- `TrackDetail` adds:
  - `section_model`: `allinone|songformer` (FR-005);
  - `downbeats`: `[float]` in seconds (FR-017 bar seeking).
- `Preferences`: `{active, models: [Model], download: Download|null, credits: [Credit]}`.
  - `Model`: `{id, name, authors, source_url, components: [{name, license, url}], download_bytes:
    int|null, installed: bool}`.
  - `Download`: `{model, state: checking_space|downloading|verifying|idle, done_bytes,
    total_bytes, outcome: null|cancelled|failed, error: str|null}`. It stays visible after it
    ends (`idle` plus an outcome) until the next `set_section_model`.
  - `Credit`: `{name, authors, license, url}`. Every model the app uses: `beat_this` and each
    entry of each model's `components` (FR-007, FR-008).

## UI-only behavior (no bridge method)

- **Keys**: Space plays or pauses. ←/→ move to the previous/next value in `downbeats` around the
  current position. Both work while focus is on the waveform or the player.
- **Track change**: selecting another track calls `stop()` and resets the player (spec edge case).
