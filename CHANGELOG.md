# Changelog

All notable changes to this project are documented here.

## 1.1.0 - 2026-07-29

### Added

- Asynchronous text and file audit jobs with progress tracking.
- DeepSeek-compatible structured LLM detection.
- Optional local BERT + on-demand LLM detector adapter.
- SQLite persistence for tasks, rows, and review events.
- Human confirmation and override workflow.
- Pending and completed review views.
- CSV, JSON, and Markdown audit artifacts.
- Desktop and mobile Playwright coverage.
- Docker Compose and isolated release verification.

### Fixed

- Historical task navigation now restores the selected task and returns to the
  result overview.
- ECharts lifecycle handling no longer conflicts with React when switching
  between empty and populated category distributions.
- Release verification now owns the Vite process directly and cleans up its
  temporary port.
