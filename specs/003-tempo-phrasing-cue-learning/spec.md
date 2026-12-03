# Feature Specification: Steady Tempo, Phrase-Aware Sections, Cue Editing and Learning

**Feature Branch**: `003-tempo-phrasing-cue-learning`

**Created**: 2026-12-02

**Status**: Draft

**Input**: User description: "We need to fix some errors in this app. Mainly variable BPM. A
considerable number of songs show up as variable BPM, especially Latin music or trap, which do have
a specific BPM but have off-beat hits, 808s, etc. Also, Latin music is often analyzed well and
other times not: reggaeton usually gets the first chorus right, but our analysis struggles a lot
with bridges, post-choruses, pre-choruses, etc. We need to polish this. To add 'experience', I want
us to be able to edit the Hot Cues ourselves while looking at a beat grid on the song's waveform.
We also need to consider phrasing: many of these genres are 4/4 and reggaeton phrases, for
example, run in 16 beats. Back to experience: the app should 'learn' when we correct Hot Cues, so
it can adjust and self-learn for the rest of the songs that are not corrected." (translated from
Spanish)

## Clarifications

### Session 2026-12-02

- Q: Can the DJ also correct the beat grid while editing cues? → A: Cues plus shifting bar 1
  (downbeat position); bars, phrases and cues move with it. BPM is not editable.
- Q: What does "learn" from corrections mean? → A: Adjust the app's own placement rules from the
  DJ's corrections (phrase length, labels the DJ renames, preferred cue positions). No model
  retraining.
- Q: How do learned changes reach analyzed tracks the DJ has not corrected or approved? → A: Only
  when the DJ asks to re-analyze them.
- Q: Is learning split by music style? → A: No: one learning for the whole library.
- Q: Who first decides which cues are saved when a track has more than 8 cue candidates? → A: The
  app preselects 8 Hot Cues with its feature 001 priority rules; the DJ can change the choice.
- Q: What happens to the cue candidates the DJ does not pick as Hot Cues? → A: The DJ also picks
  Memory Cues, at most 10 (the Rekordbox limit); the rest stay only in the app.
- Q: How many cue candidates can a track have? → A: A fixed limit of 16.
- Q: Which slot does each chosen Hot Cue take? → A: Chronological order, as today.
- Q: How are Memory Cues preselected, and can one cue be both? → A: A cue can be Hot Cue, Memory
  Cue, both or neither; the app preselects the first 10 candidates by priority as Memory Cues
  (Hot Cues included); the DJ can change it.
- Q: When does a correction count for learning? → A: When the DJ approves the track; edits before
  that do not count.
- Q: Can an approved or delivered track be edited? → A: Yes; editing returns it to edited, and
  approving it again delivers the new cues.
- Q: Under Fill, how do Hot Cues already in the file mix with chosen candidates? → A: They keep
  their slots untouched; preselection and the DJ's choice use only the free slots.
- Q: What happens when the DJ drags a cue onto another cue's position? → A: The move is refused and
  the cue returns to its place, with the reason shown.
- Q: How far may a boundary or a dragged cue move to reach a phrase start? → A: The DJ moves cues
  freely by any number of beats (snap to the nearest beat, no phrase forcing); analysis always
  moves each section boundary to the nearest phrase start.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Steady-tempo tracks are not flagged as variable (Priority: P1)

As a DJ, I want a track with a steady tempo to be reported as constant tempo with one BPM, even when
it is full of syncopated hits (808 slides, dembow off-beats, trap hi-hat rolls), so that I only
review the tracks that really change tempo.

**Why this priority**: The variable-tempo flag sends tracks to manual review and, today, it fires on
a considerable share of reggaeton, Latin and trap tracks that are steady. It is the most visible
error and it erodes trust in every other result.

**Independent Test**: Analyze a reference set of steady-tempo Latin and trap tracks plus a set of
tracks whose tempo really changes; count how many of each are flagged variable.

**Acceptance Scenarios**:

1. **Given** a steady-tempo reggaeton or trap track with off-beat 808s, **When** it is analyzed,
   **Then** it is reported as constant tempo, its BPM matches the track's real tempo within
   0.1 BPM, and it carries no variable-tempo flag.
2. **Given** a track whose tempo really changes (live drummer drift, tempo ramp, half-time switch
   with a new BPM), **When** it is analyzed, **Then** it is still flagged variable tempo.
3. **Given** a steady track, **When** it is analyzed, **Then** its beat grid stays on the pulse
   across the whole track: no beat lands on a syncopated hit instead of the pulse.

---

### User Story 2 - Phrase-aware section boundaries (Priority: P1)

