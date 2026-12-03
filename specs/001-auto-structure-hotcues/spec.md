# Feature Specification: Automatic Structure-Based Hot Cues (v0)

**Feature Branch**: `001-auto-structure-hotcues`

**Created**: 2026-12-02

**Status**: Draft

**Input**: User description: "ReallyHotCues v0 — DJs have crates full of unmarked tracks. Without
Hot Cues they don't know where the first beat is, where the intro ends, where the verse starts,
etc. Phrasing helps, but song sections don't all last the same number of phrases or bars. The app
picks a folder of tracks, marks Hot Cues at each structural section (intro, verse, chorus,
breakdown, drop…), lets the DJ pre-listen to each cue to verify it, handles variable/accelerating
BPM so every cue is correctly quantized, and the cues must be visible in Serato, Rekordbox,
Virtual DJ, djay, Traktor and Engine DJ."

## Clarifications

### Session 2026-12-02

- Q: If a track already has Hot Cues set by the DJ, what should the app do? → A: Ask per track:
  skip it, fill only the free slots, or redo (replace the existing Hot Cues).
- Q: For programs that don't read cues from the audio file, may the app edit that program's own
  library/database, or only produce a separate file the DJ imports? → A: Only a separate import
  file; the app never touches a DJ program's live library.
- Q: When a track has no reliable beat (ambient, a cappella), what should the app offer? → A: A
  single cue at the first audible sound, nothing else.
- Q: How should repeated sections be named in the DJ software? → A: Numbered ("Chorus 1",
  "Chorus 2").

### Analysis remediation 2026-12-02

- Q: Cues set inside Rekordbox/Traktor are invisible to the app; what to do? → A: Verify each
  program's import behavior first, state the limit, warn in the report (FR-008c).
- Q: Same audio twice in a folder? → A: One analysis, delivered to every copy.
- Q: Where does the Outro rank? → A: Right after Chorus/Drop in FR-006 priority (it can still
  be left out if the first cue plus Chorus/Drop fill all 8 slots).
- Q: Re-runs and rejected tracks? → A: Rejected tracks are re-analyzed; analyzed, approved and
  delivered ones are skipped; re-analysis also per track or per folder on request (FR-012).
- Q: Where do import files go? → A: A DJ-chosen folder, default "ReallyHotCues export" (FR-014).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Structure-based Hot Cues on a track (Priority: P1)

As a DJ, I want every track to have Hot Cues placed at the start of each musical section (first
beat, intro end, verse, chorus, breakdown, drop, outro…), each labeled with its section, so I know
where to mix each track in or out.

**Why this priority**: This is the core value. Without accurate section cues nothing else matters.

**Independent Test**: Analyze a track the DJ knows well, pre-listen to every cue, and judge
whether each one sits on the right downbeat with the right label.

**Acceptance Scenarios**:

1. **Given** an unmarked track, **When** it is analyzed, **Then** a Hot Cue is placed at the first
   downbeat of the track and at the first downbeat of every detected section, each with a section
   label.
2. **Given** a track with a variable or accelerating tempo, **When** it is analyzed, **Then** every
   cue still lands exactly on a downbeat of the actual audio, and the track is flagged as
   "variable tempo".
3. **Given** analyzed cues, **When** they are delivered to any of the six supported DJ programs,
   **Then** the DJ sees the cues at the same positions, with their labels, in that program.

---

### User Story 2 - Batch a whole folder (Priority: P2)

As a DJ, I want to pick a folder of tracks and have every track in it analyzed and marked
automatically, so I can prepare a large library without handling tracks one by one.

**Why this priority**: Libraries are large; one-by-one work does not solve the real problem, but it
builds on Story 1.

**Independent Test**: Pick a folder with a mix of valid, unsupported and corrupt files and check
that every valid track gets cues and every other file is reported with a reason.

**Acceptance Scenarios**:

1. **Given** a folder of tracks, **When** the DJ selects it, **Then** every supported audio file in
   it (including subfolders) is analyzed and progress is shown per track.
2. **Given** a folder containing unsupported or unreadable files, **When** the batch runs, **Then**
   those files are skipped, the batch continues, and a final report lists each skipped file with
   its reason.
3. **Given** a batch was interrupted, **When** the DJ runs it again on the same folder, **Then**
   tracks already analyzed are not re-processed unless the DJ asks for it.

---

### User Story 3 - Pre-listen and verify each cue (Priority: P3)

As a DJ, I want to pre-listen to each Hot Cue of each track before applying them, so I can make
sure every mix will start where it should.

