# Feature Specification: Model Choice, Waveform, Player and Monochrome UI

**Feature Branch**: `002-model-choice-waveform-player`

**Created**: 2026-12-02

**Status**: Draft

**Input**: User description: "SongFormer has opened its weights under CC BY 4.0, so we can use it
with credit. Add a Preferences section where I can choose the section-detection model: SongFormer
next to the one already there. Choosing it downloads the new model. Also add two playback things: a
SoundCloud-style waveform, and a real player, with a progressive playback animation over the
waveform."

## Clarifications

### Session 2026-12-02

- Q: SongFormer inference loads MuQ weights (CC-BY-NC 4.0). What to do? → A: The app is
  non-commercial: accept CC-BY-NC, ship SongFormer, credit MuQ too. The app cannot be sold while it
  includes SongFormer.
- Q: Draw Hot Cues on the waveform? → A: Yes, as markers that jump playback to the cue on click.
- Q: Color palette? → A: The whole UI becomes black and white (grayscale). Only Hot Cues keep
  their colors.
- Q: Dark or light monochrome UI? → A: Dark: near-black background, white text, gray glass.
- Q: When are the waveform and player available? → A: Analyzed tracks only.
- Q: How far do the left/right arrow keys seek? → A: One bar, following the track's beat grid.
- Q: How do Hot Cue names show on waveform markers? → A: Always visible, as a tag in the cue color.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Choose the section-detection model (Priority: P1)

As a DJ, I want to choose in Preferences which model detects song sections, All-In-One (current)
or SongFormer, so I can use the one that labels my music best. SongFormer recognizes more section
types, including Pre-Chorus, which All-In-One cannot detect.

**Why this priority**: Section detection drives every Hot Cue the app places, so this is the change
with the most effect on result quality (Constitution III).

**Independent Test**: Select SongFormer in Preferences, let it download, analyze a known track, and
check that its sections come from SongFormer and that SongFormer is credited.

**Acceptance Scenarios**:

1. **Given** a fresh install, **When** the DJ opens Preferences, **Then** both models are listed,
   All-In-One is selected, and each model shows its license and credit.
2. **Given** SongFormer is not on this computer, **When** the DJ selects it, **Then** the app
   downloads it with visible progress, and SongFormer becomes the active model only after the
   download is complete and verified.
3. **Given** SongFormer is the active model, **When** a track is analyzed, **Then** its sections
   come from SongFormer and the track records which model produced them.
4. **Given** the download fails or is cancelled, **When** the DJ returns to Preferences, **Then**
   the previous model is still active, the reason is shown, and the DJ can retry.
5. **Given** the DJ chose a model, **When** the app is restarted, **Then** the same model is still
   selected.

---

### User Story 2 - Player with a waveform (Priority: P2)

As a DJ, I want to see the selected track as a SoundCloud-style waveform with a player (play,
pause, seek), with the played part of the waveform filling in as the track plays, so I can hear and
see where I am in the track while I check its cues.

**Why this priority**: It makes cue verification faster and more reliable (US3 of feature 001),
but the app already works without it.

**Independent Test**: Open an analyzed track, press play, click elsewhere on the waveform, and
check that the sound, the position shown, and the filled portion agree.

**Acceptance Scenarios**:

1. **Given** an analyzed track is selected, **When** its detail view opens, **Then** its waveform
   is shown as vertical bars across the full track length, with total duration and current position.
2. **Given** the waveform is shown, **When** the DJ presses play, **Then** audio starts from the
   current position and the played portion of the waveform fills in a brighter shade, advancing
   smoothly in step with the audio.
3. **Given** a track is playing or paused, **When** the DJ clicks a point on the waveform, **Then**
   playback moves to that point and the fill jumps there.
4. **Given** a track is playing, **When** the DJ presses pause, **Then** audio and animation stop at
   the same position, and play resumes from there.
