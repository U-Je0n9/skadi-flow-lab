"""Verify published metadata, references and real-graph synthetic executions."""
import hashlib
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
OUT=HERE.parent/'dist/v3'
if not (OUT/'content.json').exists(): OUT=HERE
p=json.loads((OUT/'content.json').read_text()); raw=json.loads((HERE/'runtime/snapshot.json').read_text())
assert p['kind']=='implementation_snapshot'
assert len(p['graphs'])==7
assert sum(len(g['nodes'])-2 for g in p['graphs'].values())==25
assert len(p['tools'])==15 and len(p['state_fields'])==61
assert set(p['operations'].values())=={f'S{i}' for i in range(1,7)}
assert len(p['requirements'])==52
assert len(p['traces'])==12
assert sum(len(t['steps']) for t in p['traces'])==147
names={f'{gid}.{n["id"]}' for gid,g in p['graphs'].items() for n in g['nodes']}
for gid,g in p['graphs'].items():
 ids={n['id'] for n in g['nodes']}
 assert all(e['source'] in ids and e['target'] in ids for e in g['edges'])
 actual={(e['source'],e['target'],e['conditional']) for e in raw['graphs'][gid]['edges']}
 assert actual=={(e['source'],e['target'],e['conditional']) for e in g['edges']}
 assert {n['id'] for n in raw['graphs'][gid]['nodes']}==ids-{'__start__','__end__'}
 assert (OUT/f'graph-{gid.lower()}.mmd').exists()
for r in p['requirements']:
 assert all(n in names for n in r['nodes'])
for t in p['traces']:
 assert not t['final'].get('task_error')
 assert all(s['graph']+'.'+s['node'] in names for s in t['steps'])
 assert all('patch' in s and 'changed_keys' in s for s in t['steps'])
assert p['traces'][1]['final']['selected_equipment']['equip_id']=='C-4100'
assert p['traces'][0]['question'] in p['traces'][9]['answer']
assert len(p['traces'][10]['final']['plan']['tasks'])==2
assert 'M-4100-Y' in p['traces'][11]['answer']
assert len({s['graph']+'.'+s['node'] for t in p['traces'] for s in t['steps']})==25
# Catch accidental publication of local paths or credentials, while retaining generic source expressions.
text=(OUT/'content.json').read_text()
for forbidden in ('/Users/yjsung/', 'sk-proj-', 'Bearer eyJ', 'OPENAI_API_KEY='):
 assert forbidden not in text,forbidden
assert json.loads((OUT/'proposal/content.json').read_text())['kind']=='proposal'
report={'commit':p['commit'],'graphs':7,'registered_nodes':25,'tools':15,'state_fields':61,'requirements':52,'synthetic_turns':12,'node_executions':147,'observed_registered_nodes':25,'live_model_or_database_test':False,'content_sha256':hashlib.sha256(text.encode()).hexdigest()}
(OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
