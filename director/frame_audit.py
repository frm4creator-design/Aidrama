"""Local, constant-frame-rate shot and freeze analysis. No media leaves the machine."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import subprocess as sp
import numpy as np
from PIL import Image, ImageDraw


def events(delta, fps, limit=0.35):
    """Differences are indexed by the incoming frame. Intervals are half-open."""
    cuts, stills, start = [0], [], None
    for i in range(1, len(delta)):
        if delta[i] < limit:
            if start is None:
                start = i - 1
        elif start is not None:
            if i - start >= round(0.25 * fps):
                stills.append([start, i])
            start = None
        if delta[i] > 13:
            context = delta[max(1, i-6):i] + delta[i+1:i+7]
            if delta[i] > max(13, 3.0 * np.median(context or [0])) and delta[i] == max(delta[max(0, i-2):i+3]):
                if i - cuts[-1] >= 3:
                    cuts.append(i)
    if start is not None and len(delta)-start >= round(.25*fps):
        stills.append([start, len(delta)])
    return cuts, stills


def probe(path):
    streams = json.loads(sp.check_output(['ffprobe', '-v','error', '-of','json',
        '-show_entries','stream=codec_type,avg_frame_rate,r_frame_rate,nb_frames',path]))['streams']
    v = next(s for s in streams if s['codec_type']=='video')
    fps = float(Fraction(v['avg_frame_rate']))
    if abs(fps-float(Fraction(v['r_frame_rate']))) > .001:
        raise ValueError('Variable frame rate. Convert to CFR before auditing.')
    return fps, int(v.get('nb_frames',0)), any(s['codec_type']=='audio' for s in streams)


def analyze(path, dest, board=False):
    dest = Path(dest)
    dest.mkdir(exist_ok=True, parents=True)
    fps, count, sound = probe(path)
    common = ['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path)]
    audio = np.frombuffer(sp.check_output(common+['-vn','-ac','1','-ar','16000','-f','f32le','-']),dtype='<f4') if sound else []
    dims = (90,160)
    size = dims[0]*dims[1]*3
    delta, full, level, light, keys = [], [], [], [], []
    with sp.Popen(common+['-an','-vf','scale=90:160:flags=area','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'], stdout=sp.PIPE) as p:
        while True:
            block = p.stdout.read(size)
            if not block:
                break
            i = len(delta)
            if board:
                keys.append(block)
            rgb = np.frombuffer(block,dtype='uint8').reshape(160,90,3)
            frame = rgb.astype(np.float32) @ np.array([.299,.587,.114],np.float32)
            light.append(round(float(frame.mean()),2))
            diff = abs(frame-prev) if i else frame*0
            prev = frame
            delta.append(round(float(diff[10:119,4:-4].mean()),3))
            full.append(round(float(diff.mean()),3))
            segment = audio[round(i*16000/fps):round((i+1)*16000/fps)]
            level.append(round(10*np.log10(max(float(np.mean(segment**2)),1e-10)),1) if len(segment) else None)
        if p.wait():
            raise RuntimeError('Decode failed')
    n = len(delta)
    if not n or (count and count != n):
        raise ValueError(f'Unexpected decoded frame count {n}/{count}')
    cuts, stills = events(delta, fps)
    bounds = list(zip(cuts,cuts[1:]+[n]))
    lengths = [(b-a)/fps for a,b in bounds]
    with (dest/'frames.csv').open('w',newline='') as f:
        w = csv.writer(f)
        w.writerow(['frame','sec','diff_core','diff_full','mean_luma','mono_dbfs','cut_candidate'])
        flags = set(cuts)
        w.writerows((i,round(i/fps,5),delta[i],full[i],light[i],level[i],int(i in flags)) for i in range(n))
    with (dest/'shots.csv').open('w',newline='') as f:
        w = csv.writer(f)
        w.writerow(['shot','in_frame','out_exclusive','start_s','end_s','duration_s','peak_frame_rms_dbfs'])
        for j,(a,b) in enumerate(bounds,1):
            w.writerow([j,a,b,round(a/fps,4),round(b/fps,4),round((b-a)/fps,4),max((v for v in level[a:b] if v is not None),default=None)])
    if board:
        grid = Image.new('RGB',(90*10,177*((len(bounds)+9)//10)),(16,19,23))
        d = ImageDraw.Draw(grid)
        for j,(a,b) in enumerate(bounds):
            x,y = j%10*90,j//10*177
            grid.paste(Image.frombytes('RGB',dims,keys[(a+b-1)//2]),(x,y))
            d.text((x+1,y+160),f'{j+1}  {a/fps:.2f}',fill='white')
        grid.save(dest/'review.jpg',quality=89)
    result = dict(frames=n,fps=fps,seconds=round(n/fps,4),shots=len(cuts),
                  median=round(float(np.median(lengths)),3),stills=stills,
                  lt1=sum(t<1 for t in lengths),ge3=sum(t>=3 for t in lengths),
                  first_cut=round(lengths[0],3),last_shot=round(lengths[-1],3))
    (dest/'summary.json').write_text(json.dumps(result,indent=2))
    return result


def check_holds(rows, fps, spans=()):
    """Check continuous motion by default. Two holds are supported for archive review."""
    n = len(rows)
    if not n or len(spans) not in (0, 2) or fps <= 0:
        raise ValueError('Need zero or two holds and a nonempty CFR scan')
    mask = np.zeros(n, dtype=bool)
    issues = []
    if spans and (spans[0][1] > spans[1][0] or spans[1][1] != n):
        issues.append('holds overlap or the second hold does not end on the last frame')
    changes = np.asarray([float(r['diff_full']) for r in rows])
    if not np.isfinite(changes).all() or any(int(r['frame']) != i for i,r in enumerate(rows)):
        raise ValueError('Invalid or incomplete frame data')
    for a,b in spans:
        if not (0 <= a < b <= n) or b-a != round(fps):
            issues.append(f'invalid one-second interval {a}..{b}')
            continue
        mask[a:b] = True
        if max(changes[a+1:b],default=0) > .25:
            issues.append(f'visible change inside hold at {a}')
    # Very low movement is a review lead. It is not proof of dropped frames.
    start = None
    for i in range(1, n+1):
        if i < n and not mask[i] and not mask[i-1] and changes[i] < .055:
            if start is None:
                start = i-1
        elif start is not None:
            if i-start >= max(4, round(fps*.2)):
                issues.append(f'inspect possible stall [{start}, {i})')
            start = None
    return issues


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('file',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--board',action='store_true',help='Local shot thumbnails for manual review')
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--reference',action='store_true',help='Report only, for study material')
    mode.add_argument('--holds',type=Path,help='Archive only, JSON file containing {"holds":[[start,end],[start,end]]} in frames, exclusive ends')
    args = ap.parse_args()
    stats = analyze(args.file,args.output,args.board)
    print(json.dumps(stats))
    if not args.reference:
        intervals = json.loads(args.holds.read_text())['holds'] if args.holds else []
        with (args.output/'frames.csv').open() as f:
            errors = check_holds(list(csv.DictReader(f)),stats['fps'],intervals)
        (args.output/'holds.json').write_text(json.dumps(dict(holds=intervals,issues=errors)))
        if errors:
            raise SystemExit(' | '.join(errors))
