"""UI <-> core bridge (contracts/ui-bridge.md). No method raises into the UI."""

import functools
import logging
import threading
import uuid
from dataclasses import asdict, replace

import webview

from reallyhotcues import batch as batches
from reallyhotcues import models_download
from reallyhotcues.analysis.sections import SECTION_MODELS
from reallyhotcues.audio import peaks
from reallyhotcues.cues import build
from reallyhotcues.cues.build import bar_number, corrected, downbeats, phrase_starts, slot_of
from reallyhotcues.cues.colors import hex_color
from reallyhotcues.device import pick_device
from reallyhotcues.model import (
    MAX_CANDIDATES,
    MAX_MEMORY,
    Batch,
    CueCandidate,
    CueChoice,
    HotCue,
    Label,
    Report,
    Rules,
    SectionModel,
    Status,
    Track,
)
from reallyhotcues.playback import Player
from reallyhotcues.store import Store

log = logging.getLogger(__name__)
DETAIL_RATE = 100  # detail waveform peaks per second (research T8)


def ui_safe(method):
    """Turn any exception into {"error": "..."} so the UI never sees a raise."""

    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except Exception as e:
            log.exception("Bridge call %s failed", method.__name__)
            return {"error": str(e) or type(e).__name__}

    return wrapper


def cue_json(cue: HotCue, track: Track) -> dict:
    return {
        "slot": cue.slot,
        "label": cue.label,
        "name": cue.name,
        "time": round(cue.time, 3),
        "bar": bar_number(cue, downbeats(track)),
        "color": hex_color(cue.color),
    }


def candidate_json(c: CueCandidate, track: Track) -> dict:
    """contracts/ui-bridge.md Candidate."""
    return {
        "label": c.label,
        "name": c.name,
        "time": round(c.time, 3),
        "bar": bar_number(c, downbeats(track)),
        "color": hex_color(c.color),
        "hot": c.hot,
        "memory": c.memory,
        "slot": slot_of(c, track),
    }


# the one model the app always uses, next to the section models (FR-007)
BEAT_THIS_CREDIT = {
    "name": "beat_this",
    "authors": "Francesco Foscarin, Jan Schlüter, Gerhard Widmer (JKU Linz)",
    "license": "MIT",
    "url": "https://github.com/CPJKU/beat_this",
}


def credits_json() -> list[dict]:
    return [BEAT_THIS_CREDIT] + [
        {"name": c.name, "authors": m.authors, "license": c.license, "url": c.url}
        for m in SECTION_MODELS.values()
        for c in m.components
    ]


def summary_json(track: Track) -> dict:
    return {
        "fingerprint": track.fingerprint,
        "paths": list(track.paths),
        "status": track.status,
        "flags": sorted(track.flags),
    }


def _times(times) -> list[float]:
    return [round(t, 3) for t in times]


def detail_json(track: Track, can_undo: bool = False) -> dict:
    """contracts/ui-bridge.md TrackDetail."""
    bars = downbeats(track)
    return summary_json(track) | {
        "duration": round(track.duration, 3),
        "median_bpm": track.beat_map.median_bpm if track.beat_map else None,
        "choice": track.effective_choice,
        "candidates": [candidate_json(c, track) for c in track.candidates],
        "existing_cues": [cue_json(c, track) for c in track.existing_hot_cues],
        "replaced_cues": [cue_json(c, track) for c in track.replaced_cues],
        "section_model": track.section_model,
        "corrected": corrected(track),
        "bar_shift": track.bar_shift,
        "beats": _times(track.beat_map.beats) if track.beat_map else [],
        "downbeats": _times(bars),
        "phrase_starts": _times(phrase_starts(bars, list(track.raw_segments))),
        "limits": {"hot": track.hot_limit, "memory": MAX_MEMORY, "candidates": MAX_CANDIDATES},
        "can_undo": can_undo,
        "labels": [label.value for label in Label],  # for the add and relabel menus
    }


def report_json(report: Report) -> dict:
    return {
        "processed": report.processed,
        "approved": report.approved,
        "rejected": report.rejected,
        "flagged": report.flagged,
        "skipped": [{"path": p, "reason": r} for p, r in report.skipped],
        "duplicates": [{"fingerprint": f, "paths": list(p)} for f, p in report.duplicates],
        "delivery_failures": [
            {"path": r.path, "target": r.target, "reason": r.reason}
            for r in report.delivery_failures
        ],
        "notes": [{"path": r.path, "target": r.target, "note": r.reason} for r in report.notes],
        "outputs": [{"path": p, "warning": w} for p, w in report.outputs],
    }


