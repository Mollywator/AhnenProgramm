# Changelog

Earlier versions are recorded in the git history and in `docs/DESIGN.md`.

## [1.21.0] — 2026-12-15

### Fixed
- Prüfbericht: a number merged away says where it went, a gone one says so.
- Prüfbericht: a duplicate finding with one record gone is settled and moves to Abgehakt.
- Prüfbericht: one pair reported twice is shown once; the import no longer writes it twice.

### Added
- Prüfbericht: "gemeinsam" names the relation (gemeinsame Mutter, gemeinsamer Ehemann, gemeinsames Kind).
- Prüfbericht: every finding that names people can show them in the tree.

## [1.20.0] — 2026-10-26

### Added
- Every Prüfbericht finding can be ticked off; a merge decides all disagreements at once; equal text counts as equal.
