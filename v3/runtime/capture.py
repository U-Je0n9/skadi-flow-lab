"""Run the real graph with synthetic model/tool fixtures, without API/DB calls."""
import argparse
import asyncio
import importlib.util
import inspect
import json
import sys
from copy import deepcopy
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('--project',required=True,type=Path); a=p.parse_args(); root=a.project.resolve()
sys.path.insert(0,str(root/'ai/src'))
spec=importlib.util.spec_from_file_location('fixture',root/'ai/tests/test_workflow_v3.py'); fixture=importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
from skadi_ai.graph import build_graph

plans=[
('알람 목록','시험 압축 유닛 알람 보여줘',[{'operation':'alarms','unit_id':'UNIT-Q'}]),
('목록의 순번 복원','첫 번째 설비 현황',[{'operation':'status','reference':{'kind':'alarm','position':1},'sensor_scope':'all'}]),
('기간을 지정한 추이','그 설비의 3시간 추이',[{'operation':'trend','period_hours':3,'sensor_scope':'all'}]),
('원인 검색 · 근거 없음','가능한 원인 검토해줘',[{'operation':'diagnose'}]),
('설비 질의 · 근거 없음','이 설비의 작동 원리는?',[{'operation':'qa'}]),
('체크리스트 · 근거 없음','점검 체크리스트 만들어줘',[{'operation':'checklist'}]),
('보고서 · 수행 조치 없음','보고서 초안 만들어줘',[{'operation':'report'}]),
('사건 보류','이 사건 잠시 보류해줘',[{'operation':'pause'}]),
('사건 재개','보류한 사건 이어가자',[{'operation':'resume'}]),
('처음 질문 회상','이 대화에서 처음 질문한 게 뭐야?',[{'operation':'recall','reference':{'kind':'turn','occurrence':'first'}}]),
('복합 요청','모터 현황과 전체 알람 보여줘',[{'operation':'status','target_query':'M-4100','sensor_scope':'all'},{'operation':'alarms'}]),
('일부 태그 실패','모터의 전체 센서 추이',[{'operation':'trend','sensor_scope':'all'}]),
]
for _,q,tasks in plans:
 for task in tasks: task['question']=q
focus=('question','message_id','plan','task','task_index','task_error','task_output','selected_equipment','selected_tags','active_case_id','workflow','resolved_reference','snapshot_at','diagnostic_events','answer','charts','links','citations','trace')
def view(s): return {k:deepcopy(v) for k,v in s.items() if k in focus}
class Model(fixture.Model):
 async def create_checklist(self, *args): return []
 async def review_checklist(self, *args): return {}
 async def json(self, instruction, payload, schema, max_tokens):
  if schema.get('title')=='Prose' and any(r['output'].get('kind')=='qa' for r in payload.get('results',[])):
   return {'introduction':'조회된 문서 근거가 없어 적용할 내용을 확인할 수 없습니다.','explanation':'','next_action':'','chunk_ids':[]}
  return await super().json(instruction,payload,schema,max_tokens)
entries=[]
def instrument(g,gid):
 for name,spec in g.builder.nodes.items():
  fn=spec.runnable.afunc
  if gid=='MAIN' and name in ('S1','S2','S3','S4','S5','S6'):
   child=inspect.getclosurevars(fn).nonlocals['graph']; instrument(child,name)
  async def wrapped(state,fn=fn,name=name,gid=gid):
   entry={'graph':gid,'node':name,'input':view(state),'input_keys':list(state)}
   entries.append(entry)
   out=await fn(state)
   entry['patch']=view(out); entry['output_keys']=list(out)
   entry['changed_keys']=[k for k,v in out.items() if k not in state or state[k]!=v]
   return out
  spec.runnable.afunc=wrapped

async def main():
 tools=fixture.Tools(); model=Model(*(tasks for _,_,tasks in plans)); graph=build_graph(tools,model); instrument(graph,'MAIN')
 state={}; traces=[]
 for i,(title,q,_) in enumerate(plans):
  entries.clear(); tools.calls.clear()
  if i==len(plans)-1: tools.failed_tags.add('M-4100-X')
  state=await fixture.turn(graph,state,q,i+1)
  assert entries, 'Instrumentation did not reach compiled graph'
  assert not state.get('task_error'), state.get('task_error')
  traces.append({'id':f'T{i+1:02}','title':title,'question':q,'steps':deepcopy(entries),'answer':state['answer'],'tool_calls':deepcopy(tools.calls),'final':view(state)})
 assert traces[1]['final']['selected_equipment']['equip_id']=='C-4100'
 assert traces[9]['answer'].find(plans[0][1])>=0
 assert len(traces[10]['final']['plan']['tasks'])==2
 assert not traces[11]['final'].get('task_error'), 'One failed sensor must preserve the other'
 Path(__file__).with_name('traces.json').write_text(json.dumps({'notice':'실제 PR 그래프 실행. 모델 결정·도구 응답은 합성 테스트 대역. 실제 LLM·DB·MCP 통신 및 검색 품질 검증 아님. 입력/patch는 표시 대상 필드만 수록.','traces':traces},ensure_ascii=False,separators=(',',':'),default=str)+'\n')
 print({'turns':len(traces),'node_executions':sum(len(t['steps']) for t in traces),'nodes':sorted({s['graph']+'.'+s['node'] for t in traces for s in t['steps']})})
asyncio.run(main())
