"""Two-pass script editor. No external calls except with --ask-codex."""
import argparse,json
from pathlib import Path
from producer import audit, HERE
import pipeline as ai

def blind(p):
    return [{k:v for k,v in s.items() if k in ('id','start','end','action','expression','super','line','voice','sound')} for s in p['shots']]

def review(p,invoke=ai.invoke):
    guide=(HERE.parent/'.agents/skills/drama-story-editor/SKILL.md').read_text()
    first=invoke(dict(schema=ai.obj(causal=ai.STR,hook3=ai.STR,hook10=ai.STR,empathy=ai.STR,drop=ai.STR,cliff=ai.STR,confusion=ai.STR),
        text=ai.HEADER+'\n你是独立剧本主编。仅盲读。按镜号写首看能复述的因果、第3秒和10秒的问题、共情、划走秒点、尾钩与单纯的困惑。画面描述可能含拍摄注记，不要拿注记当成观众已知的证据。\n'+json.dumps(blind(p),ensure_ascii=False)))
    evidence={k:p.get(k) for k in ('shots','goal','hookText','turn','ending','cliff','continuity','speed','knownBefore','previousCliff','nextOpening','referenceBreakdown')}
    second=invoke(dict(schema=ai.obj(verdict=ai.STR,notes=dict(type='array',items=ai.obj(at=ai.STR,title=ai.STR,body=ai.STR)),reactionEnding=ai.STR,evidenceEnding=ai.STR,revision=ai.STR,blindTest=ai.STR),
        text=ai.HEADER+'\n'+guide+'\n已完成首看。现在交付第二遍。at 必须为提供的镜号。\n'+json.dumps([first,evidence],ensure_ascii=False)))
    if any(n['at'] not in {s['id'] for s in p['shots']} for n in second['notes']):raise ValueError('主编引用了不存在的镜头')
    return dict(first=first,second=second)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('plan',type=Path)
    parser.add_argument('--ask-codex',action='store_true',help='send the script twice to Codex for independent editorial review')
    args=parser.parse_args()
    p=json.loads(args.plan.read_bytes());audit(p)
    print(json.dumps(review(p) if args.ask_codex else blind(p),ensure_ascii=False,indent=2))
