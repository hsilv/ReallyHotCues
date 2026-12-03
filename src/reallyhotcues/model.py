"""Program-agnostic entities from data-model.md. Times are seconds from the first decoded sample."""

from dataclasses import dataclass, field
from enum import StrEnum


class Status(StrEnum):
    PENDING = "pending"
    ANALYZED = "analyzed"
    APPROVED = "approved"
    REJECTED = "rejected"
    DELIVERED = "delivered"
    SKIPPED = "skipped"


class Label(StrEnum):
    INTRO = "Intro"
    VERSE = "Verse"
    PRE_CHORUS = "Pre-Chorus"
    CHORUS = "Chorus"
    POST_CHORUS = "Post-Chorus"
    DROP = "Drop"
    BREAKDOWN = "Breakdown"
    BRIDGE = "Bridge"
    OUTRO = "Outro"
    FIRST_SOUND = "First Sound"  # HotCue only, never a Section (FR-004)


class SectionModel(StrEnum):
    ALL_IN_ONE = "allinone"
    SONGFORMER = "songformer"


class TempoProfile(StrEnum):
    CONSTANT = "constant"
    VARIABLE = "variable"
    NO_BEAT = "no_beat"


class Flag(StrEnum):
    VARIABLE_TEMPO = "variable_tempo"
    NO_BEAT = "no_beat"
    PARTIALLY_FILLED = "partially_filled"
    HAS_EXISTING_CUES = "has_existing_cues"
    OFF_PHRASE = "off_phrase"  # a boundary moved more than one bar to reach a phrase start


class CueChoice(StrEnum):
    SKIP = "skip"
    FILL = "fill"
    REDO = "redo"


class Target(StrEnum):
    SERATO_TAGS = "serato_tags"
    REKORDBOX_XML = "rekordbox_xml"
    TRAKTOR_NML = "traktor_nml"


MAX_HOT = 8  # Hot Cue slots
MAX_MEMORY = 10  # Memory Cues (Rekordbox's limit, the lowest of the programs that have them)
MAX_CANDIDATES = 16

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class HotCue:
    slot: int
    label: Label | None  # None for a cue already in the file (not ours, FR-008b)
    time: float
    name: str
    color: RGB

    def __post_init__(self):
        if not 0 <= self.slot < MAX_HOT:
            raise ValueError(f"slot {self.slot} outside 0-{MAX_HOT - 1}")


@dataclass(frozen=True)
class CueCandidate:
    """One of our cues (data-model.md): delivered as a Hot Cue, a Memory Cue, both or neither."""

    label: Label
    time: float
    name: str
    color: RGB
    hot: bool = False
    memory: bool = False


@dataclass(frozen=True)
class BeatMap:
    beats: tuple[float, ...]
    downbeats: tuple[float, ...]
    median_bpm: float

    def __post_init__(self):
        if any(b >= a for b, a in zip(self.beats, self.beats[1:])):
            raise ValueError("beats must be strictly increasing")
        if not set(self.downbeats) <= set(self.beats):
            raise ValueError("downbeats must be a subset of beats")


@dataclass(frozen=True)
class RawSegment:
    """A section as the model reports it, before quantization (label: model or spec label)."""

    start: float
    end: float
    label: str


@dataclass(frozen=True)
class Section:
    label: Label
    start: float
    end: float
    occurrence: int

    def __post_init__(self):
        if self.end <= self.start:
            raise ValueError(f"section end {self.end} must be after start {self.start}")


@dataclass(frozen=True)
class DeliveryResult:
    target: Target
    path: str  # the track file this result is about
    ok: bool
    reason: str | None = None

    def __post_init__(self):
        if not self.ok and not self.reason:
            raise ValueError("a failed delivery needs a reason")