**Why this priority**: It makes results verifiable by the DJ (Constitution IV), but requires
Stories 1–2 to have produced cues.

**Independent Test**: Open an analyzed track, trigger each cue, and confirm playback starts exactly
at that cue's position.

**Acceptance Scenarios**:

1. **Given** an analyzed track, **When** the DJ opens it, **Then** they see the track's cues in
   order, each with its label, time position and bar number.
2. **Given** a listed cue, **When** the DJ triggers it, **Then** playback starts at that exact
   position.
3. **Given** reviewed results, **When** the DJ approves them (per track or for all), **Then** the
   cues are delivered; nothing is written for tracks the DJ has not approved.

---

### Edge Cases

- Variable or accelerating tempo (CL1): detected, flagged, cues still on real downbeats.
- Track with no reliable beat anywhere (ambient, a cappella, spoken word): the track is reported as
  "no reliable beat" and gets a single cue at the first audible sound, labeled "First Sound"; no
  section cues. A track with a beatless intro but a reliable beat afterwards is not in this case.
- Long beatless intro: the "first beat" cue is the first actual downbeat, not the start of the file.
- Track already containing Hot Cues: the DJ chooses per track (FR-008b); if no choice is made,
  the track is skipped.
- "Fill free slots" with fewer free slots than detected sections: FR-006 priority picks which
  cues go into the free slots; the track is flagged as "partially filled".
- A long section (e.g. a 3-phrase breakdown): one cue at its start, never one cue per phrase.
- Read-only file: metadata cannot be written; the cues still go to the import files, and the
  report says the in-file delivery was skipped.
- Unsupported format or corrupt file: skipped and reported; the batch continues.
- Electronic tracks (house, techno, EDM): out of v0's tuned scope; analyzed, but accuracy is not
  guaranteed by the success criteria.
- Very short tracks (under 30 seconds): analyzed, but may produce only the first-beat cue.
- Same audio present more than once in the folder (identical decoded audio, different paths): it
  is analyzed and reviewed once, and its cues are delivered to every copy; the report lists the
  copies.
- Hot Cues a DJ set inside Rekordbox or Traktor (not in the file): v0 cannot see them (FR-008c).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The DJ MUST be able to select a folder; the system MUST find every supported audio
  file in it, including subfolders.
- **FR-002**: The system MUST detect the beat positions and downbeats of each track, including
  tracks with variable or accelerating tempo, and MUST flag tracks whose tempo is not constant.
- **FR-003**: The system MUST detect the structural sections of pop and urban tracks (pop,
  reggaeton, hip-hop and similar) and assign each a label from a fixed set: Intro, Verse,
  Pre-Chorus, Chorus, Drop, Breakdown, Bridge, Outro. A section is one musical unit whatever its
  length: a breakdown lasting 3 phrases is one section, never split per phrase.
- **FR-004**: Every Hot Cue MUST be quantized to a downbeat of the actual audio (not to an
  assumed constant grid). Only exception: on a track with no reliable beat, the system MUST place
  exactly one cue, at the first audible sound, labeled "First Sound", and no other cue.
- **FR-005**: A Hot Cue MUST be placed at the first downbeat of the track and at the start of each
  detected section; each cue MUST carry its section label and a color fixed per label. The first
  section starts at the first downbeat, so they share one cue. Cue names are numbered per label in
  track order when a label repeats ("Verse 1", "Chorus 1", "Chorus 2"); a label that appears once
  has no number ("Intro"). Numbers count all detected sections, including those that FR-006
  leaves without a slot, so a name always matches its real position in the track.
- **FR-006**: The system MUST place at most 8 Hot Cues per track. Cues are chosen for their use
  in mixing; when a track has more sections than slots, they are kept in this order: (1) the first
  downbeat of the track, (2) the starts of Chorus and Drop sections, where the next track is
  usually mixed in, (3) the start of the Outro, where the track is usually mixed out, (4) the
  remaining sections in chronological order until the slots are full.
  Cues are always shown and delivered in chronological slot order.
- **FR-007**: The system MUST deliver cues so they are visible in Rekordbox, Serato, Traktor,
  Virtual DJ, djay Pro and Engine DJ, by both (a) writing the cues into the audio file's own
  metadata, for the programs that read cues from it, and (b) producing a separate import file for
  each program that does not read cues from the file, which the DJ imports in that program. The
  system MUST NOT change any DJ program's own library or database.
- **FR-008**: The system MUST NOT alter the audio content of any file. Only cue metadata is
  written. Cues that already exist in a track MUST NOT be modified or deleted, except under the
  "Redo" choice of FR-008b.
