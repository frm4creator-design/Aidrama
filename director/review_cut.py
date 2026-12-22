"""Offline cut validation. A signal check alone cannot authorize publication."""
from pathlib import Path
from producer import scan
from story_logic import check_story
import json, csv, re, argparse, math

def check_edits(rows, length):
    errors=[]
    last=0.
    for i,r in enumerate(rows,1):
        a,b=float(r['in']),float(r['out'])
        if not all(map(math.isfinite,[a,b])) or abs(a-last)>.043 or b<=a:
            errors.append(f'第 {i} 个切点不连续')
        if not r.get('source'):errors.append(f'第 {i} 刀缺少来源')
        last=b
    if abs(length-last)>.043:errors.append('尾镜时间与成片长度不一致')
    return errors

def review(video, seconds, timeline, subtitles, annotated=None):
    info=scan(video,seconds)
    with Path(timeline).open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    info['errors']+=check_edits(rows,seconds)
    caption=Path(subtitles).read_text(encoding='utf-8-sig').strip()
    if not caption:info['errors'].append('未找到马来文字幕')
    prev=0
    for block in re.split(r'\n\s*\n',caption):
        lines=block.splitlines()
        if len(lines)<3 or not re.fullmatch(r'\d\d:[0-5]\d:[0-5]\d,\d{3} --> \d\d:[0-5]\d:[0-5]\d,\d{3}',lines[1]):
            info['errors'].append('字幕时间格式异常')
            continue
        def ts(v):
            h,m,s,ms=map(int,re.split('[:,]',v))
            return h*3600+m*60+s+ms/1000
        a,b=map(ts,lines[1].split(' --> '))
        if a<prev-.002 or b<=a or b>seconds+.05:info['errors'].append('字幕重叠或越界 '+lines[0])
        prev=b
        if any(re.search(r'[^a-zA-Z0-9 ]',s) for s in lines[2:]):info['errors'].append('字幕含标点或非拉丁字符 '+lines[0])
    if annotated is not None:
        logic,_=check_story(annotated)
        info['errors']+=[str(k)+' '+m for k,m in logic]
    else:info['notes'].append('未提供角色知识标注')
    info.update(cuts=len(rows),readyForReview=not info['errors'],canPublish=False)
    return info
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('video',type=Path)
    parser.add_argument('seconds',type=float)
    parser.add_argument('edl',type=Path)
    parser.add_argument('subtitles',type=Path)
    parser.add_argument('--logic',type=Path)
    a=parser.parse_args()
    report=review(a.video,a.seconds,a.edl,a.subtitles,json.loads(a.logic.read_text()) if a.logic else None)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report['readyForReview'] else 1)