As a DJ, I want section boundaries (pre-chorus, chorus, post-chorus, bridge, verse) to fall on the
track's phrase grid, so cues land where a DJ would put them: on the first downbeat of a phrase,
for example every 16 beats (4 bars) in reggaeton.

**Why this priority**: Wrong or off-phrase boundaries in bridges, pre-choruses and post-choruses are
the second big quality gap. Phrasing is a strong, genre-wide rule that most of the target music
follows.

**Independent Test**: Analyze reference tracks whose sections the DJ has marked by hand; measure how
many detected boundaries match the hand-marked ones and how many fall on a phrase start.

**Acceptance Scenarios**:

1. **Given** a 4/4 track with regular phrasing, **When** it is analyzed, **Then** every section
   boundary falls on the nearest phrase start of the track's grid.
2. **Given** a reggaeton track with pre-chorus, chorus and post-chorus, **When** it is analyzed,
   **Then** each of these is detected as its own section with its own label, not merged into the
   chorus or the verse.
3. **Given** a detected boundary more than one bar away from the nearest phrase start, **When** it
   is analyzed, **Then** the boundary still moves to that phrase start and the track is flagged for
   review.

---

### User Story 3 - Edit Hot Cues on the waveform with a beat grid (Priority: P2)

As a DJ, I want to see the beat grid (beats, bars and phrases) over the track's waveform and edit
its Hot Cues there: move a cue, change its label, add a cue and delete a cue, with every change
snapping to the grid, so I can fix a track quickly by ear and by eye.

**Why this priority**: Even with better analysis some tracks will be wrong. Today the DJ can only
approve or reject; editing turns a rejected track into a usable one, and every edit is the input
that User Story 4 learns from.

**Independent Test**: Open an analyzed track, move one cue to another phrase, relabel one, add one
and delete one, approve, deliver, and check the delivered cues in a DJ application.

**Acceptance Scenarios**:

1. **Given** an analyzed track, **When** its detail view opens, **Then** the waveform shows beat
   lines, stronger bar lines, and the strongest phrase lines, aligned with the audio.
2. **Given** a cue on the waveform, **When** the DJ drags it, **Then** it can move any number of beats and
   snaps to the nearest beat, with no phrase forcing, and playback from the cue starts exactly there.
3. **Given** a cue, **When** the DJ changes its label, **Then** its name and color follow the new
   label the same way analysis would name and color it.
4. **Given** fewer than 16 cue candidates, **When** the DJ adds a cue at a grid position, **Then**
   it becomes a new candidate; **Given** a candidate, **When** the DJ deletes it, **Then** it is
   removed from the Hot Cue and Memory Cue choices.
4a. **Given** a track with more cue candidates than 8, **When** its detail view opens, **Then** 8
   are preselected as Hot Cues and up to 10 as Memory Cues by priority, and the DJ can mark each
   candidate as Hot Cue, Memory Cue, both or neither, within those limits.
5. **Given** an edited track, **When** the DJ approves and delivers it, **Then** the delivered cues
   are exactly the edited ones, and the track is marked as corrected by the DJ.
6. **Given** an edited track, **When** the DJ wants to go back, **Then** the DJ can undo the last
   edit or reset the track to its analyzed cues.
7. **Given** a beat grid whose bar 1 is wrong (downbeats one or more beats off), **When** the DJ
   shifts bar 1 to another beat, **Then** bars, phrases and all cues move with it; the BPM is
   not editable.

---

### User Story 4 - The app learns from the DJ's corrections (Priority: P3)

As a DJ, I want the app to learn from the cues I correct, so tracks I have not corrected get better
results. Learning adjusts the app's own placement rules (phrase length, labels the DJ renames,
preferred cue positions); it does not retrain the section-detection model.

**Why this priority**: It multiplies the value of every correction, but it depends on User Story 3
producing corrections and on User Stories 1–2 giving a solid baseline.

**Independent Test**: Correct a set of tracks, then analyze held-out tracks before and after
learning; compare how many of their cues match the DJ's hand-marked cues.

**Acceptance Scenarios**:

1. **Given** the DJ has corrected tracks, **When** a new track is analyzed, **Then** its result
   placement rules include what was learned from those corrections.
2. **Given** learning has changed since a track was analyzed, **When** the DJ looks at analyzed
   tracks that were never corrected or approved, **Then** they keep their results until the DJ asks to
   re-analyze them, and only then use what was learned; approved, corrected and delivered tracks are never changed.
3. **Given** learning is active, **When** the DJ checks it, **Then** the app shows how many
   corrections it has learned from and lets the DJ reset what was learned.
