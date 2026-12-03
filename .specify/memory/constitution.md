<!--
Sync Impact Report (temporary; remove before commit)
- Version change: 1.0.0 → 1.0.1 (PATCH: clarification)
- Modified principles: IV. Verifiable Results — verification may also be the DJ's review of
  real tracks, not only reference tracks
- Added principles: none
- Added sections: none
- Removed sections: none
- Deferred TODOs: none
-->
# ReallyHotCues Constitution

ReallyHotCues is an application for DJs that automatically sets Hot Cues on tracks, marking
structural sections such as verse, chorus, breakdown and drop. Its output is DJ-software
agnostic: usable in Rekordbox, djay Pro, Serato, Virtual DJ, Traktor and Engine DJ.

## Core Principles

### I. Simplicity First (KISS, YAGNI, DRY)
Simplicity outranks every other design preference. Iterating on simple versions MUST be
chosen over building an over-engineered one.

- KISS: choose the simplest construct that fully solves the stated problem.
- YAGNI: build only what a present, stated requirement demands.
- DRY: every piece of knowledge (rule, constant, schema, decision) MUST have one authoritative
  owner. DRY applies to knowledge, not to look-alike code. Two pieces of logic that resemble
  each other but branch into different purposes MAY stay as near-identical code; merging
  them MUST NOT happen unless they provably share the same reason to change.

Rationale: a wrong abstraction costs more than duplication, and an over-built version costs
more than an iteration.

### II. Zero Phantom Scope
Nothing outside the current approved spec is implemented. New ideas MUST be recorded and
planned first (via the Spec Kit workflow); they MUST NOT be implemented opportunistically.
Unused options, parameters, hooks and "we'll need it later" code MUST be deleted on sight.

Exception: items that are expensive or impossible to add later (data integrity, security,
persisted schemas, public interfaces) are requirements, not speculation.

### III. Quality Over Speed
The product is long-lived and users trust its results. Maximum result quality MUST be
preferred over runtime, even when it costs extra processing time. Performance
optimizations MUST NOT lower the quality of the detected Hot Cues.

### IV. Verifiable Results
Every behavior and every analysis result MUST be verifiable: each feature defines
measurable acceptance criteria and is checked by automated tests or a reproducible
procedure against reference tracks or the DJ's review of real tracks. A change that degrades verified result quality
MUST NOT be merged.

### V. DJ-Software Agnostic
Hot Cue placement is computed once, in a neutral representation independent of any DJ
software. Software-specific knowledge (formats, limits, quirks) MUST live only at the
export boundary, one place per target. Analysis logic MUST NOT reference a specific DJ
application. Supported targets: Rekordbox, djay Pro, Serato, Virtual DJ, Traktor, Engine DJ.

### VI. Cross-Platform
The app MUST run on macOS, Windows and Linux. Platform-specific code MUST be isolated
behind a single boundary and MUST NOT leak into shared logic. A feature is not complete
until it works on all three platforms.

### VII. GPU-First, CPU Fallback, ARM-Aware
Processing MUST use the GPU when it is more efficient or faster, and MUST fall back to the
CPU when no suitable GPU path is available. Both paths MUST produce results of equivalent
verified quality. On ARM architectures, the platform's hardware advantages MUST be used
for processing.

### VIII. English Only
All source code (identifiers, comments, commit messages, documentation) and all
user-facing text MUST be written in English.

### IX. Glassmorphism
The UI style MUST be Glassmorphism (translucent, blurred, layered surfaces). Styling
decisions MUST come from a single shared set of design tokens. Readability and contrast
MUST NOT be sacrificed for the effect.

## Technical Constraints

- Targets: macOS, Windows, Linux (Principle VI), x86-64 and ARM (Principle VII).
- Technology choices MUST be made in the plan phase and justified against Principles I, VI
  and VII; this constitution does not prescribe a stack.
- Export formats for each DJ software are owned by one module per target (Principle V).

## Development Workflow

- Work follows the Spec Kit flow: specify → plan → tasks → implement.
- Every plan MUST include a Constitution Check against all principles above.
- Any complexity beyond the simplest viable design MUST be justified in writing in the plan.
- Result-quality verification (Principle IV) MUST pass on all supported platforms before a
  change is considered done.

## Governance

This constitution supersedes all other practices. Amendments require a written change to
this file with rationale and a version bump. Versioning follows semantic versioning:
MAJOR for removed or redefined principles, MINOR for added or materially expanded
principles or sections, PATCH for clarifications and wording. Every plan and review MUST
verify compliance; unjustified violations block merging.

**Version**: 1.0.1 | **Ratified**: 2026-12-02 | **Last Amended**: 2026-12-02