5. **Given** a track is playing, **When** the DJ presses a cue's play button, **Then** the same
   player jumps to that cue; there is never more than one playback at a time.
6. **Given** the hovering pointer is over the waveform, **Then** the time under the pointer is shown.

---

### User Story 3 - See the cues on the waveform (Priority: P3)

As a DJ, I want each Hot Cue drawn on the waveform at its position, in its color and with its
label, so I can see the track's structure at a glance and jump to any cue.

**Why this priority**: Useful for seeing structure and jumping between cues, but the cue table
already gives the same information.

**Independent Test**: Open an analyzed track and check that every cue in the cue table has one
marker at the same time, in the same color, and that clicking it moves playback there.

**Acceptance Scenarios**:

1. **Given** a track with Hot Cues, **When** its waveform is shown, **Then** each cue appears as a
   marker at its time, with a tag in the cue's color that always shows the cue name.
2. **Given** the markers are shown, **When** the DJ clicks one, **Then** playback jumps to that cue.

---

### Edge Cases

- No internet, or the download source is unreachable, when SongFormer is selected: the current
  model stays active and the reason is shown.
- Not enough disk space for the download: refused before download starts, with the space needed.
- The downloaded file is incomplete or corrupt: it is discarded, never used, and the DJ can retry.
- The app is closed mid-download: next time SongFormer is not marked as installed; selecting it
  starts the download again.
- The model is changed while an analysis is running: the running analysis finishes with the model it
  started with; the next one uses the new model.
- The DJ changes model: tracks already analyzed, approved or delivered keep their results; they are
  re-analyzed with the new model only when the DJ asks (per track or per folder, as in FR-012 of
  feature 001).
- The active model fails on a track: the error is reported for that track, like any analysis
  failure; the app never silently swaps to the other model.
- Very long tracks (60+ minutes): the waveform still covers the whole track and stays readable.
- Silent stretches: shown as a flat line, not hidden.
- The selected track changes while one is playing: playback stops.
- Playback reaches the end: it stops, and the position resets to the start.
- No audio output device: the player reports it instead of appearing to play.

## Requirements *(mandatory)*

### Functional Requirements

**Model choice**

- **FR-001**: The app MUST have a Preferences section where the DJ chooses the section-detection
  model from: All-In-One and SongFormer.
- **FR-002**: All-In-One MUST be the default model and stay available without any download.
- **FR-003**: Selecting a model that is not on the computer MUST download it, show progress, and
  allow cancelling. The model becomes active only once its download is complete and verified.
- **FR-004**: The chosen model MUST persist across app restarts.
- **FR-005**: Each analysis result MUST record which model produced it, and the DJ MUST be able to
  see it per track.
- **FR-006**: Changing the model MUST NOT change existing results. Re-analysis with the new model
  happens only on the DJ's request, per track or per folder.
- **FR-007**: The app MUST show, for each model, its authors, its license and a link to its source,
  as CC BY 4.0 requires. This credit MUST be visible in Preferences and in the app's About/credits.
- **FR-008**: The app is non-commercial. SongFormer MAY load weights licensed for non-commercial
  use (MuQ, CC-BY-NC 4.0); those weights MUST be credited like the model itself (FR-007), and the
  license of every file a model needs MUST be stated in Preferences.
- **FR-009**: SongFormer's section labels MUST map onto the app's existing section labels,
  including Pre-Chorus, so cue names, colors and slot priority are the same whichever model ran.
- **FR-010**: With either model, every cue MUST still land on a downbeat and follow all existing
  cue rules (quantization, 8-slot priority, naming).

**Waveform and player**

- **FR-011**: The track detail view MUST show the whole track as a waveform of vertical bars, whose
  heights follow the track's loudness over time.
- **FR-012**: The waveform MUST be built from the same decoded audio as analysis and playback, so
  positions on the waveform, cues and the sound share one time base.
- **FR-013**: The player MUST offer play/pause, seek by clicking the waveform, the current position
  and the total duration.