def learning_json(rules: Rules) -> dict:
    """contracts/ui-bridge.md Learning."""
    return {
        "corrections_used": rules.corrections_used,
        "rules": {
            "phrase_bars": rules.phrase_bars,
            "renames": [
                {"label": label, "prev": prev, "next": nxt, "to": to}
                for (label, prev, nxt), to in rules.renames.items()
            ],
            "offsets": [{"label": label, "bars": bars} for label, bars in rules.offsets.items()],
        },
    }


class Bridge:
    def __init__(self, store: Store | None = None, player: Player | None = None):
        self._store = store or Store()
        self._player = player or Player()
        self._batches: dict[str, Batch] = {}
        self._current: Batch | None = None
        self._playing: str | None = None  # fingerprint of the track loaded in the player
        self._downloads = models_download.Downloads(self._store)
        # shortcut: undo history is per session; persist it if the DJ asks
        self._undo: dict[str, list[tuple]] = {}

    def _batch_of(self, fingerprint: str) -> Batch:
        for b in reversed(self._batches.values()):
            if fingerprint in b.tracks:
                return b
        raise KeyError("This track is not in the current session; run its folder again.")

    def _pick_folder(self) -> dict:
        result = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER)
        return {"folder": result[0] if result else None}

    @ui_safe
    def device(self) -> dict:
        return {"device": pick_device()}

    @ui_safe
    def choose_folder(self) -> dict:
        return self._pick_folder()

    @ui_safe
    def choose_output_folder(self) -> dict:
        return self._pick_folder()

    @ui_safe
    def start_batch(self, folder: str, reanalyze: bool = False) -> dict:
        batch_id = uuid.uuid4().hex
        batch = batches.new_batch(folder)
        self._batches[batch_id] = self._current = batch
        threading.Thread(
            target=batches.run, args=(batch, self._store, reanalyze), daemon=True, name="batch"
        ).start()
        return {"batch_id": batch_id, "output_folder": batch.output_folder}

    @ui_safe
    def batch_status(self, batch_id: str) -> dict:
        batch = self._batches[batch_id]
        return {
            "phase": batch.phase,
            "done": batch.done,
            "total": batch.total,
            "tracks": [summary_json(t) for t in list(batch.tracks.values())],
            "skipped": [{"path": p, "reason": r} for p, r in list(batch.skipped)],
        }

    def _detail(self, track: Track) -> dict:
        return detail_json(track, bool(self._undo.get(track.fingerprint)))

    @ui_safe
    def track(self, fingerprint: str) -> dict:
        return self._detail(self._batch_of(fingerprint).tracks[fingerprint])

    @ui_safe
    def reanalyze_track(self, fingerprint: str, discard_corrections: bool = False) -> dict:
        batch = self._batch_of(fingerprint)
        self._undo.pop(fingerprint, None)
        track = batches.reanalyze(
            batch, self._store, fingerprint, discard_corrections=discard_corrections
        )
        return self._detail(track)

    # --- editing (contracts/ui-bridge.md "New: editing") ---------------------------------------

    def _edit(self, fingerprint: str, fn) -> dict:
        batch = self._batch_of(fingerprint)
        before = batch.tracks[fingerprint]
        track = batches.edit(batch, self._store, fingerprint, fn)
        self._undo.setdefault(fingerprint, []).append((before.candidates, before.bar_shift))
        return self._detail(track)

    @ui_safe
    def move_cue(self, fingerprint: str, time: float, to_time: float) -> dict:
        return self._edit(fingerprint, lambda t: build.move(t, float(time), float(to_time)))

    @ui_safe
    def add_cue(self, fingerprint: str, time: float, label: str) -> dict:
        return self._edit(fingerprint, lambda t: build.add(t, float(time), label))

    @ui_safe
    def delete_cue(self, fingerprint: str, time: float) -> dict:
        return self._edit(fingerprint, lambda t: build.delete(t, float(time)))

    @ui_safe
    def relabel_cue(self, fingerprint: str, time: float, label: str) -> dict:
        return self._edit(fingerprint, lambda t: build.relabel(t, float(time), label))

    @ui_safe
    def mark_cue(self, fingerprint: str, time: float, hot: bool, memory: bool) -> dict:
        return self._edit(
            fingerprint, lambda t: build.mark(t, float(time), bool(hot), bool(memory))
        )

    @ui_safe
    def shift_bar(self, fingerprint: str, beats: int) -> dict:
        return self._edit(fingerprint, lambda t: build.shift_bar(t, int(beats)))

    @ui_safe
    def reset_cues(self, fingerprint: str) -> dict:
        return self._edit(fingerprint, build.reset)

    @ui_safe
    def undo(self, fingerprint: str) -> dict:
        stack = self._undo.get(fingerprint)
        if not stack:
            raise ValueError("Nothing to undo")
        candidates, bar_shift = stack.pop()
        batch = self._batch_of(fingerprint)
        restore = lambda t: replace(t, candidates=candidates, bar_shift=bar_shift)
        return self._detail(batches.edit(batch, self._store, fingerprint, restore))

    @ui_safe
    def reanalyze_tracks(self, fingerprints: list[str]) -> dict:
        """FR-004: progress through batch_status of the current batch."""
        batch = self._current
        fps = [fp for fp in fingerprints if batch and fp in batch.tracks]
        batch.phase = "analyzing"  # before the thread starts, so the first poll sees it
        threading.Thread(
            target=batches.reanalyze_many, args=(batch, self._store, fps), daemon=True
        ).start()
        return {}

    @ui_safe
    def play(self, fingerprint: str, time: float) -> dict:
        """The single player (FR-015): cue buttons, waveform and markers all start it here."""
        track = self._batch_of(fingerprint).tracks[fingerprint]
        self._player.play(track.paths[0], float(time))
        self._playing = fingerprint
        return {}

    @ui_safe
    def stop(self) -> dict:
        return {"position": self._player.stop()}

    @ui_safe
    def player_state(self) -> dict:
        state = self._player.state()
        return {
            "fingerprint": self._playing,
            "playing": state["playing"],
            "position": round(state["position"], 3),
        }

    @ui_safe
    def waveform(self, fingerprint: str) -> dict:
        track = self._batch_of(fingerprint).tracks[fingerprint]
        if track.status is Status.PENDING:
            raise ValueError("The waveform is shown once the track is analyzed.")
        decoded = self._player.decoded(track.paths[0])
        return {
            "duration": round(decoded.duration, 3),
            "peaks": [round(p, 4) for p in peaks(decoded)],
            "detail": [
                round(p, 3) for p in peaks(decoded, max(1, round(decoded.duration * DETAIL_RATE)))
            ],
            "detail_rate": DETAIL_RATE,
        }

    def _preferences(self) -> dict:
        download = self._downloads.state()
        return {
            "active": self._store.section_model(),
            "models": [
                {
                    "id": m.id,
                    "name": m.name,
                    "authors": m.authors,
                    "source_url": m.source_url,
                    "components": [asdict(c) for c in m.components],
                    "download_bytes": m.download_bytes,
                    "installed": self._downloads.installed(m.id),
                }
                for m in SECTION_MODELS.values()
            ],
            "download": asdict(download) if download else None,
            "credits": credits_json(),
        }

    @ui_safe
    def preferences(self) -> dict:
        return self._preferences()

    @ui_safe
    def set_section_model(self, model: str) -> dict:
        chosen = SectionModel(model)
        state = self._downloads.state()
        if state and state.state != "idle" and state.model is not chosen:
            self._downloads.cancel()  # else a late success would override this newer choice
        if self._downloads.installed(chosen):
            self._store.set_setting("section_model", chosen)
        elif not (state and state.state != "idle" and state.model is chosen):
            self._downloads.start(chosen)  # active only after a verified download (FR-003)
        return self._preferences()

    @ui_safe
    def learning(self) -> dict:
        return learning_json(self._store.rules())

    @ui_safe
    def reset_learning(self) -> dict:
        self._store.delete_corrections()
        return learning_json(self._store.rules())

    @ui_safe
    def cancel_download(self) -> dict:
        self._downloads.cancel()
        return self._preferences()

    @ui_safe
    def set_existing_cue_choice(self, fingerprint: str, choice: str) -> dict:
        batch = self._batch_of(fingerprint)
        self._undo.pop(fingerprint, None)  # the choice rebuilds the candidates
        return self._detail(batches.set_choice(batch, self._store, fingerprint, CueChoice(choice)))

    @ui_safe
    def approve(self, fingerprints: list[str]) -> dict:
        for fp in fingerprints:
            batches.set_status(self._batch_of(fp), self._store, [fp], Status.APPROVED)
        return {}

    @ui_safe
    def reject(self, fingerprints: list[str]) -> dict:
        for fp in fingerprints:
            batches.set_status(self._batch_of(fp), self._store, [fp], Status.REJECTED)
        return {}

    @ui_safe
    def deliver(self, batch_id: str, out_folder: str | None = None) -> dict:
        batch = self._batches[batch_id]
        if out_folder:
            batch.output_folder = out_folder
        batches.deliver(batch, self._store)
        return report_json(batches.report(batch)) | {"output_folder": batch.output_folder}
