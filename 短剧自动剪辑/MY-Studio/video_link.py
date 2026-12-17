"""Typed Higgsfield bridge for LAYAR. Live tests only use estimate and reads."""
from chatcut_link import LinkError,editor,ROOT,safe_message
import json, math

def request(c,name,params):
    if name not in ('balance','estimate_video_cost','jobs_wait','generate_video','show_generation_by_ids','media_upload','media_confirm'):
        raise LinkError("不支持的生成工具")
    if name=="generate_video" and list(params.get('params',{}))!=["ref"]:
        raise LinkError("仅接受报价引用")
    response=c.rpc('mcpServer/tool/call',threadId=c.tid,server='codex_apps',tool='higgsfield.'+name,arguments=params)
    raw=next((x['text'] for x in response.get('content',[]) if x['type']=='text'),'')
    if response.get('isError'):raise LinkError('Higgsfield '+name+' '+safe_message(raw))
    d=response.get('structuredContent')
    if not d:
        try:d=json.JSONDecoder().raw_decode(raw)[0]
        except ValueError:raise LinkError("未读到结果 "+name)
    if not isinstance(d,dict) or d.get('error'):raise LinkError("上游拒绝 "+name)
    return d
def estimate(c,params):
    q=request(c,'estimate_video_cost',dict(params=params,context="Estimate one preplanned film shot only, without a media order."))
    fee=q.get("cost",{}).get("credits_exact")
    if not isinstance(fee,(int,float)) or not math.isfinite(fee) or fee<0:raise LinkError("无有效精确报价")
    if any('role' not in k for k in q.get('adjustments',{})):raise LinkError('生成规格发生变化，暂停')
    return round(fee,4),q.get("quote_ref")
