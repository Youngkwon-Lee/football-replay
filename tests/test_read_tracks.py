import csv
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import football_replay as fr


CALIBRATION = {
    "pitch_size_m": [105, 68],
    "video_shape": [1000, 500],
    "camera_points": [
        {"image": [0, 0], "pitch": [0, 0]},
        {"image": [999, 0], "pitch": [105, 0]},
        {"image": [999, 499], "pitch": [105, 68]},
        {"image": [0, 499], "pitch": [0, 68]},
    ],
}

HEADER = ["frame", "team", "track_id", "left", "top", "width", "height", "pitch_x", "pitch_y"]


def write_csv(tmp_path, rows, header=HEADER, name="tracks.csv"):
    path = tmp_path / name
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def test_valid_csv_is_parsed_and_projected(tmp_path):
    path = write_csv(tmp_path, [
        [0, "white", "07", 100, 100, 40, 80, "", ""],
        [0, "blue", "03", 200, 150, 40, 80, "50.0", "30.0"],
        [0, "ball", "0", 300, 200, 12, 12, "", ""],
        [1, "white", "07", 105, 100, 40, 80, "", ""],
    ])
    tracks = fr.read_tracks(path, CALIBRATION)

    assert sorted(tracks) == [0, 1]
    assert len(tracks[0]) == 3
    white = next(t for t in tracks[0] if t.team == "white")
    blue = next(t for t in tracks[0] if t.team == "blue")
    ball = next(t for t in tracks[0] if t.team == "ball")
    assert white.pitch is not None
    assert all(math.isfinite(v) for v in white.pitch)
    assert blue.pitch == (50.0, 30.0)
    assert ball.pitch is None  # the ball is only drawn when field coordinates exist


@pytest.mark.parametrize("rows", [
    [[0, "white", "07", 100, 100, 40, 80, "", ""],
     [0, "white", "07", 101, 100, 40, 80, "", ""]],  # duplicate key
    [[-1, "white", "07", 100, 100, 40, 80, "", ""]],  # negative frame
    [[0, "white", "07", 100, 100, 0, 80, "", ""]],  # zero-width box
    [[0, "white", "07", 100, 100, 40, 80, "", ""],
     [1, "white", "07", "nan", 100, 40, 80, "", ""]],  # non-finite box coordinate
    [[0, "white", "07", 100, 100, 40, 80, "nan", ""]],  # non-finite field coordinate
    [[0, "green", "07", 100, 100, 40, 80, "", ""]],  # unknown team
    [[0, "white", "", 100, 100, 40, 80, "", ""]],  # empty track_id
])
def test_invalid_rows_raise(tmp_path, rows):
    path = write_csv(tmp_path, rows)
    with pytest.raises(ValueError):
        fr.read_tracks(path, CALIBRATION)


def test_empty_csv_raises(tmp_path):
    path = write_csv(tmp_path, [])
    with pytest.raises(ValueError):
        fr.read_tracks(path, CALIBRATION)


def test_fewer_than_four_camera_points_raises(tmp_path):
    path = write_csv(tmp_path, [[0, "white", "07", 100, 100, 40, 80, "", ""]])
    config = dict(CALIBRATION, camera_points=CALIBRATION["camera_points"][:3])
    with pytest.raises(ValueError):
        fr.read_tracks(path, config)