- **FR-014**: While playing, the played portion of the waveform MUST fill in a brighter shade,
  advancing smoothly and in step with the audio.
- **FR-015**: There MUST be one player: the existing cue play buttons and the waveform player
  control the same playback, and starting one stops the other.
- **FR-016**: Hovering over the waveform MUST show the time under the pointer.
- **FR-016a**: The waveform and player are shown only for analyzed tracks; a track not yet
  analyzed shows no waveform.
- **FR-017**: The player and waveform MUST be keyboard accessible: space for play/pause, left/right
  arrow keys to seek one bar back/forward (on the track's beat grid, so tempo changes are
  followed), with visible focus.
- **FR-018**: The waveform and player MUST follow the app's Glassmorphism design tokens and keep
  readable contrast.

**Palette**

- **FR-019**: The whole app UI MUST use a dark monochrome palette: near-black background, white
  text, gray glass surfaces; black, white and grays only. This
  covers backgrounds, glass surfaces, text, buttons, focus rings, links, the waveform and status
  indicators.
- **FR-020**: Hot Cues are the only colored elements: their markers on the waveform, their entries
  in the cue table, and any swatch of a cue color keep the cue's own color (the same color
  delivered to the DJ software).
- **FR-021**: Status that color carried until now (OK, warning, error, flags) MUST stay
  distinguishable without color, by text, icon or shade, and all text MUST keep at least 4.5:1
  contrast (WCAG AA).

### Key Entities

- **Section model**: a selectable section-detection model. Name, authors, license, source link,
  download size, installed or not.
- **Preferences**: the DJ's settings that persist across sessions. For now: the active model.
- **Analysis result (extended)**: the existing per-track result, plus the model that produced it.
- **Waveform**: per-track loudness over time, at a fixed number of points, from the decoded audio.
- **Playback state**: the track loaded, playing or paused, current position.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A DJ can switch the active model in at most 3 clicks from the main window, not
  counting download time.
- **SC-002**: On the reference tracks, SongFormer's results meet the same cue accuracy as
  All-In-One (every cue on a downbeat, labels judged right by the DJ in a
  side-by-side review).
- **SC-003**: The waveform appears within 1 second of opening an analyzed track.
- **SC-004**: The playback fill and position stay within 50 ms of the audio heard, for the whole
  track.
- **SC-005**: A click on the waveform starts sound at the clicked time, within one waveform bar's
  width.
- **SC-005a**: Each arrow-key press moves playback to the adjacent bar's downbeat, within 10 ms.
- **SC-006**: 100% of failed or cancelled downloads leave the previous model active and usable.
- **SC-007**: Every model in use is credited with authors, license and source in the app.
- **SC-008**: A review of every screen finds no color other than black, white and gray outside the
  Hot Cues, and every status is still identifiable in a grayscale screenshot.

## Assumptions

- "SoundCloud style" means: vertical bars with small gaps, played part in white, unplayed
  part in gray, click to seek. Mono overview (left and right channels combined).
- Only two models are in scope (All-In-One, SongFormer). The choice is a single global setting, not
  per track or per folder.
- Preferences holds only the model choice now. Other settings are out of scope (Constitution II).
- SongFormer replaces only section detection. Beat and downbeat detection stay as they are.
- Models are downloaded from their official public source on first use. No account is needed.
- SongFormer may need more memory, disk or time than All-In-One. That is acceptable (Constitution
  III); the GPU-first, CPU-fallback rule applies to it as to every model step (Constitution VII).
- SongFormer must run on all target platforms (Constitution VI). If its dependencies cannot be made
  to work there (feature 001 research R3 found a pinned, older runtime), it cannot be offered.
- The Glassmorphism effect stays, in grayscale, on the dark base (FR-019).
- Player controls: no volume, loop, speed or pitch controls; the OS volume is used.
- The existing "Stop playback" control is kept or replaced by pause, decided in the plan.
