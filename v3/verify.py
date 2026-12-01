"""Local-only contract checks: no API, credentials, production imports or DB.

Compiles proposed topology with stub node bodies, traverses every declared edge,
and checks illustrative State/requirements. This is not model-quality validation.
"""
from __future__ import annotations

from collections import deque
from copy import deepcopy
from datetime import datetime, timedelta
import hashlib
import json
import operator
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from model import GRAPHS, TOOLS, REQUIREMENTS
from scenarios import build_traces

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "dist" / "v3"


class FixtureState(TypedDict):
    route: list[str]
    visited: Annotated[list[str], operator.add]


def compile_proposal(g):
    builder = StateGraph(FixtureState)
    for n in g["nodes"]:
        def handler(state, ident=n["id"]):
            return {"visited": [ident]}
        builder.add_node(n["id"], handler)
    builder.add_edge(START, g["nodes"][0]["id"])
    for n in g["nodes"]:
        outgoing = [e["target"] for e in g["edges"] if e["source"] == n["id"]]
        if not outgoing:
            builder.add_edge(n["id"], END)
        else:
            def route(state, allowed=tuple(outgoing)):
                target = state["route"][len(state["visited"])]
                assert target in allowed, (target, allowed)
                return target
            builder.add_conditional_edges(n["id"], route, {target: target for target in outgoing})
    return builder.compile()


def shortest(g, start, end):
    queue = deque([[start]])
    seen = {start}
    while queue:
        path = queue.popleft()
        if path[-1] == end:
            return path
        for edge in g["edges"]:
            if edge["source"] == path[-1] and edge["target"] not in seen:
                seen.add(edge["target"])
                queue.append(path+[edge["target"]])
    raise AssertionError((g["id"], start, end, "unreachable"))


known_tools = {t["name"] for t in TOOLS}
assert len(known_tools) == len(TOOLS) == 15
assert sum(t["status"] == "신규" for t in TOOLS) == 3
node_ids = {f"{gid}.{n['id']}" for gid,g in GRAPHS.items() for n in g["nodes"]}
edge_runs = 0
compiled = {}
for gid,g in GRAPHS.items():
    ids = {n["id"] for n in g["nodes"]}
    assert len(ids) == len(g["nodes"])
    for n in g["nodes"]:
        assert set(n["tools"]) <= known_tools, n
        assert all(n[k] for k in ("input","output","reuse","runtime","location","note")), n
    for edge in g["edges"]:
        assert edge["source"] in ids and edge["target"] in ids
    terminals = ids - {e["source"] for e in g["edges"]}
    assert len(terminals) == 1, (gid,terminals)
    terminal = next(iter(terminals))
    runnable = compiled[gid] = compile_proposal(g)
    exported = runnable.get_graph().to_json()
    actual = {(e["source"],e["target"]) for e in exported["edges"] if e["source"] != START and e["target"] != END}
    assert actual == {(e["source"],e["target"]) for e in g["edges"]}
    (OUT/f"compiled-{gid.lower()}.json").write_text(json.dumps(exported,indent=2))
    for e in g["edges"]:
        route = shortest(g,g["nodes"][0]["id"],e["source"])+shortest(g,e["target"],terminal)
        result = runnable.invoke({"route":route,"visited":[]},{"recursion_limit":100})
        assert result["visited"] == route
        edge_runs += 1

traces = build_traces(GRAPHS)
assert {t["stage"] for t in traces} == {f"S{i}" for i in range(1,7)}
requirements = {r["id"]:r for r in REQUIREMENTS}
covered = {rid for t in traces for rid in t["requirements"]}
assert covered == requirements.keys(), (requirements.keys()-covered,covered-requirements.keys())
assert len({r["test"] for r in REQUIREMENTS}) == len(REQUIREMENTS)
for r in REQUIREMENTS:
    assert set(r["nodes"]) <= node_ids, r
    assert r["acceptance"] and r["dependency"] and r["test"]