- **FR-008a**: Writing cue metadata into a file MUST be all-or-nothing: if the write fails, the
  file MUST be left exactly as it was, and the failure MUST be reported. After a successful write,
  the system MUST verify that the audio content is unchanged.
- **FR-008b**: For each track that already has Hot Cues in the file, the DJ MUST choose one of:
  Skip (track left untouched), Fill (keep existing cues; new cues only in free slots), or Redo
  (existing Hot Cues are replaced by the new ones). The default, when the DJ makes no choice
  (including "approve all"), is Skip. Redo MUST show which existing cues will be replaced before
  delivery.
- **FR-008c**: v0 detects existing Hot Cues only from the audio file itself. The report MUST warn,
  next to each import file, that importing it may replace Hot Cues already set for those tracks
  inside that DJ program, with the exact behavior measured per program (SC-004 check).
- **FR-009**: The DJ MUST be able to see each analyzed track's cues (label, time, bar number) and
  play from any cue before approving it.
- **FR-010**: The DJ MUST be able to approve or reject each track's cues (per track, or approve all
  at once). Cues MUST be delivered only for approved tracks.
- **FR-011**: The system MUST show batch progress and end with a report: tracks processed, tracks
  approved and rejected, tracks flagged (variable tempo, no reliable beat), files skipped with
  their reason, and duplicate copies.
- **FR-012**: Re-running on the same folder MUST skip tracks already analyzed, approved or
  delivered, and MUST re-analyze rejected ones. The DJ MUST also be able to re-analyze one track,
  or the whole folder, on request.
- **FR-013**: Analysis of the same file MUST give the same result every time (reproducible).
- **FR-014**: The DJ MUST be able to choose the folder where import files are saved; the default is
  a "ReallyHotCues export" subfolder inside the analyzed folder.

### Key Entities

- **Track**: one audio file; its location, duration, tempo profile (constant or variable),
  existing Hot Cues, existing-cue choice (Skip, Fill, Redo), status (pending, analyzed, skipped,
  approved, rejected, delivered) and flags (variable tempo, no reliable beat, partially filled,
  has existing cues). Flags are marks shown alongside the status, not statuses.
- **Beat Map**: the detected beat and downbeat positions of a track over time.
- **Section**: a part of a track with a label, a start downbeat and an end.
- **Hot Cue**: a position on a downbeat, with a slot number, label ("First Sound" or a section
  label), name and color; derived from a Section; independent of any DJ program.
- **Batch**: one folder run; its tracks and the final report.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In the DJ's pre-listen review of a real batch of pop/urban tracks, at least 90% of
  tracks are approved without rejection, meaning every cue is judged on the right downbeat at a
  real section start with the right label (CA2). Measured from the batch report (FR-011).
- **SC-002**: 100% of produced cues sit exactly on a detected downbeat, except the single
  "First Sound" cue of no-reliable-beat tracks (automatic check, no reference needed).
- **SC-003**: Tracks the DJ knows to have variable or accelerating tempo meet the same approval
  rate as SC-001, and are flagged as variable tempo.
- **SC-004**: For every one of the six DJ programs, 100% of delivered cues for a sample of
  approved tracks are visible at the same position and with the same label shown in the app (CA1).
- **SC-005**: A DJ can prepare a folder of 100 tracks with no manual per-track action other than
  review and approval.
- **SC-006**: 0 audio files have their audio content changed, and 0 pre-existing in-file cues are
  altered on tracks not set to Redo, verified by comparing files before and after a batch.
- **SC-007**: A DJ can locate and play any cue of a track within 5 seconds of opening it.

## Assumptions

- Users are DJs running the desktop app on macOS, Windows or Linux (Constitution VI).
- Supported audio formats in v0: MP3, AAC/M4A, WAV, AIFF, FLAC.
- v0 uses no annotated reference set: every track is different, so tracks are analyzed as they
  are and the DJ's pre-listen review is the judge of "expected structure" (CA2). If results need
  polishing, a reference set will be planned as a separate feature.
- Genre scope for v0 is pop and urban; electronic genres are a later, separately specified feature.
- The 90% approval target is a starting bar to be raised later; quality wins over speed
  (Constitution III), so no analysis-time target is set.
- Beatgrid export to DJ programs is out of scope for v0; only Hot Cues are delivered.
- Manual editing of cues (moving, renaming) is out of scope for v0; the DJ approves or rejects.
- Each DJ program re-analyzes tracks on its own; v0 does not depend on their analysis.
