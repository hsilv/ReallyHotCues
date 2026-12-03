"""Serato Markers2 in the audio file itself (contracts/export-formats.md §1, research R8).

Layout of the tag value: b"\\x01\\x01" + base64(payload) split in 72-char lines, NUL-padded to at least
470 bytes. payload = b"\\x01\\x01" + entries + b"\\x00"; entry = name NUL + u32 length + data.
MP4 and FLAC hold base64(GEOB_HEADER + value) instead of an ID3 GEOB frame.
"""

import base64
import os
import shutil
import struct
from pathlib import Path

import mutagen
from mutagen.flac import FLAC
from mutagen.id3 import GEOB, ID3, ID3NoHeaderError
from mutagen.mp4 import MP4, MP4FreeForm

from reallyhotcues.audio import decode, fingerprint
from reallyhotcues.cues.build import final_cues, kept_cues, memory_cues
from reallyhotcues.model import MAX_HOT, DeliveryResult, HotCue, Target, Track

GEOB_DESC = "Serato Markers2"
GEOB_HEADER = b"application/octet-stream\x00\x00Serato Markers2\x00"
MP4_KEY = "----:com.serato.dj:markersv2"
FLAC_KEY = "serato_markers_v2"
MEMORY_NOTE = "Memory Cues are not supported by Serato and were left out"  # FR-009c
ID3_EXTENSIONS = {".mp3", ".wav", ".aiff", ".aif"}

Entry = tuple[str, bytes]


# --- value <-> entries ------------------------------------------------------------------------


def _b64decode(data: bytes) -> bytes:
    data = b"".join(data.split())
    if len(data) % 4 == 1:  # Serato sometimes leaves one stray char; drop it
        data = data[:-1]
    return base64.b64decode(data + b"=" * (-len(data) % 4))


def parse_value(value: bytes) -> list[Entry]:
    if value[:2] != b"\x01\x01":
        raise ValueError("unknown Serato Markers2 version")
    end = value.find(b"\x00", 2)
    payload = _b64decode(value[2 : end if end != -1 else None])
    if payload[:2] != b"\x01\x01":
        raise ValueError("unknown Serato Markers2 payload version")
    entries, pos = [], 2
    while pos < len(payload):
        nul = payload.find(b"\x00", pos)
        if nul == -1 or nul == pos:
            break
        name = payload[pos:nul].decode("ascii")
        (length,) = struct.unpack(">I", payload[nul + 1 : nul + 5])
        data = payload[nul + 5 : nul + 5 + length]
        entries.append((name, data))
        pos = nul + 5 + length
    return entries


def dump_value(entries: list[Entry]) -> bytes:
    payload = (
        b"\x01\x01"
        + b"".join(
            name.encode("ascii") + b"\x00" + struct.pack(">I", len(data)) + data
            for name, data in entries
        )
        + b"\x00"
    )
    encoded = base64.b64encode(payload).rstrip(b"=")
    lines = b"\n".join(encoded[i : i + 72] for i in range(0, len(encoded), 72))
    return (b"\x01\x01" + lines + b"\x00").ljust(470, b"\x00")


def encode_cue(cue: HotCue) -> Entry:
    data = (
        b"\x00"
        + struct.pack(">BI", cue.slot, round(cue.time * 1000))
        + b"\x00"
        + bytes(cue.color)
        + b"\x00\x00"
        + cue.name.encode("utf-8")
        + b"\x00"
    )
    return ("CUE", data)


def decode_cue(data: bytes) -> HotCue | None:
    index, position = struct.unpack(">BI", data[1:6])
    if index >= MAX_HOT:
        return None
    color = tuple(data[7:10])
    name = data[12:].split(b"\x00", 1)[0].decode("utf-8", "replace")
    return HotCue(index, None, position / 1000, name, color)


# --- containers -------------------------------------------------------------------------------


def _read_value(path: Path) -> bytes | None:
    ext = path.suffix.lower()
    if ext in ID3_EXTENSIONS:
        tags = _id3(path)
        frame = tags.get(f"GEOB:{GEOB_DESC}") if tags is not None else None
        return frame.data if frame else None
    if ext == ".m4a":
        values = (MP4(path).tags or {}).get(MP4_KEY)
        return _unwrap(bytes(values[0])) if values else None
    if ext == ".flac":
        values = FLAC(path).get(FLAC_KEY)
        return _unwrap(values[0].encode("ascii")) if values else None
    return None


