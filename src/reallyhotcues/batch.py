"""Folder runs: scan, group copies, analyze, re-run rules, status changes, report (FR-001, FR-010-012)."""

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from reallyhotcues import export
from reallyhotcues.analysis import analyze_track
from reallyhotcues.audio import SUPPORTED_EXTENSIONS, decode, fingerprint
from reallyhotcues.cues.build import apply_cues, corrected
from reallyhotcues.export import serato_tags
from reallyhotcues.learning import correction_of
from reallyhotcues.model import Batch, CueChoice, Flag, Report, Status, Track
from reallyhotcues.store import Store

log = logging.getLogger(__name__)

DEFAULT_OUTPUT = "ReallyHotCues export"
KEEP_ON_RERUN = {Status.ANALYZED, Status.APPROVED, Status.DELIVERED}  # FR-012
REPORT_FLAGS = {
    Flag.VARIABLE_TEMPO,
    Flag.NO_BEAT,
    Flag.OFF_PHRASE,
}  # what FR-011 counts as "flagged"

Analyze = Callable[..., Track]


def new_batch(folder: str, output_folder: str | None = None) -> Batch:
    return Batch(folder, output_folder or str(Path(folder) / DEFAULT_OUTPUT))


def scan(folder: str, exclude: str) -> tuple[list[str], list[tuple[str, str]]]:
    """Every file under folder (recursive): supported audio, and the rest with a reason."""
    audio, skipped = [], []
    excluded = Path(exclude).resolve()
    for path in sorted(Path(folder).rglob("*")):
        if not path.is_file() or path.name.startswith(".") or excluded in path.resolve().parents:
            continue
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            audio.append(str(path))
        else:
            skipped.append((str(path), "unsupported format"))
    return audio, skipped


def existing_cues(paths: tuple[str, ...]):
    """Hot Cues already in the files; the first copy that has any wins."""
    for path in paths:
        cues = serato_tags.read_hot_cues(path)
        if cues:
            return cues
    return ()


def analyze_paths(fp: str, paths: tuple[str, ...], store: Store, analyze: Analyze) -> Track:
    # the model is read per track: a change mid-batch applies from the next track (research S5)
    return analyze(
        decode(paths[0]),
        fp,
        paths,
        existing_cues(paths),
        section_model=store.section_model(),
        rules=store.rules(),  # learning reaches a track only when it is analyzed (FR-017a)
    )


def run(
    batch: Batch, store: Store, reanalyze: bool = False, analyze: Analyze = analyze_track
) -> None:
    """Fill batch in place; meant for a worker thread. One bad file never stops the batch."""
    files, skipped = scan(batch.folder, batch.output_folder)
    batch.skipped.extend(skipped)
    batch.total, batch.done = len(files), 0

    groups: dict[str, list[str]] = {}
    for path in files:
        try:
            groups.setdefault(fingerprint(decode(path)), []).append(path)
        except Exception as e:
            log.warning("Could not decode %s", path, exc_info=True)
            batch.skipped.append((path, f"could not be decoded ({type(e).__name__})"))
        batch.done += 1

    batch.phase, batch.total, batch.done = "analyzing", len(groups), 0
    for fp, paths in groups.items():
        stored = store.load(fp)
        try:
            if stored and not reanalyze and stored.status in KEEP_ON_RERUN:
                track = replace(stored, paths=tuple(paths))
            else:
                track = analyze_paths(fp, tuple(paths), store, analyze)
            store.save(track)
            batch.tracks[fp] = track
        except Exception as e:
            log.warning("Could not analyze %s", paths[0], exc_info=True)
            batch.skipped.extend((p, f"analysis failed ({type(e).__name__}: {e})") for p in paths)
        batch.done += 1
    batch.phase = "done"


def reanalyze(
    batch: Batch,
    store: Store,
    fp: str,
    analyze: Analyze = analyze_track,
    discard_corrections: bool = False,
) -> Track:
    """Fresh analysis; the DJ's corrections stay unless discarded (data-model.md transitions)."""
    old = batch.tracks[fp]
    track = analyze_paths(fp, old.paths, store, analyze)
    if corrected(old) and not discard_corrections:
        track = replace(track, candidates=old.candidates, bar_shift=old.bar_shift)
    return _put(batch, store, track)


def reanalyze_many(batch: Batch, store: Store, fps: list[str], analyze: Analyze = analyze_track):
    """FR-004: re-analyze a selection (e.g. every track flagged variable tempo); for a worker."""
    batch.phase, batch.total, batch.done = "analyzing", len(fps), 0
    for fp in fps:
        try:
            reanalyze(batch, store, fp, analyze)
        except Exception as e:
            log.warning("Could not reanalyze %s", fp, exc_info=True)
            paths = batch.tracks[fp].paths
            batch.skipped.extend((p, f"analysis failed ({type(e).__name__}: {e})") for p in paths)
        batch.done += 1
    batch.phase = "done"


def _put(batch: Batch, store: Store, track: Track) -> Track:
    store.save(track)
    batch.tracks[track.fingerprint] = track
    return track


def edit(batch: Batch, store: Store, fp: str, fn: Callable[[Track], Track]) -> Track:
    """Apply a cues/grid edit and save at once (FR-013); an approved or delivered track goes back
    to analyzed so it must be approved, and is re-delivered, again (FR-014a)."""
    track = batch.tracks[fp]
    if track.status in (Status.PENDING, Status.SKIPPED):
        raise ValueError("This track has not been analyzed yet.")
    return _put(batch, store, replace(fn(track), status=Status.ANALYZED))


def set_status(batch: Batch, store: Store, fps: list[str], status: Status) -> None:
    """analyzed -> approved/rejected (FR-010); a decision can be changed until delivery.

    Approving a corrected track records its correction for learning; rejecting drops it, since a
    correction counts only while its track is approved (research T7)."""
    for fp in fps:
        track = batch.tracks[fp]
        if track.status in (Status.ANALYZED, Status.APPROVED, Status.REJECTED):
            _put(batch, store, replace(track, status=status))
            correction = correction_of(track, datetime.now(UTC).isoformat())
            if status is Status.APPROVED and correction:
                store.save_correction(correction)
            elif status is Status.REJECTED:
                store.delete_correction(fp)


def set_choice(batch: Batch, store: Store, fp: str, choice: CueChoice) -> Track:
    track = batch.tracks[fp]
    return _put(batch, store, apply_cues(replace(track, existing_cue_choice=choice)))


def deliver(batch: Batch, store: Store) -> None:
    tracks, outputs = export.deliver(list(batch.tracks.values()), batch.output_folder)
    for track in tracks:
        if track is not batch.tracks[track.fingerprint]:
            _put(batch, store, track)
    batch.outputs = outputs


def report(batch: Batch) -> Report:
    tracks = list(batch.tracks.values())
    return Report(
        processed=len(tracks),
        approved=sum(t.status in (Status.APPROVED, Status.DELIVERED) for t in tracks),
        rejected=sum(t.status is Status.REJECTED for t in tracks),
        flagged=sum(bool(t.flags & REPORT_FLAGS) for t in tracks),
        skipped=tuple(batch.skipped),
        duplicates=tuple((t.fingerprint, t.paths) for t in tracks if len(t.paths) > 1),
        delivery_failures=tuple(r for t in tracks for r in t.delivery if not r.ok),
        notes=tuple(r for t in tracks for r in t.delivery if r.ok and r.reason),
        outputs=tuple(batch.outputs),
    )