@dataclass(frozen=True)
class Track:
    fingerprint: str
    paths: tuple[str, ...]
    duration: float
    status: Status = Status.PENDING
    tempo_profile: TempoProfile | None = None
    first_sound: float | None = None  # start of the first audible 10 ms frame (FR-004)
    existing_hot_cues: tuple[HotCue, ...] = ()
    existing_cue_choice: CueChoice | None = None
    flags: frozenset[Flag] = frozenset()
    beat_map: BeatMap | None = None
    sections: tuple[Section, ...] = ()
    candidates: tuple[CueCandidate, ...] = ()  # current, editable (FR-009, FR-011)
    analyzed_candidates: tuple[CueCandidate, ...] = ()  # analysis output: reset, comparison
    replaced_cues: tuple[HotCue, ...] = ()  # non-empty only under Redo (FR-008b)
    delivery: tuple[DeliveryResult, ...] = ()
    section_model: SectionModel | None = None  # set by analyze_track, the only producer (FR-005)
    peaks: tuple[float, ...] = ()  # waveform overview, computed at analysis (research S7, SC-003)
    bar_shift: int = 0  # the DJ's bar-1 shift in beats (FR-012a)
    raw_segments: tuple[RawSegment, ...] = ()  # mapped, before quantization: learning's input

    def __post_init__(self):
        if not self.paths:
            raise ValueError("a track needs at least one path")
        check_candidates(self.candidates, self.hot_limit)

    @property
    def hot_limit(self) -> int:
        """Hot Cue slots ours to fill: under Fill, existing Hot Cues keep theirs (FR-009a)."""
        kept = self.existing_hot_cues if self.effective_choice is CueChoice.FILL else ()
        return MAX_HOT - len({c.slot for c in kept})

    @property
    def effective_choice(self) -> CueChoice | None:
        """The FR-008b choice in force: None when the file had no cues, Skip when undecided."""
        if not self.existing_hot_cues:
            return None
        return self.existing_cue_choice or CueChoice.SKIP


def check_candidates(candidates: tuple[CueCandidate, ...], hot_limit: int) -> None:
    """data-model.md CueCandidate validation; ValueError text is shown to the DJ."""
    if len(candidates) > MAX_CANDIDATES:
        raise ValueError(f"A track can have at most {MAX_CANDIDATES} cues.")
    if sum(c.hot for c in candidates) > hot_limit:
        raise ValueError(f"At most {hot_limit} Hot Cues: unmark one first.")
    if sum(c.memory for c in candidates) > MAX_MEMORY:
        raise ValueError(f"At most {MAX_MEMORY} Memory Cues: unmark one first.")
    if len({round(c.time, 3) for c in candidates}) < len(candidates):
        raise ValueError("Two cues cannot share a position.")


@dataclass(frozen=True)
class Rules:
    """Learned from approved corrections (research T7, data-model.md Rules); derived, never stored.
    The defaults are the rules with no evidence."""

    phrase_bars: int = 4
    renames: dict[tuple[Label, Label | None, Label | None], Label] = field(default_factory=dict)
    offsets: dict[Label, int] = field(default_factory=dict)  # label: whole bars
    corrections_used: int = 0


NO_RULES = Rules()


@dataclass(frozen=True)
class Report:
    processed: int
    approved: int
    rejected: int
    flagged: int
    skipped: tuple[tuple[str, str], ...]  # (path, reason)
    duplicates: tuple[tuple[str, tuple[str, ...]], ...]  # (fingerprint, paths)
    delivery_failures: tuple[DeliveryResult, ...] = ()
    outputs: tuple[tuple[str, str], ...] = ()  # (import file path, FR-008c warning)
    notes: tuple[DeliveryResult, ...] = ()  # ok results with a reason (FR-009c)


@dataclass
class Batch:
    """A run over one folder. Mutated by the worker thread, read by the UI (polling)."""

    folder: str
    output_folder: str
    tracks: dict[str, Track] = field(default_factory=dict)  # by fingerprint
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (path, reason)
    phase: str = "scanning"  # scanning -> analyzing -> done
    total: int = 0
    done: int = 0
    outputs: list[tuple[str, str]] = field(default_factory=list)  # (import file, FR-008c warning)
