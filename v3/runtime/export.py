"""Export registered graph/schema metadata; no model, network, or DB execution."""
import argparse
import ast
import hashlib
import inspect
import json
import subprocess
import sys
import textwrap
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('--project', type=Path, required=True)
a = p.parse_args()
root = a.project.resolve()
sys.path.insert(0, str(root / 'ai/src'))
from skadi_ai.graph import build_graph
from skadi_ai.subgraphs import alarms, telemetry, diagnosis, checklist, equipment_qa, report
from skadi_ai.subgraphs.compat import build_compat_graph
from skadi_ai import workflow_models as wm
from skadi_ai.workflow import STAGES

ops = build_compat_graph(None, None, operations_only=True)
graphs = {'MAIN': build_graph(None, None), 'S1': alarms.build(None), 'S2': telemetry.build(None, None), 'S3': diagnosis.build(None, None), 'S4': checklist.build(None, None, ops), 'S5': equipment_qa.build(None, None), 'S6': report.build(None)}

def branch_summary(nodes):
    parts=[]
    for n in nodes:
        if isinstance(n,ast.Return):
            if isinstance(n.value,ast.Dict):
                keys=[k.value for k in n.value.keys if isinstance(k,ast.Constant) and isinstance(k.value,str)]
                parts.append('반환: '+(', '.join(keys) or '빈 patch / 펼친 값'))
            else: parts.append('값 반환')
        elif isinstance(n,(ast.Assign,ast.AnnAssign)):
            targets=n.targets if isinstance(n,ast.Assign) else [n.target]
            parts.append('갱신: '+', '.join(ast.unparse(t) for t in targets))
        elif isinstance(n,ast.If): parts.append('추가 조건 검사')
        elif isinstance(n,(ast.For,ast.While,ast.AsyncFor)): parts.append('반복 처리')
        elif isinstance(n,ast.Raise): parts.append('예외 발생')
        elif isinstance(n,ast.Try): parts.append('예외 처리 포함 실행')
        elif isinstance(n,ast.Continue): parts.append('다음 반복으로')
        elif isinstance(n,ast.Break): parts.append('반복 종료')
        elif isinstance(n,ast.Expr): parts.append('함수 호출 / 처리')
    return ' → '.join(parts[:4]) or '다음 문장으로'

def function_info(fn):
    lines, first = inspect.getsourcelines(fn)
    path = Path(inspect.getsourcefile(fn))
    node = ast.parse(textwrap.dedent(''.join(lines))).body[0]
    flat = [n for n in ast.walk(node) if n is not node]
    return {'function': fn.__name__, 'file': str(path.relative_to(root)), 'line': first,
        'conditions': [{'line': first+n.lineno-1, 'kind': 'if' if isinstance(n,ast.If) else 'conditional expression', 'test': ast.unparse(n.test), 'yes': branch_summary(n.body) if isinstance(n,ast.If) else '앞의 값 사용', 'no': branch_summary(n.orelse) if isinstance(n,ast.If) else '뒤의 값 사용'} for n in flat if isinstance(n, (ast.If, ast.IfExp))],
        'loops': [{'line': first+n.lineno-1, 'test': ast.unparse(n.iter if isinstance(n,(ast.For,ast.AsyncFor)) else n.test)} for n in flat if isinstance(n,(ast.For,ast.AsyncFor,ast.While))],
        'tools': sorted({n.args[0].value for n in flat if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='call' and n.args and isinstance(n.args[0],ast.Constant) and isinstance(n.args[0].value,str)}),
        'reads': sorted({n.slice.value for n in flat if isinstance(n,ast.Subscript) and isinstance(n.value,ast.Name) and n.value.id in ('s','state') and isinstance(n.slice,ast.Constant) and isinstance(n.slice.value,str)} | {n.args[0].value for n in flat if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id in ('s','state') and n.func.attr=='get' and n.args and isinstance(n.args[0],ast.Constant)}),
        'return_keys': sorted({k.value for n in flat if isinstance(n,ast.Return) and isinstance(n.value,ast.Dict) for k in n.value.keys if isinstance(k,ast.Constant) and isinstance(k.value,str)}),
    }

