# 축구 선수 트래킹 리플레이

[English](README.md) · 한국어

경기 영상 아래에 같은 순간의 선수·공 위치를 전술 맵으로 그려 주는 렌더러입니다. 예제 영상과 좌표가 들어 있어 내려받아 바로 돌려볼 수 있습니다.

![전술 맵 예시](preview.jpg)

고정 카메라 영상 위에 선수 추적 번호를 표시하고, 같은 프레임의 위치를 전술 맵에 그립니다. 화이트·블루 두 팀은 같은 색으로 두 화면에 표시됩니다. 노란색은 공이고, 선은 최근 2초간의 궤적입니다. 가까이 있는 선수의 번호를 옆으로 옮길 때는 작은 점과 연결선으로 실제 표시 위치를 짚습니다.

## 바로 돌려보기

1. 저장소를 내려받습니다.

   ```sh
   git clone https://github.com/Youngkwon-Lee/football-replay.git
   cd football-replay
   ```

2. [uv](https://docs.astral.sh/uv/)와 libx264가 포함된 FFmpeg가 있으면 아래 한 줄로 실행합니다. Python 패키지는 uv가 실행할 때 받아 옵니다.

   ```sh
   uv run --no-project --with opencv-python-headless --with numpy --with pillow python football_replay.py sample/match.mp4 sample/tracks.csv sample/calibration.json replay.mp4
   ```

3. 같은 폴더에 `replay.mp4`(1080 × 1350, 무음)가 생깁니다.

uv 없이 실행하려면 Python 3.10 이상에 NumPy, OpenCV의 Python 바인딩, Pillow를 설치한 뒤 아래 명령을 씁니다.

```sh
python3 football_replay.py sample/match.mp4 sample/tracks.csv sample/calibration.json replay.mp4
```

글꼴은 `REPLAY_FONT`가 우선이고, 지정하지 않으면 macOS Apple SD 산돌고딕 Neo, `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`, `C:/Windows/Fonts/malgun.ttf`를 차례로 찾습니다. 다른 경로에 한글 글꼴이 있으면 `REPLAY_FONT`에 한글 TTF/TTC/OTF의 전체 경로를 지정하세요. 리눅스에서는 먼저 `fc-list :lang=ko | head`로 글꼴 경로를 찾습니다(경로는 첫 콜론 앞부분).

```sh
REPLAY_FONT=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc python3 football_replay.py sample/match.mp4 sample/tracks.csv sample/calibration.json replay.mp4
```

글꼴을 찾지 못하면 `REPLAY_FONT`를 지정하라는 메시지와 함께 멈춥니다.

## 내 경기 영상에 적용

이 렌더러의 입력은 고정 프레임률 영상, 프레임별 추적 CSV, 같은 카메라의 필드 보정 JSON입니다. 원본 영상만 있으면 선수 검출·추적 또는 수동 주석으로 CSV를 먼저 만들어야 합니다. 팬·틸트·줌이나 컷으로 카메라 구도가 달라지면 구도별로 나누고 각 구간에 맞는 보정을 사용하세요.

- CSV 형식은 `sample/tracks.csv`의 첫 행을 참고하세요. `frame`은 0부터 시작하며 `track_id`는 팀 내에서 선수마다 고유하게 유지합니다. 선수 번호는 두 자리 표시를 권합니다.
- `team`에는 `white`, `blue`, `ball`을 사용합니다. `left,top,width,height`는 원본 해상도에서 측정한 픽셀 단위의 박스입니다. 사라진 선수의 행은 해당 프레임에서 생략하세요.
- `pitch_x,pitch_y`에 미터 좌표가 있으면 그대로 씁니다. 값이 비어 있으면 선수 박스 하단 중앙을 필드 평면에 투영합니다. 공은 공중에 뜰 수 있어서 별도 필드 좌표가 있는 프레임에서만 전술 맵에 표시합니다.
- `sample/calibration.json` 형식으로 원본 해상도, 필드 길이·너비, 좌표가 알려진 경기장 기준점 네 쌍 이상을 입력합니다. 이미지 좌표는 왼쪽 위 기준 픽셀입니다. 필드 좌표의 원점도 전술 맵 왼쪽 위이고, 오른쪽과 아래로 값이 증가합니다. 기준점은 한 직선에 몰리지 않게 경기장에 넓게 분포시킵니다.
- `team_names`는 `white`, `blue` 두 키가 모두 있어야 하는 범례 표시명입니다. `crop_width`는 상단에 표시할 원본 픽셀 폭으로, 화면이 허용하는 범위에서 공을 따라 자릅니다. `credit`은 오른쪽 아래에 표시할 원본 출처입니다. `crop_width`와 `credit`은 선택입니다.

## 어떻게 만들었나

코드는 직접 짜지 않고 AI 코딩 에이전트(GPT-6.2 Astra)에게 원하는 화면을 설명해서 만들었습니다. AI가 만든 부분은 추적 좌표를 105 × 68 m 경기장에 투영하고 전술 맵으로 그리는 렌더러입니다. 예제의 선수 박스와 경기장 기준점은 AI 검출 결과가 아니라 SoccerTrack 연구팀의 공개 주석입니다.

## 사용한 오픈소스

| 이름 | 쓰임 |
|---|---|
| Python 3.10+ | 실행 환경 |
| NumPy | 좌표 계산, 궤적 평활화 |
| OpenCV | 영상 읽기, 호모그래피(화면 좌표 → 경기장 좌표) |
| Pillow | 한글 글자, 선수 표시, 전술 맵 그리기 |
| FFmpeg (libx264) | MP4 인코딩 |
| SoccerTrack v6 | 예제 경기 영상과 선수·공·경기장 주석 (LGPL 3.0 표기) |

## 예제의 좌표와 출처

상단 원본은 SoccerTrack v6의 와이드뷰 `F_20200220_1_0000_0030`입니다. 두 팀의 00–10은 데이터셋의 추적 ID입니다. 선수 박스와 필드 기준점은 연구팀의 공개 주석을 사용했습니다. 하단의 선수 위치는 와이드뷰의 발밑 좌표를 105 × 68 m 필드에 투영한 추정값입니다. 연속된 선수 좌표에는 짧은 가중 평균을 적용해 발 움직임에 따른 떨림을 줄였습니다. 노란 공의 필드 위치에는 같은 플레이의 드론 주석을 사용했습니다. 두 공개 클립은 재생 프레임률이 달라 같은 동작의 프레임 번호를 대응시켰습니다. 공중에 있는 공의 표시는 2차원 근사입니다.

가공한 내용은 영상 크롭·밝기 조정, 선수와 공 표시, 필드 좌표 변환과 전술 맵 렌더링입니다. 예제 원본 영상과 원본 데이터에서 변환한 추적 좌표를 함께 담았습니다. 데이터셋 배포 페이지가 표시하는 라이선스는 GNU LGPL 3.0입니다. 관련 문서는 `sample/COPYING.LESSER` 및 `sample/COPYING`에 있습니다.

- Atom Scott, Ikuma Uchida, Masaki Onishi, Yoshinari Kameda, Kazuhiro Fukui, Keisuke Fujii. *SoccerTrack: A Dataset and Tracking Algorithm for Soccer With Fish-Eye and Drone Videos*. CVPR Workshops, 2022. [논문](https://openaccess.thecvf.com/content/CVPR2022W/CVSports/papers/Scott_SoccerTrack_A_Dataset_and_Tracking_Algorithm_for_Soccer_With_Fish-Eye_CVPRW_2022_paper.pdf)
- 원본 경기 영상, 선수·공 박스, 카메라 보정 기준점. [SoccerTrack v6](https://www.kaggle.com/datasets/atomscott/soccertrack/versions/6)

## 라이선스

- 코드(`football_replay.py`)와 이 문서는 [MIT 라이선스](LICENSE)입니다. 자유롭게 쓰고 고치고 배포할 수 있습니다.
- `sample/`의 영상과 주석은 MIT가 아닙니다. SoccerTrack v6에서 온 자료이며 위 "예제의 좌표와 출처"의 조건(GNU LGPL 3.0 표기)을 따릅니다.