for t in traces:
    assert all(s["node"] in node_ids for s in t["steps"])
    for gid in ("MAIN",t["stage"],"POST"):
        route=[s["node"].split(".")[1] for s in t["steps"] if s["node"].startswith(gid+".")]
        result=compiled[gid].invoke({"route":route,"visited":[]},{"recursion_limit":100})
        assert result["visited"] == route,(t["id"],gid)
    for a,b in zip(t["steps"],t["steps"][1:]):
        assert a["after"] == b["before"],(t["id"],a["node"],"state discontinuity")

byid={t["id"]:t for t in traces}
assert byid['02']['final']['selected_equipment']['equip_id']=='C-2100'
assert byid['02']['final']['turn']['reference']['item_id']==byid['01']['final']['displayed_lists'][0]['items'][0]['item_id']
card=byid['02']['final']['turn']['sensor_cards'][0]
assert round(card['value']-card['baseline7d']['mean'],2)==card['baseline7d']['difference']
assert round((card['value']/card['baseline7d']['mean']-1)*100,2)==card['baseline7d']['change_percent']
assert card['limits']['alarm_hi']<card['value']<card['limits']['trip_hi']
assert byid['03']['charts'][0]['start']==byid['03']['charts'][1]['start']
alarm=datetime.fromisoformat('2026-11-30T10:00:00+09:00')
assert (alarm-timedelta(hours=1)).isoformat()==byid['02']['final']['turn']['periods']['requested']['start']
assert next(c for c in byid['06']['final']['workflow']['candidates'] if c['id']=='lube')['status']=='less_likely'
assert byid['08']['final']['workflow']['candidates'][0]['id']=='coupling'
assert any(c['id']=='alignment' for c in byid['07']['final']['workflow']['candidates'])
assert len(byid['10']['final']['workflow']['checklist']['items'])==9
assert byid['10']['final']['workflow']['checklist_history'][0]['items'][0]['done']
assert byid['08']['final']['workflow']['confirmed_cause'] is None
assert byid['11']['final']['workflow']['primary_equip_id']=='C-2100'
assert 'LOU-2110' in byid['09']['final']['turn']['standby']['members']
assert all(i['done'] for i in byid['14']['final']['workflow']['checklist']['items'])
assert byid['14']['final']['workflow']['confirmed_cause']['source']=='user_report'
assert byid['15']['final']['turn']['report']['status']=='DRAFT'
outoforder=byid['16']['final']
assert outoforder['turn']['next_step'] is None
assert {i['item_id'] for i in outoforder['workflow']['checklist']['items'] if i['done']}=={'primary-stop'}
assert byid['17']['final']['workflow']['candidates']==byid['17']['steps'][0]['after']['workflow']['candidates']
assert byid['18']['final']['workflow']['candidates']==[]
assert byid['19']['final']['turn']['sensor_cards'][0]['readiness']=='unknown'

site=json.loads((OUT/'content.json').read_text())
assert site['graphs']==GRAPHS and site['requirements']==REQUIREMENTS
assert site['traces']==traces
doc=(OUT/'design-v3.md').read_bytes()
project_doc=ROOT.parent/'final-project/ai/docs/langgraph-v3-design.md'
if project_doc.exists():
    assert doc==project_doc.read_bytes()
assert doc==(ROOT/'dist/design-v3.md').read_bytes()
assert hashlib.sha256(doc).hexdigest()==json.loads((OUT/'build-info.json').read_text())['sha256']
assert doc.count(b'```mermaid')==8
assert all(r['id'].encode() in doc for r in REQUIREMENTS)
result={"kind":"proposal_contract_tests","production_model_api_tested":False,
        "compiled_graphs":len(compiled),"declared_edges_exercised":edge_runs,
        "scenario_paths":len(traces)*3,"scenario_count":len(traces),
        "requirements_mapped":len(requirements),
        "external_dependencies":sum(r['status']=='외부 계약 필요' for r in REQUIREMENTS),
        "future_requirements":sum(r['status']=='후속 범위' for r in REQUIREMENTS)}
(OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False))