def called_helpers(fn, depth=2, seen=None):
    seen = seen if seen is not None else set()
    if depth < 0 or id(fn) in seen: return []
    seen.add(id(fn))
    source = textwrap.dedent(inspect.getsource(fn))
    env = {**inspect.getclosurevars(fn).globals, **inspect.getclosurevars(fn).nonlocals}
    def resolve(n):
        if isinstance(n,ast.Name): return env.get(n.id)
        if isinstance(n,ast.Attribute): return getattr(resolve(n.value),n.attr,None)
        if isinstance(n,ast.Subscript) and isinstance(n.slice,ast.Constant):
            obj=resolve(n.value)
            if isinstance(obj,dict): return obj.get(n.slice.value)
    out=[]
    for n in ast.walk(ast.parse(source)):
        if not isinstance(n,ast.Call): continue
        target=resolve(n.func)
        if inspect.isfunction(target) and str(inspect.getsourcefile(target) or '').startswith(str(root/'ai/src')) and id(target) not in seen:
            out.append(function_info(target))
            out.extend(called_helpers(target,depth-1,seen))
    return out

result={}
for gid,g in graphs.items():
    nodes=[]
    for name,spec in g.builder.nodes.items():
        fn=spec.runnable.afunc
        item={'id':name, **function_info(fn)}
        item['helpers']=called_helpers(fn)
        item['tools_all']=sorted(set(item['tools']).union(*(set(h['tools']) for h in item['helpers'])))
        nodes.append(item)
    result[gid]={'id':gid, 'nodes':nodes, 'edges':[{'source':e.source,'target':e.target,'conditional':e.conditional} for e in g.get_graph().edges]}

mcp=ast.parse((root/'ai/src/skadi_ai/mcp_server.py').read_text())
tools=[]
for n in ast.walk(mcp):
    if not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)): continue
    if not any(isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr=='tool' for d in n.decorator_list): continue
    args=n.args.args
    defaults=[None]*(len(args)-len(n.args.defaults))+n.args.defaults
    tools.append({'name':n.name,'file':'ai/src/skadi_ai/mcp_server.py','line':n.lineno,
        'arguments':[{'name':arg.arg,'type':ast.unparse(arg.annotation) if arg.annotation else 'Any','default':ast.unparse(default) if default is not None else None} for arg,default in zip(args,defaults) if arg.arg!='ctx'],
        'description':ast.get_docstring(n) or '', 'return_type':ast.unparse(n.returns) if n.returns else 'Any'})
state_tree=ast.parse((root/'ai/src/skadi_ai/models.py').read_text())
state=next(n for n in state_tree.body if isinstance(n,ast.ClassDef) and n.name=='State')
fields=[{'name':n.target.id,'type':ast.unparse(n.annotation),'line':n.lineno} for n in state.body if isinstance(n,ast.AnnAssign)]
schemas={name:obj.model_json_schema() for name,obj in vars(wm).items() if inspect.isclass(obj) and obj.__module__==wm.__name__ and hasattr(obj,'model_json_schema')}
files={n['file'] for g in result.values() for n in g['nodes']}
files.update(h['file'] for g in result.values() for n in g['nodes'] for h in n['helpers'])
files.update(['ai/src/skadi_ai/workflow_models.py','ai/src/skadi_ai/mcp_server.py','ai/src/skadi_ai/models.py'])
sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
payload={'version':'3','kind':'implementation_snapshot','commit':sha,'pr':'https://github.com/borimong/final-project/pull/111','date':'2026-12-01','graphs':result,'operations':STAGES,'tools':tools,'state_fields':fields,'schemas':schemas,'sources':{f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in sorted(files)}}
Path(__file__).with_name('snapshot.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
print({'commit':sha,'graphs':len(result),'registered_nodes':sum(len(g['nodes']) for g in result.values()),'tools':len(tools),'state_fields':len(fields)})