def _unwrap(b64: bytes) -> bytes:
    raw = _b64decode(b64)
    if not raw.startswith(GEOB_HEADER):
        raise ValueError("unexpected Serato envelope")
    return raw[len(GEOB_HEADER) :]


def _wrap(value: bytes) -> str:
    encoded = base64.b64encode(GEOB_HEADER + value).decode("ascii")
    return "\n".join(encoded[i : i + 72] for i in range(0, len(encoded), 72))


def _id3(path: Path) -> ID3 | None:
    if path.suffix.lower() == ".mp3":
        try:
            return ID3(path)
        except ID3NoHeaderError:
            return None
    return mutagen.File(path).tags


def _write_value(path: Path, value: bytes) -> None:
    ext = path.suffix.lower()
    if ext == ".mp3":
        tags = _id3(path) or ID3()
        tags.setall(
            f"GEOB:{GEOB_DESC}", [GEOB(0, "application/octet-stream", "", GEOB_DESC, value)]
        )
        tags.save(path)
    elif ext in ID3_EXTENSIONS:
        audio = mutagen.File(path)
        if audio.tags is None:
            audio.add_tags()
        audio.tags.setall(
            f"GEOB:{GEOB_DESC}", [GEOB(0, "application/octet-stream", "", GEOB_DESC, value)]
        )
        audio.save()
    elif ext == ".m4a":
        audio = MP4(path)
        if audio.tags is None:
            audio.add_tags()
        audio.tags[MP4_KEY] = [MP4FreeForm(_wrap(value).encode("ascii"))]
        audio.save()
    elif ext == ".flac":
        audio = FLAC(path)
        audio[FLAC_KEY] = _wrap(value)
        audio.save()
    else:
        raise ValueError(f"{ext} files have no tag container Serato reads")


# --- public -----------------------------------------------------------------------------------


def read_entries(path: str) -> list[Entry]:
    value = _read_value(Path(path))
    return parse_value(value) if value else []


def read_hot_cues(path: str) -> tuple[HotCue, ...]:
    """Hot Cues already in the file (FR-008b); the only place v0 can see existing cues (FR-008c)."""
    cues = (decode_cue(data) for name, data in read_entries(path) if name == "CUE")
    return tuple(sorted((c for c in cues if c), key=lambda c: c.slot))


def write_cues(
    path: str, new_cues: tuple[HotCue, ...], keep_slots: frozenset[int] = frozenset()
) -> None:
    """Replace the CUE entries outside keep_slots with ours, so a re-delivery never duplicates
    (research T6); every other entry, and the kept CUEs, stays byte-for-byte."""

    def kept(entry: Entry) -> bool:
        return entry[0] != "CUE" or entry[1][1] in keep_slots  # byte 1 is the slot

    entries = [e for e in read_entries(path) if kept(e)]
    entries += [encode_cue(c) for c in new_cues]
    _write_value(Path(path), dump_value(entries))


def deliver(track: Track, path: str) -> DeliveryResult:
    """Atomic, verified write (R8): copy, tag the copy, prove the audio is unchanged, replace."""

    def fail(reason: str) -> DeliveryResult:
        return DeliveryResult(Target.SERATO_TAGS, path, False, reason)

    if Path(path).suffix.lower() not in ID3_EXTENSIONS | {".m4a", ".flac"}:
        return fail("this format has no tag container that Serato reads")
    if not os.access(path, os.W_OK):
        return fail("read-only file")
    src = Path(path)
    tmp = src.with_name(f".{src.stem}.reallyhotcues-tmp{src.suffix}")  # same folder: atomic replace
    try:
        before = fingerprint(decode(path))
        shutil.copy2(path, tmp)
        write_cues(
            str(tmp),
            tuple(c for c in final_cues(track) if c.label is not None),  # ours, not kept ones
            frozenset(c.slot for c in kept_cues(track)),
        )
        if fingerprint(decode(str(tmp))) != before:
            raise RuntimeError("audio content changed while writing tags; file left untouched")
        os.replace(tmp, path)
    except Exception as e:  # noqa: BLE001 - any failure: the original is untouched (FR-008a)
        tmp.unlink(missing_ok=True)
        return fail(str(e) or type(e).__name__)
    note = MEMORY_NOTE if memory_cues(track) else None
    return DeliveryResult(Target.SERATO_TAGS, path, True, note)
