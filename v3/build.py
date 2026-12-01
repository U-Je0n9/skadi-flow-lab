"""Build the actual PR snapshot and preserve the former proposal. Product files stay read-only."""
import importlib.util
import json
import runpy
import shutil
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent; OUT=ROOT/'dist/v3'; OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(HERE/'runtime'))
from annotations import TITLES,NODES,TOOLS,STATE_GROUPS,MEMORY,LIMITS,GROUP_MAP,CAVEATS,OUTPUTS
# The previous design is an immutable published snapshot; no product/dependency imports.
archive=OUT/'proposal'; archive.mkdir(exist_ok=True)
for file in (HERE/'proposal').iterdir():
 if file.suffix in ('.json','.mmd','.css','.js','.html') or file.name=='design-v3.md':
  shutil.copy2(file,archive/file.name)
s=json.loads((HERE/'runtime/snapshot.json').read_text()); capture=json.loads((HERE/'runtime/traces.json').read_text())
for gid,g in s['graphs'].items():
 g['title']=TITLES[gid]
 g['description']=('한 번의 요청을 최대 4개 작업으로 나누어 순차 실행' if gid=='MAIN' else '아래는 실제 등록 노드. 조건·도구 호출은 노드를 눌러 확인')
 for n in g['nodes']:
  name,kind,inputs,outputs,note=NODES[n['id']]
  n.update(name=name,kind=kind,input=inputs,output=outputs,note=note)
  n['tools']=n.pop('tools_all')
  if gid=='MAIN' and n['id'].startswith('S') and n['id'] in s['graphs']:
   n['tools']=sorted({tool for node in s['graphs'][n['id']]['nodes'] for tool in node.get('tools_all',node['tools'])})
 if gid=='MAIN':
  layout={'__start__':(1,0),'load_context':(1,1),'classify':(1,2),'select_task':(1,3),'recover_context':(1,4),'resolve_targets':(1,5),'prepare_input':(1,6),'S1':(0,7),'S2':(1,7),'S3':(2,7),'S4':(0,8),'S5':(1,8),'S6':(2,8),'POST':(1,9),'collect_task_result':(1,10),'compose_answer':(1,11),'__end__':(1,12)}
 else:
  # Follow actual edges rather than dictionary order.
  chain=['__start__']; at='__start__'
  while at!='__end__':
   at=next(e['target'] for e in g['edges'] if e['source']==at); chain.append(at)
  layout={name:(0,i) for i,name in enumerate(chain)}
 g['nodes']=[{'id':'__start__','name':'START','kind':'boundary','input':'','output':'','note':'LangGraph 경계','tools':[]},*g['nodes'],{'id':'__end__','name':'END','kind':'boundary','input':'','output':'','note':'LangGraph 경계','tools':[]}]
 for n in g['nodes']: n['col'],n['level']=layout[n['id']]
 for e in g['edges']:
  label=''
  if e['source']=='prepare_input': label='task_error 있음' if e['target']=='collect_task_result' else ' / '.join(op for op,st in s['operations'].items() if st==e['target'])
  if e['source']=='collect_task_result': label='남은 작업 있음' if e['target']=='select_task' else '모든 작업 완료'
  e['label']=label
for t in s['tools']:
 t['title'],t['output']=TOOLS[t['name']]
 t['nodes']=[f'{gid}.{n["id"]}' for gid,g in s['graphs'].items() for n in g['nodes'] if t['name'] in n['tools']]
for f in s['state_fields']:
 f['group']=next((group for group,fields in STATE_GROUPS.items() if f['name'] in fields.split()),'호환 경로의 선언 필드')
 f['readers']=[f'{gid}.{n["id"]}' for gid,g in s['graphs'].items() for n in g['nodes'] if f['name'] in n.get('reads',[]) or any(f['name'] in h['reads'] for h in n.get('helpers',[]))]
