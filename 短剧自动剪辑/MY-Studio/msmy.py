"""Role-sensitive spoken Malay guidance. No model training or remote access."""
import re

TRIGGER=re.compile(r'马来(?:文|语|话)|巴生谷|(?<![a-z])(?:bahasa (?:malaysia|melayu)|bm|ms[-_]my|malay|melayu)(?![a-z])',re.I)

def dialogue_guide(p):
    brief=' '.join(str(p.get(k,'') or '') for k in ('brief','bible','direction'))
    if p.get('demo') or not TRIGGER.search(brief):
        return ''
    return (
        '只对指定的马来语段落使用以下提示。先锁定地区、角色年龄、听话人和相互称呼。'
        '巴生谷口语可用 tak/nak/dah/ni/tu/je。陌生人或工作试 saya 和适当职称，'
        '好友试 aku/kau，伴侣按既有习惯，不强求 abang 或英语。'
        '区分真询问 ke 与预期确认 kan，不能给每句硬加 lah。'
        '按关系选词，例如熟人提醒 weh，事情露馅 kantoi，让人久等 sidai，'
        '装腔 poyo，受刺激 koyak，熟人反问 asal，请客 payung。'
        '直播的 pin、live、mic 可按人物习惯保留。不要堆叠俚语，不将短信缩写交给配音。'
        '保留同一角色跨集称谓。句中切换语言要有动机。仅现场说话者开口，屏幕文字不自动配音。'
        '如有其他方言要求，优先按指定地区，标出需要本地试读的地方。'
    )
