"""Flag audition and visual checks. Never infer an accent or lip-sync score from text."""
import re

RISK = re.compile(r"\b(taip|kahwin|tandatangan|ringgit|disember|refund|IC|fon)\b", re.I)
PHONE = re.compile(r"手机|电话|免提|来电|接听|听筒|"
                   r"\b(phones?|smartphones?|call|mobile|speakerphone|telefon|speaker|fon)\b",re.I)
FILLER = re.compile(r"\b(seperti yang anda sedia maklum|tidak dapat dinafikan bahawa|"
                    r"pada hakikatnya|sebagaimana yang kita semua tahu)\b",re.I)

def script_notes(row):
    text=row.get('line') or ''
    if FILLER.search(text):
        yield '台词像书面说明','保留称谓、否定和证据，试读一句角色当下会说的话'
    if len(text.split())>15:
        yield '长句需试读','在自然换气处留反应，区分紧迫语气和解释剧情'
    if RISK.search(text):
        words=', '.join(dict.fromkeys(m.group() for m in RISK.finditer(text)))
        yield '听审词 '+words,'先关画面听完整句，再核对重音、闭唇和尾音'

def requirements(row):
    if row.get('line'):
        yield 'pronunciation','发音','听写原句，留意缩读、拼接、尾音和名字'
        if row.get('voice')=='现场':
            yield 'sync','口型','核对首字、闭唇、末字和说话者，复看接话人'
        else:
            yield 'source','声源','核实设备声、画外声和画内反应，避免听者跟读'
    context=' '.join(str(row.get(key) or '') for key in ('line','action','framing','transition','asset'))
    if row.get('handset') or PHONE.search(context):
        yield 'handset','手机','逐帧比对屏幕朝向、听筒、来电、持机手、视线和肩线，复看接听到回答之间的跳接'

def pending_checks(plan,digest):
    """Attach sign-off evidence to one media revision and shot ID."""
    report=plan.get('speechReview')
    if not isinstance(report,dict) or not digest or report.get('sha256')!=digest:
        report={}
    rows=report.get('shots')
    for row in plan['shots']:
        data=rows.get(row['id']) if isinstance(rows,dict) else None
        for key,title,action in requirements(row):
            evidence=data.get(key) if isinstance(data,dict) else None
            if (isinstance(evidence,dict) and evidence.get('passed') is True
                    and isinstance(evidence.get('note'),str) and evidence['note'].strip()):
                continue
            yield row['id'],f"{row['start']:.2f}s {title}尚未确认",action
