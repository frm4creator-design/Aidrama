"""检查每条台词的角色归属和该镜头之前能知道的信息。"""
import json,sys,re
from pathlib import Path
ep=Path(sys.argv[1])
cards=json.loads((ep.parents[1]/'设定集/角色卡.json').read_text())
rows=json.loads((ep/'角色状态.json').read_text())
shots=re.findall(r'^## (SHOT-\S+)',(ep/'分镜.md').read_text(),re.M)
script=(ep/'剧本.md').read_text()
errors=[]
known={key:set(c.get('初始已知',[])) for key,c in cards.items()}
if shots!=[r['镜头'] for r in rows]: errors.append('镜头缺漏、重复或顺序有误')
for row in rows:
 key=row['角色'];shot=row['镜头']
 if key not in cards:errors.append(shot+' 未登记角色');continue
 if row['台词'] not in script.splitlines():errors.append(shot+' 台词不匹配')
 if not row['台词'].startswith(cards[key]['台词署名']+'（'):errors.append(shot+' 署名不匹配')
 missing=set(row['前提'])-known[key]
 if missing:errors.append(shot+' 提前使用信息 '+str(missing))
 known[key].update(row['得知'])
if errors:sys.exit('\n'.join(errors))
print(f'{len(cards)} 张角色卡，{len(rows)} 个镜头，已标注的台词与信息顺序通过检查。')