4. **Given** learning would make results worse, **When** it is evaluated against the DJ's
   corrected tracks, **Then** the change is not applied (Constitution IV).

### Edge Cases

- A track with a real tempo change and also syncopated hits: the change is reported, the hits are
  not.
- A half-time or double-time section (trap switching to half-time feel) with the same underlying
  BPM: reported as constant tempo, not as a tempo change.
- An irregular phrase (an extra bar, a 2-bar pickup, a cut-short pre-chorus): analysis still moves
  the boundary to the nearest phrase start and flags the track for review when that move is more
  than one bar; the DJ fixes it by dragging the cue.
- An intro with no beat (a cappella, ambient): phrases are counted from the first downbeat, and the
  First Sound cue behaves as today.
- A track that is not 4/4 (3/4, 6/8): phrasing does not force 4/4 bars on it.
- The DJ drags a cue onto another cue's position: the move is refused, the cue returns to its place,
  and the reason is shown.
- The DJ edits a track that has existing cues in its file (Fill/Redo from feature 001): those rules
  still apply; under Fill, the existing Hot Cues keep their slots and only free slots can be chosen.
- The DJ edits an approved or delivered track: it returns to edited; approving it again delivers
  the new cues and replaces the ones delivered before.
- The DJ re-analyzes a corrected track: the corrections are kept unless the DJ explicitly discards
  them.
- A track with more than 16 sections: the 16 candidates with the highest feature 001 priority are
  kept.
- The DJ tries to mark a 9th Hot Cue or an 11th Memory Cue: refused, with the limit shown, until
  another one is unmarked.
- Delivery to Serato, which stores no Memory Cues: Hot Cues are delivered, the report says Memory
  Cues were left out.
- Very few corrections (e.g. one track): learning does not swing results on one example.
- The DJ's correction contradicts the music (cue placed off-grid on purpose): it is kept for that
  track but weighed as such when learning.

## Requirements *(mandatory)*

### Functional Requirements

#### Tempo

- **FR-001**: A track MUST be reported variable tempo only when its pulse really changes speed,
  not when individual hits (808s, off-beats, rolls, swing) fall between beats.
- **FR-002**: For a constant-tempo track, the app MUST report one BPM and a beat grid that stays on
  the pulse from the first to the last beat.
- **FR-003**: A half-time or double-time feel over the same pulse MUST NOT count as a tempo change.
- **FR-004**: Tracks analyzed before this feature keep their results until re-analyzed; the app
  MUST let the DJ re-analyze tracks flagged variable tempo in one action.

#### Phrasing and sections

- **FR-005**: The app MUST derive a phrase grid for each beat-based track from its downbeats, with
  a default phrase length of 4 bars (16 beats) for 4/4 music.
- **FR-006**: Analysis MUST move every section boundary to the nearest phrase start, at any
  distance; when that move is more than one bar, the track MUST be flagged for review.
- **FR-007**: The app MUST support a Post-Chorus section label, with its own name and color, in
  addition to the existing labels.
- **FR-008**: Pre-chorus, chorus, post-chorus and bridge MUST be reported as separate sections when
  the music has them, including with All-In-One, which has no pre-chorus label of its own.
- **FR-009**: Analysis MUST produce up to 16 cue candidates per track (one per section, plus First
  Sound). Feature 001 rules for naming, colors and every cue on a downbeat MUST still hold for each
  candidate.
- **FR-009a**: The app MUST preselect at most 8 candidates as Hot Cues with the feature 001
  priority rules, and at most 10 as Memory Cues: the first 10 candidates by the same priority,
  Hot Cues included. The DJ MUST be able to approve without changing the preselection. Under
  Fill (feature 001), Hot Cues already in the file keep their slots untouched, and preselection and
  the DJ's choice use only the free slots.
- **FR-009b**: Chosen Hot Cues MUST take slots in chronological order, so a cue's name always
  matches its position. Memory Cues have no slot.
- **FR-009c**: Only chosen Hot Cues and Memory Cues are delivered; the other candidates stay in the
  app only. A target that cannot store Memory Cues MUST deliver the Hot Cues and the report MUST
  say the Memory Cues were left out for that target (Constitution V: the limit lives at the
  export boundary).

#### Editing on the waveform

- **FR-010**: The track detail waveform MUST show beat, bar and phrase lines, visually distinct,
  aligned to the audio, readable at the zoom levels the waveform offers.
- **FR-011**: The DJ MUST be able to move, relabel, add and delete cue candidates on the waveform,
  and mark each one as Hot Cue, Memory Cue, both or neither (at most 8 Hot Cues and 10 Memory Cues),
  with mouse and keyboard.
