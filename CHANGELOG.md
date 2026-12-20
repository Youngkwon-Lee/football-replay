# Changelog

All notable changes to this project are documented here.

## [Unreleased]

- English `README.md`; the original Korean README is kept as `README.ko.md`.
- `CONTRIBUTING.md` and GitHub issue templates (bug report, feature request).
- CSV validation unit tests and a GitHub Actions CI workflow (compile check + tests).
- README: Linux Korean font troubleshooting (`fc-list :lang=ko`, `REPLAY_FONT`).

## [0.1.1] — 2026-12-09

- Added the MIT `LICENSE` (standard MIT text so GitHub detects it).
- Moved the quick start to the top of the README.

## [0.1.0] — 2026-12-08

- Initial release: single-file renderer `football_replay.py` (OpenCV homography, Pillow drawing, FFmpeg encoding).
- Bundled 30-second SoccerTrack v6 sample with 22 player tracks, ball positions and 65 calibration points.
