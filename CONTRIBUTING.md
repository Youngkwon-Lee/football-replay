# Contributing to football-replay

Thanks for taking a look. This is a small, single-file tool, and contributions that keep it that way are the most welcome: bug reports, sample tracking CSVs, font/OS fixes, and small documentation or input-format improvements.

## Before you open an issue

- Search existing issues first.
- Reproduce on the bundled sample if you can:

  ```sh
  uv run --no-project --with opencv-python-headless --with numpy --with pillow \
    python football_replay.py sample/match.mp4 sample/tracks.csv sample/calibration.json replay.mp4
  ```

- Include: your OS, Python version, FFmpeg version (`ffmpeg -version | head -1`), the font file used (or the `REPLAY_FONT` path), and the full error message.
- For rendering problems with your own data, attach a few rows of your `tracks.csv` and the relevant part of `calibration.json`. There is no need to attach the full match video.

## Pull requests

- Open an issue first for anything larger than a typo or a small fix.
- Keep changes small and focused; one topic per PR.
- `football_replay.py` should stay a single file that runs with Python 3.10+, NumPy, OpenCV, Pillow and FFmpeg. Prefer the standard library over a new dependency.
- Run the checks locally before pushing:

  ```sh
  python -m compileall football_replay.py
  pytest -q tests
  ```

- If your change affects rendering, re-run the sample command above and mention the output size and frame count.

## Code style

- Follow the existing style in `football_replay.py`.
- Keep error messages clear and actionable. A user's first error is usually a font path, a calibration mismatch, or a malformed CSV row.

## License

By contributing, you agree that your code contributions are licensed under the MIT License (see `LICENSE`). Do not add data whose license is incompatible with the sample's LGPL 3.0 terms without noting it.