proposal=json.loads((OUT/'proposal/content.json').read_text())
requirements=[]
for r in proposal['requirements']:
 requirements.append({'id':r['id'],'text':r['text'],'nodes':GROUP_MAP[r['id'][0]],'status':'후속·외부 범위' if r['id'] in ('D09','F01') else '조건·한계 있음' if r['id'] in CAVEATS else '코드 경로 확인','note':CAVEATS.get(r['id'],'관련 구현 경로가 있음. 실제 모델·DB를 사용한 모든 변형 발화의 통과를 뜻하지 않음.'),'acceptance':r['acceptance']})
s.update(traces=capture['traces'],trace_notice=capture['notice'],requirements=requirements,memory=MEMORY,limits=LIMITS,outputs=OUTPUTS)
s['stats']={'graphs':7,'nodes':25,'tools':15,'turns':len(s['traces']),'executions':sum(len(t['steps']) for t in s['traces'])}
(OUT/'content.json').write_text(json.dumps(s,ensure_ascii=False,separators=(',',':')))
for name in ('index.html','app.js','style.css'):
 shutil.copy2(HERE/'runtime'/name,OUT/name)
shutil.copy2(HERE/'runtime/snapshot.json',OUT/'snapshot.json')
shutil.copy2(HERE/'runtime/traces.json',OUT/'traces.json')
doc=['# SKADI v3 · PR #111 구현 스냅샷',f"기준 커밋: `{s['commit']}` · 2026-12-01",'실제 등록 그래프·함수·모델 스키마에서 추출. 합성 모델/도구로 12턴 실행한 기록이며 실제 LLM·DB 검증 아님. 이전 제안은 proposal/에 보존.']
for gid,g in s['graphs'].items():
 lines=['flowchart TD']
 for n in g['nodes']:
  label=(n['id']+' · '+n['name']).replace('"',"'")
  lines.append(f'  {n["id"]}["{label}"]')
 for e in g['edges']:
  arrow='-.->' if e['conditional'] else '-->'
  lines.append(f'  {e["source"]} {arrow}'+(f'|"{e["label"]}"|' if e['label'] else '')+f' {e["target"]}')
 mermaid='\n'.join(lines)+'\n'; (OUT/f'graph-{gid.lower()}.mmd').write_text(mermaid)
 doc += ['\n## '+g['title'],'```mermaid\n'+mermaid+'```']
 for n in g['nodes']:
  if n['kind']=='boundary': continue
  doc += [f'### `{n["id"]}` · {n["name"]}',n['note'],f'입력: {n["input"]}\n\n출력: {n["output"]}',f'위치: `{n["file"]}:{n["line"]}` · `{n["function"]}`', '도구(내부 helper 포함): '+(', '.join(n['tools']) or '없음')]
  for fn in [n,*n.get('helpers',[])]:
   if fn.get('conditions'): doc += [f'내부 조건 — `{fn["function"]}`:']+[f'- L{c["line"]}: `{c["test"]}`' for c in fn['conditions']]
doc+=['\n## 기억과 범위']+[f'- **{t}**: {v}' for t,v in MEMORY+LIMITS]
doc+=['\n## 실제 State 선언 · 일부는 호환 경로 전용','| 필드 | 타입 | 분류 |','|---|---|---|']+[f'| `{f["name"]}` | {f["type"].replace("|"," / ")} | {f["group"]} |' for f in s['state_fields']]
doc+=['\n## MCP 도구']
for t in s['tools']: doc += [f'### `{t["name"]}` · {t["title"]}','```json\n'+json.dumps(t['arguments'],ensure_ascii=False,indent=2)+'\n```',t['output'],f'위치: `{t["file"]}:{t["line"]}`']
doc+=['\n## 요구사항 대조 · 코드 경로 확인은 E2E 완료 표시가 아님']+[f'- **{r["id"]} {r["text"]}** — {r["status"]}. {r["note"]}' for r in requirements]
(OUT/'design-v3.md').write_text('\n\n'.join(doc)+'\n'); (ROOT/'dist/design-v3.md').write_text('\n\n'.join(doc)+'\n')
print('v3 actual snapshot built:',s['stats'])
