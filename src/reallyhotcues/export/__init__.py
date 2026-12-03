"""Program formats; the only package that knows any DJ program (Constitution V)."""

from dataclasses import replace
from pathlib import Path

from reallyhotcues.export import rekordbox_xml, serato_tags, traktor_nml
from reallyhotcues.model import CueChoice, DeliveryResult, Status, Target, Track

# FR-008c: what importing may do to cues set inside the program. T005 measures the exact behavior;
# until then the warning states the risk without claiming more.
IMPORT_WARNINGS = {
    Target.REKORDBOX_XML: "Importing this file may replace Hot Cues you already set for these "
    "tracks inside Rekordbox (and VirtualDJ or djay Pro if they read it).",
    Target.TRAKTOR_NML: "Importing this file may replace Hot Cues you already set for these "
    "tracks inside Traktor.",
}

SKIP_REASON = "has existing Hot Cues and the choice is Skip"


def deliver(tracks: list[Track], out_folder: str) -> tuple[list[Track], list[tuple[str, str]]]:
    """Deliver approved tracks to all three formats (FR-007).

    Returns every track (delivered ones updated) and the import files with their FR-008c warning.
    A track moves to `delivered` only when every target succeeded for every path.
    """
    approved = [t for t in tracks if t.status is Status.APPROVED]
    to_write = [t for t in approved if t.effective_choice is not CueChoice.SKIP and t.candidates]
    Path(out_folder).mkdir(parents=True, exist_ok=True)
    outputs = []
    if to_write:
        outputs = [
            (rekordbox_xml.write(to_write, out_folder), IMPORT_WARNINGS[Target.REKORDBOX_XML]),
            (traktor_nml.write(to_write, out_folder), IMPORT_WARNINGS[Target.TRAKTOR_NML]),
        ]
    updated = {}
    for track in approved:
        if track not in to_write:
            reason = (
                SKIP_REASON if track.effective_choice is CueChoice.SKIP else "no cues to deliver"
            )
            results = tuple(
                DeliveryResult(t, p, False, reason) for p in track.paths for t in Target
            )
        else:
            results = tuple(
                r
                for p in track.paths
                for r in (
                    serato_tags.deliver(track, p),
                    DeliveryResult(Target.REKORDBOX_XML, p, True),
                    DeliveryResult(Target.TRAKTOR_NML, p, True),
                )
            )
        status = Status.DELIVERED if all(r.ok for r in results) else Status.APPROVED
        updated[track.fingerprint] = replace(track, delivery=results, status=status)
    return [updated.get(t.fingerprint, t) for t in tracks], outputs