- **FR-012**: The DJ MUST be able to move a cue by any number of beats; moved and added cues snap
  to the nearest beat, with no bar or phrase forcing. A move onto another cue's position MUST be
  refused, with the reason shown.
- **FR-012a**: The DJ MUST be able to shift a track's bar 1 to another beat; bars, phrases and that
  track's cues MUST move with it, and delivery MUST use the shifted grid. The BPM is not editable.
- **FR-013**: Every edit MUST be saved as soon as it is made and survive an app restart; the DJ MUST
  be able to undo edits and reset a track to its analyzed cues.
- **FR-014**: A track the DJ edited MUST be marked as corrected, and its corrections MUST be stored
  next to the cues analysis produced for it, so both can be compared.
- **FR-014a**: The DJ MUST be able to edit an approved or delivered track; editing returns it to
  edited, and approving it again delivers the new cues in place of the earlier ones.
- **FR-015**: Edited cues MUST be delivered through the existing export targets with no
  target-specific editing logic (Constitution V).
- **FR-016**: Editing MUST follow the app's design tokens and dark monochrome UI, with cues the only
  colored elements (feature 002).

#### Learning

- **FR-017**: The app MUST adjust its own cue placement rules (phrase length, label renames,
  preferred cue positions) from the DJ's corrections, and use them in every later analysis. A track's
  corrections count only once the DJ approves it. One learning covers the whole library. The section-detection model is not retrained.
- **FR-017a**: Learned rules MUST reach already analyzed tracks only when the DJ asks to re-analyze
  them; nothing is updated in the background.
- **FR-018**: Learning MUST be local to the DJ's computer; no audio or corrections leave it.
- **FR-019**: Learning MUST NOT change approved, corrected or delivered tracks.
- **FR-020**: A learned change MUST be applied only if it improves, or at least does not worsen,
  the match with the DJ's corrected tracks it was not learned from.
- **FR-021**: The DJ MUST be able to see how many corrections learning uses and to reset learning.

### Key Entities

- **Phrase grid**: groups of bars derived from a track's downbeats; phrase length in bars, start of
  each phrase; used to place section boundaries and drawn on the waveform.
- **Cue correction**: one DJ edit on one track: before and after (label, position, Hot Cue / Memory
  Cue marks), when,
  and whether it was on a phrase start. It counts for learning once the track is approved. A
  track's corrections plus its analyzed cues show what the
  analysis got wrong.
- **Corrected track**: a track whose final cues come from the DJ, not from analysis; protected from
  re-analysis and learning changes.
- **Learned adjustments**: placement rules the app learned from corrections (phrase length, label
  renames, preferred cue positions), one set for the whole library, with
  the number of corrections it comes from and how it scored on held-out corrected tracks; resettable.
- **Cue candidate**: a position on the grid with a label, name and color; at most 16 per track;
  each is marked Hot Cue (at most 8, slot by chronological order), Memory Cue (at most 10), both
  or neither. Only marked candidates are delivered.
- **Post-Chorus**: a new section label, like the existing ones, with a name and a color.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a reference set of at least 30 steady-tempo reggaeton, Latin and trap tracks,
  at most 1 in 30 is flagged variable tempo (today: a considerable share).
- **SC-002**: On a reference set of at least 10 tracks with real tempo changes, at least 9 in 10
  are still flagged variable tempo.
- **SC-003**: On reference tracks with hand-marked sections, every detected boundary falls on a
  phrase start, and at least 80% of hand-marked pre-chorus, post-chorus and bridge
  boundaries are found within one bar.
- **SC-004**: A DJ can fix one wrong cue (move or relabel) in under 10 seconds, and a fully wrong
  track in under 2 minutes.
- **SC-005**: After the DJ corrects 20 tracks, at least 25% fewer cues need correction on 20
  held-out tracks than before learning.
- **SC-006**: Learning never lowers the cue match on the DJ's held-out corrected tracks.

## Assumptions

- Most target music (reggaeton, Latin urban, trap, EDM, pop) is 4/4 with phrases of 4 bars;
  8-bar phrasing also occurs and counts as two 4-bar phrases.
- Reference sets for SC-001–SC-003 come from the DJ's own library, hand-checked by the DJ
  (Constitution IV allows the DJ's review of real tracks).
- "Considerable share" of false variable-tempo flags is measured on the reference set before the
  change, to have a baseline.
- Waveform, player and cue markers from feature 002 exist and are extended, not replaced.
- Single user, single computer; learning is not shared between DJs or computers.
- Phrase length is not configurable by the DJ in this feature: it is derived, with 4 bars as the
  default.
