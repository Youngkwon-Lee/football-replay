"""Render a fixed-camera soccer clip and its annotated tracks as a synchronized replay."""
import argparse
import csv
import json
import math
from collections import defaultdict, deque
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import os
import subprocess
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1350
VIDEO_TOP, VIDEO_H = 80, 476
FIELD_X, FIELD_Y, FIELD_W = 48, 653, 984
BG = '#101916'
PAPER = '#f1f3e8'
MUTED = '#a0ada3'
RGB = {'blue': (133, 179, 255), 'white': (246, 246, 228), 'ball': (255, 191, 49)}
KOREAN_FONT = None
MONO_FONT = None

def choose_font(paths):
    return next((str(p) for p in paths if p and Path(p).is_file()), None)

def setup_fonts():
    global KOREAN_FONT, MONO_FONT
    KOREAN_FONT = choose_font([os.environ.get('REPLAY_FONT'), '/System/Library/Fonts/AppleSDGothicNeo.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 'C:/Windows/Fonts/malgun.ttf'])
    MONO_FONT = choose_font(['/System/Library/Fonts/Menlo.ttc', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
                            'C:/Windows/Fonts/consola.ttf', KOREAN_FONT])
    if not KOREAN_FONT:
        raise ValueError('한글 글꼴의 전체 경로를 REPLAY_FONT 환경 변수에 지정하세요.')

@lru_cache(maxsize=48)
def font(size, bold=False, mono=False):
    path = MONO_FONT if mono else KOREAN_FONT
    index = (6 if bold else 3) if path.endswith('AppleSDGothicNeo.ttc') else 0
    return ImageFont.truetype(path, size, index=index)

def rgb_frame(image):
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)

def bgr(team):
    return RGB[team][::-1]

@dataclass
class Track:
    team: str
    number: str
    box: tuple
    pitch: tuple | None

    @property
    def key(self):
        return self.team, self.number

def read_tracks(path, config):
    image = np.float64([point['image'] for point in config['camera_points']])
    pitch = np.float64([point['pitch'] for point in config['camera_points']])
    if len(image) < 4:
        raise ValueError('서로 다른 비공선 기준점이 4개 이상 필요합니다.')
    homography, _ = cv2.findHomography(image, pitch)
    if homography is None or not np.isfinite(homography).all():
        raise ValueError('필드 보정 행렬을 계산할 수 없습니다.')
    tracks = defaultdict(list)
    seen = set()
    with path.open(encoding='utf-8-sig', newline='') as file:
        for row in csv.DictReader(file):
            frame, team, number = int(row['frame']), row['team'], row['track_id']
            key = frame, team, number
            box = tuple(float(row[k]) for k in ('left', 'top', 'width', 'height'))
            if frame < 0 or key in seen or team not in RGB or not number or not np.isfinite(box).all() or min(box[2:]) <= 0:
                raise ValueError(f'잘못된 추적 행: {key}')
            seen.add(key)
            x,y,w,h = box
            xy = None
            if row.get('pitch_x') or row.get('pitch_y'):
                xy = float(row['pitch_x']), float(row['pitch_y'])
            elif team != 'ball':
                q = homography @ (x+w/2, y+h, 1)
                if abs(q[2]) > 1e-8:
                    xy = q[0]/q[2], q[1]/q[2]
            if xy is not None and not np.isfinite(xy).all():
                raise ValueError(f'유한하지 않은 좌표: {key}')
            tracks[frame].append(Track(team, number, box, xy))
    if not tracks:
        raise ValueError('추적 CSV가 비어 있습니다.')
    return tracks

def smooth_player_positions(tracks, fps):
    """Reduce bounding-box foot jitter within each uninterrupted player track."""
    by_player = defaultdict(list)
    for frame, rows in sorted(tracks.items()):
        for item in rows:
            if item.team != 'ball' and item.pitch is not None:
                by_player[item.key].append((frame, item))
    radius = max(1, round(fps*.16))
    kernel = np.arange(1, radius+2, dtype=float)
    kernel = np.r_[kernel, kernel[-2::-1]]
    kernel /= kernel.sum()
    for entries in by_player.values():
        frames = [entry[0] for entry in entries]
        breaks = np.flatnonzero(np.diff(frames) != 1) + 1
        for segment in np.split(np.arange(len(entries)), breaks):
            coordinates = np.array([entries[i][1].pitch for i in segment])
            filtered = np.stack([np.convolve(np.pad(axis,radius,mode='edge'),kernel,'valid') for axis in coordinates.T],axis=1)
            for i, point in zip(segment, filtered):
                entries[i][1].pitch = tuple(point)

def camera_path(tracks, n, width, height, crop_w, fps):
    crop_w = min(width, height * W / VIDEO_H, crop_w)
    crop_h = crop_w * VIDEO_H / W
    # For a full-width view keep the vertical composition centered as well.
    if crop_w >= width - 1:
        return np.tile([0, (height-crop_h)/2], (n,1)), crop_w, crop_h
    centers = np.full((n,2), np.nan)
    for i, items in tracks.items():
        if not 0 <= i < n:
            raise ValueError(f'영상 범위를 벗어난 프레임 번호: {i}')
        ball = next((t for t in items if t.team=='ball'), None)
        people = [t for t in items if t.team!='ball']
        if not people and not ball:
            continue
        spots = np.array([(t.box[0]+t.box[2]/2,t.box[1]+t.box[3]/2) for t in people]) if people else np.empty((0,2))
        if ball:
            x,y,w,h = ball.box
            center = np.array([x+w/2,y+h/2])
            nearby = spots[np.abs(spots[:,0]-center[0]) < crop_w*.42] if len(spots) else spots
            if len(nearby):
                ball_y = center[1]
                group = np.median(nearby,axis=0)
                center = center*.78 + group*.22
                center[1] = np.clip(group[1], ball_y-crop_h*.36, ball_y+crop_h*.40)
        else:
            center = np.median(spots,axis=0)
        centers[i] = center
    time = np.arange(n)
    for axis in (0,1):
        present = np.isfinite(centers[:,axis])
        if not present.any():
            raise ValueError('화면 중심을 결정할 위치가 없습니다.')
        centers[:,axis] = np.interp(time,time[present],centers[present,axis])
    radius=max(1,round(fps*.75))
    kernel=np.exp(-.5*(np.arange(-radius,radius+1)/(radius/2.5))**2)
    kernel/=kernel.sum()
    centers=np.stack([np.convolve(np.pad(a,radius,mode='edge'),kernel,mode='valid') for a in centers.T],axis=1)
    origins=centers-np.array([crop_w*.50,crop_h*.53])
    return np.clip(origins,[0,0],[width-crop_w,height-crop_h]),crop_w,crop_h

class Pitch:
    def __init__(self, length, width):
        self.length, self.width = length,width
        self.scale = min(FIELD_W/length, 635/width)
        self.left = (W-length*self.scale)/2
        self.top = FIELD_Y + (635-width*self.scale)/2
    def point(self, x, y):
        return round(self.left+x*self.scale),round(self.top+y*self.scale)
    def base(self, config):
        base=Image.new('RGB',(W,H),BG)
        d=ImageDraw.Draw(base)
        # Half-pitch emblem next to the title.
        d.rounded_rectangle((32,23,76,57),radius=4,outline=PAPER,width=2)
        d.line((54,23,54,57),fill=PAPER,width=2)
        d.ellipse((48,34,60,46),outline=PAPER,width=2)
        d.text((93,41),'축구 선수 트래킹',font=font(36,True),fill=PAPER,anchor='lm')
        d.text((876,41),'경과 시간',font=font(20),fill=MUTED,anchor='rm')
        d.text((38,604),'전술 맵',font=font(36,True),fill=PAPER,anchor='lm')
        d.text((180,605),'최근 2초 이동 궤적',font=font(21),fill=MUTED,anchor='lm')
        legends=[('blue',config['team_names']['blue']),('white',config['team_names']['white']),('ball','공')]
        right=1042
        for team,word in reversed(legends):
            length=round(d.textlength(word,font=font(22,True)))
            d.text((right,605),word,font=font(22,True),fill=PAPER,anchor='rm')
            dot=right-length-19
            d.ellipse((dot-7,598,dot+7,612),fill=RGB[team])
            right=dot-32
        d.line((38,635,W-38,635),fill='#344038')
        L,B=self.length,self.width
        x1,y1=self.point(0,0);x2,y2=self.point(L,B)
        for k in range(12):
            d.rectangle((self.point(L*k/12,0),self.point(L*(k+1)/12,B)),fill=('#213e32','#244235')[k%2])
        ink='#95ab99'
        def rect(a,b,c,e): d.rectangle((self.point(a,b),self.point(c,e)),outline=ink,width=2)
        def line(a,b,c,e): d.line((self.point(a,b),self.point(c,e)),fill=ink,width=2)
        def oval(x,y,r,c):
            xx,yy=self.point(x,y)
            d.ellipse((xx-r,yy-r,xx+r,yy+r),fill=c)
        def arc(x,y,r,lo,hi):
            pts=[self.point(x+r*math.cos(a),y+r*math.sin(a)) for a in np.linspace(lo,hi,100)]
            d.line(pts,fill=ink,width=2)
        rect(0,0,L,B);line(L/2,0,L/2,B)
        arc(L/2,B/2,9.15,0,2*math.pi);oval(L/2,B/2,3,ink)
        for direction in (0,1):
            def sx(x): return L-x if direction else x
            for depth,span in [(16.5,40.32),(5.5,18.32)]:
                rect(min(sx(0),sx(depth)),(B-span)/2,max(sx(0),sx(depth)),(B+span)/2)
            oval(sx(11),B/2,3,ink)
            ang=math.acos(5.5/9.15)
            mid=math.pi*direction
            arc(sx(11),B/2,9.15,mid-ang,mid+ang)
            # Goal frames and one-metre corner arcs.
            rect(min(sx(-1.7),sx(0)),(B-7.32)/2,max(sx(-1.7),sx(0)),(B+7.32)/2)
            for cy in (0,B):
                quadrant=(0 if cy==0 else -math.pi/2) if direction==0 else (math.pi/2 if cy==0 else math.pi)
                arc(sx(0),cy,1,quadrant,quadrant+math.pi/2)
        d.text((38,1320),'숫자 = 추적 ID',font=font(19),fill=MUTED,anchor='lm')
        d.text((1041,1320),config.get('credit',''),font=font(19),fill=MUTED,anchor='rm')
        return rgb_frame(base)

@lru_cache(maxsize=256)
def chip(text, team):
    f=font(17,True,mono=True)
    box=f.getbbox(text)
    width=max(34,box[2]-box[0]+14)
    im=Image.new('RGB',(width,25),RGB[team]);d=ImageDraw.Draw(im)
    d.text((width//2,12),text,font=f,fill='#101a1a',anchor='mm',stroke_width=0)
    return rgb_frame(im)

def label_boxes(canvas, items, origin, crop_w, crop_h):
    x0,y0=origin; sx,sy=W/crop_w,VIDEO_H/crop_h
    tags=[]
    for t in items:
        x,y,w,h=t.box
        cx=(x+w/2-x0)*sx
        top=VIDEO_TOP+(y-y0)*sy
        bot=VIDEO_TOP+(y+h-y0)*sy
        if not (3<cx<W-3 and top<VIDEO_TOP+VIDEO_H-4 and bot>VIDEO_TOP+3):
            continue
        color=bgr(t.team)
        if t.team=='ball':
            px,py=round(cx),round((top+bot)/2)
            if VIDEO_TOP+16<py<VIDEO_TOP+VIDEO_H-16:
                cv2.circle(canvas,(px,py),12,(35,43,39),3,cv2.LINE_AA)
                cv2.circle(canvas,(px,py),12,color,2,cv2.LINE_AA)
            continue
        l=max(2,round((x-x0)*sx-2));r=min(W-3,round((x+w-x0)*sx+2))
        a=max(VIDEO_TOP+2,round(top-2));b=min(VIDEO_TOP+VIDEO_H-3,round(bot+1))
        if b-a<5 or r-l<4: continue
        arm=min(8,(r-l)//2,(b-a)//2)
        for xx,dx in [(l,1),(r,-1)]:
            for yy,dy in [(a,1),(b,-1)]:
                pts=np.int32([(xx+dx*arm,yy),(xx,yy),(xx,yy+dy*arm)])
                cv2.polylines(canvas,[pts],False,(28,37,31),3,cv2.LINE_AA)
                cv2.polylines(canvas,[pts],False,color,1,cv2.LINE_AA)
        tags.append((a,round(cx),t))
    used=[]
    for a,cx,t in sorted(tags,key=lambda entry:(entry[0],entry[1])):
        badge=chip(t.number,t.team);bh,bw=badge.shape[:2]
        x=int(np.clip(cx-bw/2,3,W-bw-3));y=max(VIDEO_TOP+2,a-bh-3)
        for _ in range(5):
            if not any(x<r+2 and x+bw>l-2 and y<b+2 and y+bh>top-2 for l,top,r,b in used): break
            if y-bh-3<VIDEO_TOP:break
            y-=bh+3
        used.append((x,y,x+bw,y+bh))
        if y+bh<a-4:cv2.line(canvas,(cx,y+bh),(cx,a),bgr(t.team),1,cv2.LINE_AA)
        canvas[y:y+bh,x:x+bw]=badge

def pitch_tracks(canvas, pitch, items, history, frame, fps):
    visible=[]
    for t in items:
        if t.pitch is None:continue
        x,y=t.pitch
        if not (-1.5<=x<=pitch.length+1.5 and -1.5<=y<=pitch.width+1.5):continue
        px=pitch.point(x,y)
        trail=history[t.key]
        if trail and trail[-1][0]!=frame-1:trail.clear()
        trail.append((frame,px))
        visible.append((t,px))
        pts=list(trail)[::3]
        if pts and pts[-1][0]!=frame:pts.append((frame,px))
        for (i,p1),(j,p2) in zip(pts,pts[1:]):
            alpha=.12+.66*max(0,1-(frame-j)/(fps*2))
            tint=tuple(round(v*alpha+base*(1-alpha)) for v,base in zip(bgr(t.team),(49,64,35)))
            cv2.line(canvas,p1,p2,tint,3 if t.team=='ball' else 2,cv2.LINE_AA)
    used=[]
    for t,loc in sorted(visible,key=lambda item:item[0].team=='ball'):
        x,y=loc;cl=bgr(t.team)
        if t.team=='ball':
            cv2.circle(canvas,loc,9,(22,33,27),-1,cv2.LINE_AA)
            cv2.circle(canvas,loc,7,cl,-1,cv2.LINE_AA)
            cv2.circle(canvas,loc,3,(244,255,255),-1,cv2.LINE_AA)
            continue
        candidates=[(0,0),(0,-25),(0,25),(23,0),(-23,0),(21,-18),(-21,18),(22,20),(-21,-20)]
        delta=next(((dx,dy) for dx,dy in candidates if all((x+dx-i)**2+(y+dy-j)**2>=26**2 for i,j in used)),(0,0))
        pos=x+delta[0],y+delta[1];used.append(pos)
        if pos!=loc:
            cv2.line(canvas,loc,pos,cl,2,cv2.LINE_AA);cv2.circle(canvas,loc,3,cl,-1,cv2.LINE_AA)
        cv2.circle(canvas,pos,14,(25,36,30),-1,cv2.LINE_AA)
        cv2.circle(canvas,pos,12,cl,-1,cv2.LINE_AA)
        txt=t.number
        fontscale=min(.40,.79/max(len(txt),1))
        (tw,th),_=cv2.getTextSize(txt,cv2.FONT_HERSHEY_DUPLEX,fontscale,1)
        cv2.putText(canvas,txt,(pos[0]-tw//2,pos[1]+th//2+1),cv2.FONT_HERSHEY_DUPLEX,fontscale,(27,36,31),1,cv2.LINE_AA)

def display_clock(frame,canvas,fps):
    tenths=math.floor(frame*10/fps+1e-8)
    seconds=tenths//10
    text=f'{int(seconds)//60:02}:{int(seconds)%60:02}.{tenths%10}'
    cv2.putText(canvas,text,(899,51),cv2.FONT_HERSHEY_DUPLEX,1.02,(228,241,233),1,cv2.LINE_AA)

def render(args):
    setup_fonts();cv2.setNumThreads(1)
    config=json.loads(args.calibration.read_text(encoding='utf-8'))
    tracks=read_tracks(args.tracks,config)
    cam=cv2.VideoCapture(str(args.video))
    if not cam.isOpened():raise ValueError(f'영상을 열 수 없습니다: {args.video}')
    width,height=[int(cam.get(k)) for k in (cv2.CAP_PROP_FRAME_WIDTH,cv2.CAP_PROP_FRAME_HEIGHT)]
    n=int(cam.get(cv2.CAP_PROP_FRAME_COUNT));fps=cam.get(cv2.CAP_PROP_FPS)
    if n<1 or fps<=0 or not np.isfinite(fps):raise ValueError('고정 프레임률 영상이 필요합니다.')
    if [width,height]!=config['video_shape']:raise ValueError('보정 파일의 해상도와 영상 해상도가 다릅니다.')
    if max(tracks)>=n:raise ValueError('CSV의 프레임 번호가 영상 범위를 벗어납니다.')
    smooth_player_positions(tracks, fps)
    pitch=Pitch(*config['pitch_size_m']);background=pitch.base(config)
    origins,crop_w,crop_h=camera_path(tracks,n,width,height,config.get('crop_width',width),fps)
    out=args.output.resolve()
    if out.exists():raise FileExistsError(f'이미 있는 파일입니다: {out}')
    lut=np.uint8(np.round((np.arange(256)/255)**.87*255))
    history=defaultdict(lambda:deque(maxlen=round(fps*2)+1))
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        dest=Path(tmp)/'render.mp4'
        cmd=['ffmpeg','-hide_banner','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}',
            '-r',f'{fps:.9f}','-i','-','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','17',
            '-pix_fmt','yuv420p','-movflags','+faststart','-metadata','comment='+config.get('credit',''),str(dest)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
            try:
                for i in range(n):
                    ok,im=cam.read()
                    if not ok:raise OSError(f'프레임 {i} 디코딩 실패')
                    x,y=map(round,origins[i]);cw,ch=round(crop_w),round(crop_h)
                    crop=im[y:y+ch,x:x+cw]
                    canvas=background.copy()
                    canvas[VIDEO_TOP:VIDEO_TOP+VIDEO_H]=cv2.LUT(cv2.resize(crop,(W,VIDEO_H),interpolation=cv2.INTER_LINEAR),lut)
                    items=tracks.get(i,[])
                    label_boxes(canvas,items,(x,y),cw,ch)
                    pitch_tracks(canvas,pitch,items,history,i,fps)
                    display_clock(i,canvas,fps)
                    enc.stdin.write(memoryview(canvas))
                enc.stdin.close()
                if enc.wait()!=0:raise RuntimeError('FFmpeg 인코딩 실패')
            finally:
                cam.release()
                if enc.stdin and not enc.stdin.closed:enc.stdin.close()
        # Hard link is exclusive: a concurrently created result is never replaced.
        os.link(dest,out)
    print(f'{n} frames, {fps:g} fps, {out}')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('tracks',type=Path)
    parser.add_argument('calibration',type=Path)
    parser.add_argument('output',type=Path)
    render(parser.parse_args())
