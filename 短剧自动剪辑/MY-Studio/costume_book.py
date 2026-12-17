"""Build a self-contained continuity board and a CSV from the same season data."""
from html import escape as h
import csv,base64,zipfile
from pilot_lock import TARGET,D,COSTUMES,ROOT,read
from wardrobe import index
from casting import digest

COSTUME_DIR=ROOT/'服装参考'/TARGET/'v1'
CSV=D/'40集服装与连续性.csv'

def build():
    ed=read(D/'角色与剧本锁定清单.json')
    plan=ed['wardrobe']
    people=plan['people']
    names=index(plan)
    gallery=[]
    for person in people[:2]:
        looks=person['looks']
        gallery.append('<article class="gallery"><h2>'+h(person['name'])+'</h2>')
        for i in (0,3):
            page=looks[i:i+3]
            codes=[x['code'] for x in page]
            fname=codes[0]+'-'+codes[-1]+'.png'
            file=COSTUME_DIR/fname
            assert digest(file)==ed['art'][fname]
            src=base64.b64encode(file.read_bytes()).decode()
            gallery.append(f'<img width="1536" height="1024" alt="{person["name"]} {", ".join(codes)}" src="data:image/png;base64,{src}"><div class="labels">')
            for code in codes:
                uses=' · '.join(str(r['ep']) for r in plan['schedule'] if code in r['wear'])
                usage='EP '+uses if uses else '备用'
                gallery.append(f'<div id="{code}"><b>{code}</b> {h(names[code][1])}<small>{usage}</small></div>')
            gallery.append('</div>')
        gallery.append('</article>')
    supporting=[]
    for person in people[2:]:
        supporting.append('<div><h3>'+h(person['name'])+'</h3>'+''.join(f'<p id="{item["code"]}"><b>{item["code"]}</b> {h(item["clothes"])}</p>' for item in person['looks'])+'</div>')
    blocks=[]
    parts=ed['chapters']
    choices=[]
    with CSV.open('w',newline='',encoding='utf-8-sig') as dest:
        out=csv.writer(dest)
        out.writerow(['集数','剧情日期','场景','换日提示','出镜人物与造型','照片专用','配饰与动作连续性','分集剧情'])
        for j,part in enumerate(parts):
            first=part['first'];end=parts[j+1]['first']-1 if j+1<len(parts) else 40
            span=f'{first:02d}–{end:02d}' if end>first else f'{first:02d}'
            choices.append(f'<option value="d{first}">EP {span}　{part["title"]}</option>')
            blocks.append(f'<section id="d{first}" class="day"><div class="dayHead"><small>{part["day"]}　/　EP {span}</small><h2>{part["title"]}</h2><p>{plan["schedule"][first-1]["change"]}</p></div><div>')
            for n in range(first,end+1):
                s=plan['schedule'][n-1]
                beat=ed['allEpisodes'][n-1]['text']
                wardrobe=' / '.join(c+' '+names[c][0]+' '+names[c][1] for c in s['wear'])
                photo=s.get('photo','')
                out.writerow([n,s['day'],s['scene'],s['change'],wardrobe,photo,s['detail'],beat])
                badges=''.join(f'<a class="tag" href="#{c}">{c}　{h(names[c][0])}</a>' for c in s['wear'])
                blocks.append(f'<article class="episode" id="ep{n}"><div><b>{n:02d}</b>　{h(s["scene"])}</div><p>{h(beat)}</p><div>{badges}</div><p class="note">{h(s["detail"])}</p></article>')
            blocks.append('</div></section>')
    template=(ROOT/'web/costumes.html').read_text()
    for key,value in [('GALLERY',gallery),('SUPPORT',supporting),('DAYS',blocks),('SELECT',choices)]:
        template=template.replace('%%'+key+'%%',''.join(value))
    COSTUMES.write_text(template,encoding='utf-8')
    bundle=COSTUME_DIR.parent/'示范故事-跨周造型与剧情-v4.zip'
    with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for file in [COSTUMES,CSV,*[COSTUME_DIR/f for f in [*ed['art'],'试装图提示词.json','全季换装.json']]]:
            z.write(file,file.name)
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None and len(z.namelist())==8
    print('wardrobe',len(parts),len(names),bundle.stat().st_size)
if __name__=='__main__':build()
