"""Track state in one SQLite file, keyed by PCM fingerprint (research R10)."""

import json
import sqlite3
import threading
from dataclasses import asdict
from pathlib import Path

import platformdirs

from reallyhotcues.learning import Correction, learn
from reallyhotcues.model import (
    BeatMap,
    CueCandidate,
    CueChoice,
    DeliveryResult,
    Flag,
    HotCue,
    Label,
    RawSegment,
    Rules,
    Section,
    SectionModel,
    Status,
    Target,
    TempoProfile,
    Track,
)


def default_path() -> Path:
    folder = Path(platformdirs.user_data_dir("ReallyHotCues", appauthor=False))
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "state.sqlite3"


def _cue(d: dict) -> HotCue:
    return HotCue(
        d["slot"],
        Label(d["label"]) if d["label"] else None,
        d["time"],
        d["name"],
        tuple(d["color"]),
    )


def _candidate(d: dict) -> CueCandidate:
    return CueCandidate(
        Label(d["label"]), d["time"], d["name"], tuple(d["color"]), d["hot"], d["memory"]
    )


def _candidates(d: dict, key: str) -> tuple[CueCandidate, ...]:
    """Rows from before feature 003 hold hot_cues: they load as hot candidates (research T9)."""
    if key in d:
        return tuple(_candidate(c) for c in d[key])
    return tuple(
        CueCandidate(Label(c["label"]), c["time"], c["name"], tuple(c["color"]), True, False)
        for c in d.get("hot_cues", ())
    )


def _beat_map(bm: dict) -> BeatMap:
    return BeatMap(tuple(bm["beats"]), tuple(bm["downbeats"]), bm["median_bpm"])


def _correction(d: dict) -> Correction:
    return Correction(
        d["fingerprint"],
        tuple(RawSegment(**r) for r in d["raw_segments"]),
        _beat_map(d["beat_map"]),
        d["bar_shift"],
        tuple(_candidate(c) for c in d["analyzed"]),
        tuple(_candidate(c) for c in d["final"]),
        d["approved_at"],
    )


def to_json(track: Track) -> str:
    data = asdict(track)
    data["flags"] = sorted(track.flags)
    return json.dumps(data)


def from_json(text: str) -> Track:
    d = json.loads(text)
    bm = d["beat_map"]
    return Track(
        fingerprint=d["fingerprint"],
        paths=tuple(d["paths"]),
        duration=d["duration"],
        status=Status(d["status"]),
        tempo_profile=TempoProfile(d["tempo_profile"]) if d["tempo_profile"] else None,
        first_sound=d["first_sound"],
        existing_hot_cues=tuple(_cue(c) for c in d["existing_hot_cues"]),
        existing_cue_choice=CueChoice(d["existing_cue_choice"])
        if d["existing_cue_choice"]
        else None,
        flags=frozenset(Flag(f) for f in d["flags"]),
        beat_map=_beat_map(bm) if bm else None,
        sections=tuple(
            Section(Label(s["label"]), s["start"], s["end"], s["occurrence"]) for s in d["sections"]
        ),
        candidates=_candidates(d, "candidates"),
        analyzed_candidates=_candidates(d, "analyzed_candidates"),
        replaced_cues=tuple(_cue(c) for c in d["replaced_cues"]),
        delivery=tuple(
            DeliveryResult(Target(r["target"]), r["path"], r["ok"], r["reason"])
            for r in d["delivery"]
        ),
        # rows saved before model choice existed (no key) were all produced by All-In-One
        section_model=SectionModel(d.get("section_model", SectionModel.ALL_IN_ONE))
        if d.get("section_model", SectionModel.ALL_IN_ONE)
        else None,
        peaks=tuple(d.get("peaks", ())),
        bar_shift=d.get("bar_shift", 0),
        raw_segments=tuple(RawSegment(**r) for r in d.get("raw_segments", ())),
    )


class Store:
    def __init__(self, path: Path | str | None = None):
        self._db = sqlite3.connect(str(path or default_path()), check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS tracks (fingerprint TEXT PRIMARY KEY, data TEXT NOT NULL)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        self._db.execute(  # research T7: the DJ's approved corrections, one row per track
            "CREATE TABLE IF NOT EXISTS corrections (fingerprint TEXT PRIMARY KEY, data TEXT NOT NULL)"
        )
        self._db.commit()
        self._lock = threading.Lock()  # the batch worker and the UI thread share one connection
        self._rules: Rules | None = None  # learned from corrections; dropped on every write

    def save(self, track: Track) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO tracks VALUES (?, ?)", (track.fingerprint, to_json(track))
            )

    def load(self, fingerprint: str) -> Track | None:
        with self._lock:
            row = self._db.execute(
                "SELECT data FROM tracks WHERE fingerprint = ?", (fingerprint,)
            ).fetchone()
        return from_json(row[0]) if row else None

    def setting(self, key: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set_setting(self, key: str, value: str) -> None:
        with self._lock, self._db:
            self._db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))

    def section_model(self) -> SectionModel:
        """The active model (data-model.md Settings.section_model); All-In-One by default (FR-002)."""
        return SectionModel(self.setting("section_model") or SectionModel.ALL_IN_ONE)

    def save_correction(self, correction: Correction) -> None:
        """A re-approval replaces the track's earlier correction."""
        with self._lock, self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO corrections VALUES (?, ?)",
                (correction.fingerprint, json.dumps(asdict(correction))),
            )
            self._rules = None

    def delete_correction(self, fingerprint: str) -> None:
        with self._lock, self._db:
            self._db.execute("DELETE FROM corrections WHERE fingerprint = ?", (fingerprint,))
            self._rules = None

    def delete_corrections(self) -> None:
        """Reset learning (FR-021)."""
        with self._lock, self._db:
            self._db.execute("DELETE FROM corrections")
            self._rules = None

    def corrections(self) -> list[Correction]:
        with self._lock:
            rows = self._db.execute("SELECT data FROM corrections").fetchall()
        return [_correction(json.loads(r[0])) for r in rows]

    def rules(self) -> Rules:
        """The learned rules, recomputed after a write to corrections (research T7)."""
        if self._rules is None:
            # shortcut: leave-one-out is O(n²) replays, about 7 s at 100 corrections; keep the
            # rules across restarts or sample the gate once libraries pass a few hundred
            self._rules = learn(self.corrections())
        return self._rules
