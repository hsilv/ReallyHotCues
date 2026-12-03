# Contract: Export Formats

Each format has exactly one module (Constitution V). Every exporter takes approved Tracks with
their HotCues and nothing else. Round-trip tests: write, read back, compare (name, slot, time).

## 1. Serato tags (in-file) — `export/serato_tags.py`

- Tag: `Serato Markers2`, base64 payload of entries; each Hot Cue → one `CUE` entry:
  index = slot, position = round(time × 1000) ms, color = RGB, name = HotCue.name.
- Container per format: ID3 `GEOB` (MP3, AIFF, WAV), MP4 freeform atom (M4A/AAC),
  Vorbis comment (FLAC).
- Other entries already in the tag (loops, flips, beatgrid lock, existing CUEs kept by
  `skip`/`fill`) MUST be preserved byte-for-byte.
- Write procedure: research R8 (copy → write → PCM fingerprint check → atomic replace).

## 2. Rekordbox XML (import file) — `export/rekordbox_xml.py`

- One `rekordbox.xml` per delivery, in the output folder chosen by the DJ.
- `DJ_PLAYLISTS/COLLECTION/TRACK` with `Location` = `file://localhost/` + URL-encoded absolute path.
- One `POSITION_MARK` per Hot Cue: `Type="0" Num="<slot>" Name="<name>" Start="<time, 3 decimals>"
  Red Green Blue`.
- A `PLAYLISTS` node "ReallyHotCues <date>" lists the delivered tracks, so the DJ finds them.

## 3. Traktor NML (import file) — `export/traktor_nml.py`

- One `ReallyHotCues.nml` per delivery, in the output folder.
- `COLLECTION/ENTRY/LOCATION` (VOLUME, DIR in Traktor's `/:` notation, FILE).
- One `CUE_V2` per Hot Cue: `NAME="<name>" TYPE="0" START="<time × 1000, ms>" LEN="0"
  REPEATS="-1" HOTCUE="<slot>"`.

## Per-program offsets and colors

- If the SC-004 check measures a constant time offset for a program/format pair (e.g. MP3 in one
  program), the correction is a named constant inside that program's exporter, with the
  measurement noted in a comment. None is assumed upfront.
- Programs with a fixed cue palette show the nearest palette color; the exporter maps to the
  nearest palette entry only if the program rejects arbitrary RGB.
