# football-replay

**Synchronized soccer match video + 2D tactical map, from a tracking CSV.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-NumPy%20%C2%B7%20OpenCV%20%C2%B7%20Pillow-lightgrey)

![Tactical map preview](preview.jpg)

English · [한국어](README.ko.md)

`football-replay` turns a fixed-camera soccer clip and its per-frame tracking CSV into one replay video: the match footage on top, and a synchronized 2D tactical map underneath showing every player, the ball, and the last two seconds of movement.

It is one Python file with three dependencies (NumPy, OpenCV, Pillow) and FFmpeg — no GPU, no tracking model, no cloud service. A 30-second sample clip with published SoccerTrack v6 annotations is included, so it runs in one command.

## What it does

- Draws player bounding boxes with jersey-number chips, keeping overlapping labels readable
- Projects foot points onto a 105 × 68 m pitch with an OpenCV homography from camera calibration points
- Draws a 2-second movement trail per player and the ball, plus a match clock
- Follows the ball with a smoothed crop, and renders a 1080 × 1350 silent MP4 (match on top, pitch below)

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and FFmpeg with libx264. Python packages are fetched by uv on first run.

```sh
git clone https://github.com/Youngkwon-Lee/football-replay.git
cd football-replay
uv run --no-project --with opencv-python-headless --with numpy --with pillow \
  python football_replay.py sample/match.mp4 sample/tracks.csv sample/calibration.json replay.mp4
```

`replay.mp4` (1080 × 1350, silent) is written next to the repository. On the bundled sample it renders 750 frames at 25 fps (30 s) to a ~7 MB H.264 file. The command refuses to overwrite an existing output file.

Without uv, use Python 3.10+ with `numpy`, `opencv-python-headless` (or `opencv-python`) and `pillow`:

```sh
python3 football_replay.py sample/match.mp4 sample/tracks.csv sample/calibration.json replay.mp4
```

### Korean font

Labels are drawn in Korean, so a Korean-capable font is required. `REPLAY_FONT` takes priority; without it the script checks macOS Apple SD Gothic Neo, `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`, and `C:/Windows/Fonts/malgun.ttf`. If your system keeps Korean fonts elsewhere, set `REPLAY_FONT` to the full path of a Korean TTF/TTC/OTF:

```sh
# Linux: find a Korean font first (the path is before the first colon)
fc-list :lang=ko | head
REPLAY_FONT=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc python3 football_replay.py ...
```

If no font is found, the script stops with a clear message asking for `REPLAY_FONT`.

## Use your own match

Inputs: a **fixed-frame-rate video**, a **per-frame tracking CSV**, and a **camera calibration JSON** for the same camera. Detection and tracking are not included — produce the CSV first (any detector/tracker, or manual annotation).

| Input | Required content |
|---|---|
| `video` | Fixed-frame-rate clip; resolution must equal `video_shape` in the calibration file |
| `tracks.csv` | Columns `frame,team,track_id,left,top,width,height,pitch_x,pitch_y` |
| `calibration.json` | `pitch_size_m`, `video_shape`, `camera_points` (≥ 4 non-collinear image↔pitch pairs), `team_names` (`{"white": "…", "blue": "…"}`); optional `crop_width`, `credit` |

- `frame` starts at 0. `track_id` is unique per team for a player (two digits recommended).
- `team` is `white`, `blue` or `ball`. `left,top,width,height` are pixel boxes in the original resolution. Omit a player's row on frames where they are missing.
- If `pitch_x,pitch_y` is present it is used as-is; otherwise the bottom-center of a player's box is projected to the pitch. The ball is drawn on the map only on frames that have field coordinates.
- Reference points should be spread across the pitch, not on one line. For a pan, tilt, zoom or cut, split the clip into segments and use a calibration per segment.
- `team_names` must contain both `white` and `blue` (the legend labels). `crop_width` (source-pixel width of the top video crop) and `credit` (shown at the bottom right) are optional.

See `sample/calibration.json` for a complete example with 65 reference points.

## How it works

1. `read_tracks` validates each row and computes a homography from `camera_points` (`cv2.findHomography`).
2. `smooth_player_positions` removes foot-point jitter with a short weighted moving average within each continuous player track.
3. `camera_path` computes a crop that follows the ball and the nearby group, smoothed over ~0.75 s.
4. Each frame is cropped, tone-adjusted and placed on the canvas; boxes, number chips, the ball ring and the clock are drawn on top.
5. `Pitch` draws the 105 × 68 m field and `pitch_tracks` adds 2-second trails and collision-avoided labels.
6. Frames are piped to FFmpeg (libx264, `-crf 17`, faststart, no audio) and written atomically.

## Limitations

- Fixed cameras only. Pan/tilt/zoom or cuts need per-segment calibration.
- No detection or tracking. A ball in the air is an approximation; its map position needs explicit field coordinates.
- The output layout is fixed at 1080 × 1350.
- CI runs a compile check and CSV-validation unit tests; a full sample render is not part of CI (see Roadmap).

## Roadmap

- [x] Unit tests and a GitHub Actions CI workflow (compile check + CSV validation)
- [ ] Full-sample smoke render in CI
- [ ] Input adapters for common tracker CSV outputs and published datasets
- [ ] CLI flags for output size, trail length and label style
- [ ] Docker image for a reproducible render
- [ ] English/Korean documentation parity

Contributions, bug reports and sample datasets are welcome — please open an issue first (see [CONTRIBUTING.md](CONTRIBUTING.md)).

## How it was built

The first version of the renderer was written by an AI coding agent (GPT-6.2 Astra) from a description of the desired screen: match video on top, 2D tactical map below. The sample boxes and pitch reference points are the published SoccerTrack annotations, not AI detections. The MIT-license and quick-start README commits that followed were co-authored with Claude Fable 5.2. Input-format decisions, calibration, sample curation, review and releases are handled by the maintainer.

## Ecosystem and data source

- Built for any tracking CSV that follows the schema above; it does not compete with tracking models and stays useful as they change.
- The bundled sample is from **SoccerTrack v6**: Atom Scott, Ikuma Uchida, Masaki Onishi, Yoshinari Kameda, Kazuhiro Fukui, Keisuke Fujii, *SoccerTrack: A Dataset and Tracking Algorithm for Soccer With Fish-Eye and Drone Videos*, CVPR Workshops 2022 ([paper](https://openaccess.thecvf.com/content/CVPR2022W/CVSports/papers/Scott_SoccerTrack_A_Dataset_and_Tracking_Algorithm_for_Soccer_With_Fish-Eye_CVPRW_2022_paper.pdf)) — [dataset](https://www.kaggle.com/datasets/atomscott/soccertrack/versions/6).
- The sample clip and annotations are **not** MIT-licensed; they follow the dataset's GNU LGPL 3.0 terms (`sample/COPYING`, `sample/COPYING.LESSER`).
- Processing in the sample: video crop and brightness adjustment, player/ball overlays, field-coordinate projection and tactical-map rendering.

## License

- Code (`football_replay.py`) and this documentation: [MIT](LICENSE).
- `sample/` video and annotations: from SoccerTrack v6, GNU LGPL 3.0 (see "Ecosystem and data source").
