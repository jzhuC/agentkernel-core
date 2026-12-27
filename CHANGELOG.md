# Changelog

## 0.2.0a1 — 2026-12-27

- Added a dependency-free local timeline server with JSON trace endpoints
- Added a pluggable local executor and a network-disabled Docker executor
- Added `RunRecorder` for model, tool, memory, and custom events
- Added non-zero CLI exit codes for failed runs
- Added Docker command and recorder regression tests
- Improved YAML handling for bare `true` and `false` shell commands

## 0.1.0 — 2026-12-27

Initial alpha release.

- Sequential task execution through a Python CLI
- SQLite event ledger and step checkpoints
- Resume after failed, timed-out, or interrupted steps
- Offline replay and human-readable inspection
- Redaction of common credential formats before persistence
- Bounded step output
- JSON trace and ZIP bundle export
- Self-contained demo and regression tests
