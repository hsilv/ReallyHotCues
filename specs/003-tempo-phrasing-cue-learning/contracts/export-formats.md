# Contract: Export Formats (changes in feature 003)

Base: [feature 001 export-formats.md](../../001-auto-structure-hotcues/contracts/export-formats.md).
What gets delivered:
- **Hot Cues**: `final_cues(track)`. These are the existing Hot Cues kept under Fill plus the
  `hot` candidates in chronological slots. This is the same function as before, with a new
  source.
- **Memory Cues**: `memory_cues(track)`, the `memory` candidates in time order, at most 10.

A candidate marked both `hot` and `memory` is written once as each kind.

## §1 Serato Markers2 (in the file)

- Hot Cues: unchanged encoding.
- **Re-delivery** (research T6): `write_cues` first removes the `CUE` entries in the slots
  ReallyHotCues owns. Under Fill, those are the slots without an existing Hot Cue; otherwise, all
  slots. Every other entry stays byte-for-byte.
- **Memory Cues**: not written. Serato has no Memory Cue concept. When `memory_cues(track)` is
  non-empty, the Serato `DeliveryResult` is `ok=True` with
  `reason="Memory Cues are not supported by Serato and were left out"`.

## §2 rekordbox.xml

- Hot Cue: `POSITION_MARK Name Type="0" Start Num="<slot 0..7>" Red Green Blue` (unchanged).
- **Memory Cue**: `POSITION_MARK Name Type="0" Start Num="-1" Red Green Blue`.
- VERIFY on a real Rekordbox 6/7 import (feature 001 program matrix):
  - Memory Cues appear in the memory list;
  - their colors are kept or, if not, ignored without error.

## §3 Traktor .nml

- Hot Cue: `CUE_V2 NAME DISPL_ORDER="0" TYPE="0" START LEN="0.000" REPEATS="-1" HOTCUE="<slot>"`
  (unchanged).
- **Memory Cue**: the same element with `HOTCUE="-1"`.
- VERIFY on a real Traktor import: the cue is listed as a stored cue point.

## Not delivered

- Candidates marked neither `hot` nor `memory`.
- The beat grid and the bar-1 shift as grid data. The programs keep their own grid, and only the
  cue times reflect the shift (research T5).
