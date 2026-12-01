"""Local-only contract checks: no API, credentials, production imports or DB.

Compiles proposed topology with stub node bodies, traverses every declared edge,
and checks illustrative State/requirements. This is not model-quality validation.
"""

from __future__ import annotations

import hashlib
import json
import operator
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, TypedDict

from contracts import (
    OUTPUT_CONTRACTS,
    DisplayedList,
    SelectedTag,
    checklist_blocks,
    validate_fixture_state,
    validate_plan,
)
from langgraph.graph import END, START, StateGraph
from model import GRAPHS, REQUIREMENTS, TOOLS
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

            builder.add_conditional_edges(
                n["id"], route, {target: target for target in outgoing}
            )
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
                queue.append(path + [edge["target"]])
    raise AssertionError((g["id"], start, end, "unreachable"))


known_tools = {t["name"] for t in TOOLS}
assert len(known_tools) == len(TOOLS) == 15
assert sum(t["status"] == "신규" for t in TOOLS) == 3
node_ids = {f"{gid}.{n['id']}" for gid, g in GRAPHS.items() for n in g["nodes"]}
edge_runs = 0
compiled = {}
for gid, g in GRAPHS.items():
    ids = {n["id"] for n in g["nodes"]}
    assert len(ids) == len(g["nodes"])
    for n in g["nodes"]:
        assert set(n["tools"]) <= known_tools, n
        assert all(
            n[k] for k in ("input", "output", "reuse", "runtime", "location", "note")
        ), n
    for edge in g["edges"]:
        assert edge["source"] in ids and edge["target"] in ids
    terminals = ids - {e["source"] for e in g["edges"]}
    assert len(terminals) == 1, (gid, terminals)
    terminal = next(iter(terminals))
    runnable = compiled[gid] = compile_proposal(g)
    exported = runnable.get_graph().to_json()
    actual = {
        (e["source"], e["target"])
        for e in exported["edges"]
        if e["source"] != START and e["target"] != END
    }
    assert actual == {(e["source"], e["target"]) for e in g["edges"]}
    (OUT / f"compiled-{gid.lower()}.json").write_text(json.dumps(exported, indent=2))
    for e in g["edges"]:
        route = shortest(g, g["nodes"][0]["id"], e["source"]) + shortest(
            g, e["target"], terminal
        )
        result = runnable.invoke(
            {"route": route, "visited": []}, {"recursion_limit": 100}
        )
        assert result["visited"] == route
        edge_runs += 1

traces = build_traces(GRAPHS)
assert {t["stage"] for t in traces} == {f"S{i}" for i in range(1, 7)}
requirements = {r["id"]: r for r in REQUIREMENTS}
covered = {rid for t in traces for rid in t["requirements"]}
assert covered == requirements.keys(), (
    requirements.keys() - covered,
    covered - requirements.keys(),
)
assert len({r["test"] for r in REQUIREMENTS}) == len(REQUIREMENTS)
for r in REQUIREMENTS:
    assert set(r["nodes"]) <= node_ids, r
    assert r["acceptance"] and r["dependency"] and r["test"]
for t in traces:
    assert all(s["node"] in node_ids for s in t["steps"])
    main_route = [
        step["node"].split(".")[1]
        for step in t["steps"]
        if step["node"].startswith("MAIN.")
    ]
    assert (
        compiled["MAIN"].invoke(
            {"route": main_route, "visited": []}, {"recursion_limit": 150}
        )["visited"]
        == main_route
    )
    # Each subgraph invocation is distinct; POST is revisited after each task.
    segments = []
    for step in t["steps"]:
        gid, local_id = step["node"].split(".")
        if gid == "MAIN":
            if segments and segments[-1][0] != "MAIN":
                segments.append(("MAIN", []))
            continue
        if not segments or segments[-1][0] != gid:
            segments.append((gid, []))
        segments[-1][1].append(local_id)
    for gid, route in segments:
        if gid != "MAIN":
            assert (
                compiled[gid].invoke(
                    {"route": route, "visited": []}, {"recursion_limit": 100}
                )["visited"]
                == route
            ), (t["id"], gid, route)
    for step in t["steps"]:
        validate_fixture_state(step["after"])
    for a, b in zip(t["steps"], t["steps"][1:]):
        assert a["after"] == b["before"], (t["id"], a["node"], "state discontinuity")

byid = {t["id"]: t for t in traces}
assert byid["02"]["final"]["selected_equipment"]["equip_id"] == "C-2100"
assert (
    byid["02"]["final"]["turn"]["reference"]["item_id"]
    == byid["01"]["final"]["displayed_lists"][0]["items"][0]["item_id"]
)
card = byid["02"]["final"]["turn"]["sensor_cards"][0]
assert (
    round(card["value"] - card["baseline7d"]["mean"], 2)
    == card["baseline7d"]["difference"]
)
assert (
    round((card["value"] / card["baseline7d"]["mean"] - 1) * 100, 2)
    == card["baseline7d"]["change_percent"]
)
assert card["limits"]["alarm_hi"] < card["value"] < card["limits"]["trip_hi"]
assert byid["03"]["charts"][0]["start"] == byid["03"]["charts"][1]["start"]
alarm = datetime.fromisoformat("2026-12-19T23:20:00+09:00")
assert (alarm - timedelta(hours=1)).isoformat() == byid["02"]["final"]["turn"][
    "periods"
]["requested"]["start"]
assert (
    next(c for c in byid["06"]["final"]["workflow"]["candidates"] if c["id"] == "lube")[
        "status"
    ]
    == "less_likely"
)
assert byid["08"]["final"]["workflow"]["candidates"][0]["id"] == "coupling"
assert any(
    c["id"] == "alignment" for c in byid["07"]["final"]["workflow"]["candidates"]
)
assert len(byid["10"]["final"]["workflow"]["checklist"]["items"]) == 9
assert byid["10"]["final"]["workflow"]["checklist_history"][0]["items"][0]["done"]
assert byid["08"]["final"]["workflow"]["confirmed_cause"] is None
assert byid["11"]["final"]["workflow"]["primary_equip_id"] == "C-2100"
assert "LOU-2110" in byid["09"]["final"]["turn"]["standby"]["members"]
assert all(i["done"] for i in byid["14"]["final"]["workflow"]["checklist"]["items"])
assert byid["14"]["final"]["workflow"]["confirmed_cause"]["source"] == "user_report"
assert byid["15"]["final"]["turn"]["report"]["status"] == "DRAFT"
outoforder = byid["16"]["final"]
assert outoforder["turn"]["next_step"] is None
assert {
    i["item_id"] for i in outoforder["workflow"]["checklist"]["items"] if i["done"]
} == {"primary-stop"}
assert (
    byid["17"]["final"]["workflow"]["candidates"]
    == byid["17"]["steps"][0]["after"]["workflow"]["candidates"]
)
assert byid["18"]["final"]["workflow"]["candidates"] == []
assert byid["19"]["final"]["turn"]["sensor_cards"][0]["readiness"] == "unknown"


# New design gaps: state timing, activity, invalidation and partial failures.
assert byid["10"]["final"]["workflow"]["phase"] == "action_planning"
assert byid["11"]["final"]["workflow"]["phase"] == "acting"
assert list(byid["20"]["final"]["turn"]["task_results"]) == ["t1", "t2"]
assert next(x for x in byid["21"]["steps"] if x["node"] == "S4.checklist_context")[
    "before"
]["workflow"]["candidates"]
assert next(x for x in byid["22"]["steps"] if x["node"] == "S6.collect_facts")[
    "before"
]["workflow"]["checklist"]["items"][-1]["done"]
assert byid["23"]["final"]["workflow"]["phase"] == "cause_review"
assert byid["23"]["final"]["workflow"]["checklist"]["items"][-1]["done"]
assert byid["24"]["final"]["workflow"]["observations"][0]["active"] is False
assert not any(
    i["done"]
    for i in byid["25"]["final"]["workflow"]["checklist"]["items"]
    if i["item_id"] in ("isolate", "loto")
)
assert byid["26"]["final"]["turn"]["task_results"]["t1"]["status"] == "partial"
assert byid["26"]["final"]["turn"]["procedure"]["available"]
assert byid["27"]["final"]["workflow"]["activity"] == "paused"
assert byid["27"]["final"]["workflow"]["candidates"]
assert byid["28"]["final"]["turn"]["needs_refresh"]
assert byid["29"]["final"]["turn"]["targets"]["scope_kind"] == "none"
assert byid["30"]["final"]["turn"]["checklist_patch_status"] == "rejected_stale_binding"
assert byid["39"]["final"]["turn"]["task_results"]["t1"]["status"] == "clarification"
assert byid["31"]["final"]["selected_equipment"]["equip_id"] == "C-2100"
assert [i["target_id"] for i in byid["01"]["final"]["displayed_lists"][0]["items"]] == [
    "C-2100",
    "CPL-2100",
]
assert byid["01"]["final"]["turn"]["alarms"]["display_unit"] == "equipment"
assert byid["32"]["final"]["turn"]["task_results"]["t1"]["facts"]["targets"][
    "equip_ids"
] == ["C-2100"]
assert byid["32"]["final"]["turn"]["task_results"]["t2"]["facts"]["targets"][
    "equip_ids"
] == ["M-2201"]
assert byid["32"]["final"]["workflow"]["primary_equip_id"] == "C-2100"
assert byid["33"]["final"]["turn"]["recall"]["subject_id"] == "C-2100"
assert (
    byid["34"]["final"]["turn"]["memory_context"]["sources"][0]["question"]
    == byid["01"]["question"]
)
assert byid["35"]["final"]["workflow"]["checklist"]["id"] == "CHK-action"
assert (
    byid["35"]["final"]["workflow"]["checklist_history"][0]["items"][1]["verification"]
    == "unknown"
)
before_report = next(
    s["before"] for s in byid["36"]["steps"] if s["node"] == "S6.collect_facts"
)
assert before_report["workflow"]["observations"][0]["active"] is False
assert before_report["workflow"]["observations"][1]["id"] == "o-metal"
assert before_report["workflow"]["confirmed_cause"] is None
assert byid["36"]["steps"].index(
    next(s for s in byid["36"]["steps"] if s["node"] == "POST.resolve_corrections")
) < byid["36"]["steps"].index(
    next(s for s in byid["36"]["steps"] if s["node"] == "S6.collect_facts")
)
held = byid["37"]["final"]["workflow"]["checklist"]["items"]
assert next(i for i in held if i["item_id"] == "loto")["status"] == "held"
assert "loto" in next(i for i in held if i["item_id"] == "inspect-bolt")["blocked_by"]
assert byid["38"]["final"]["turn"]["standby_status"]["readiness"] == "unknown"
assert byid["38"]["final"]["turn"]["next_step"] is None
assert byid["40"]["final"]["turn"]["referenced_candidate_id"] == "bearing"
assert byid["40"]["final"]["workflow"]["candidates"][0]["id"] == "coupling"
assert byid["41"]["final"]["turn"]["memory_context"]["sources"] == []

# A held prerequisite must block its descendants even if all were checked.
example_items = [
    {"item_id": "a", "done": True, "verification": "verified", "status": "held"},
    {"item_id": "b", "done": True, "verification": "verified", "prerequisites": ["a"]},
    {"item_id": "c", "prerequisites": ["b"]},
    {"item_id": "independent"},
]
assert checklist_blocks(example_items) == {
    "a": [],
    "b": ["a"],
    "c": ["b"],
    "independent": [],
}
for invalid_items in (
    [{"item_id": "a", "prerequisites": ["missing"]}],
    [
        {"item_id": "a", "prerequisites": ["b"]},
        {"item_id": "b", "prerequisites": ["a"]},
    ],
):
    try:
        checklist_blocks(invalid_items)
    except AssertionError:
        pass
    else:
        raise AssertionError("invalid checklist dependencies accepted")

for trace in traces:
    profile = OUTPUT_CONTRACTS[trace["output_profile"]]
    assert (
        trace["final"]["turn"]["output_contract"]["required_sections"]
        == profile["sections"]
    )
    for source in trace["final"]["turn"].get("memory_context", {}).get("sources", []):
        assert source["session_id"] == trace["final"]["session_id"]
        source_trace = byid[source["message_id"].removeprefix("m-")]
        assert (
            source["question"] == source_trace["question"]
            and source["answer"] == source_trace["response"]
        )
    for displayed in trace["final"]["displayed_lists"]:
        DisplayedList.model_validate(displayed)
assert (
    byid["39"]["final"]["pending_requests"][-1]["input"]["request"]
    == byid["39"]["question"]
)
for ident in ("04", "05", "06", "07", "08", "09", "10"):
    assert byid[ident]["final"]["turn"]["citations"], (ident, "source links missing")
for ident in ("05", "10"):
    assert all(
        i.get("rationale") and i.get("evidence_refs")
        for i in byid[ident]["final"]["workflow"]["checklist"]["items"]
    )
for invalid in [
    [{"id": "t1", "stage": "S2", "operation": "create_report"}],
    [{"id": "t1", "stage": "S1", "operation": "list_alarms", "depends_on": ["t1"]}],
    [
        {
            "id": "t1",
            "stage": "S1",
            "operation": "list_alarms",
            "target_ref": {"task_id": "missing", "position": 1},
        }
    ],
]:
    try:
        valid_input = byid["01"]["tasks"][0]["input"]
        validate_plan([{**task, "input": valid_input} for task in invalid])
    except (ValueError, AssertionError):
        pass
    else:
        raise AssertionError("invalid task plan accepted")
try:
    SelectedTag.model_validate("VI-C2100-DE-X")
except ValueError:
    pass
else:
    raise AssertionError("string selected_tag accepted")

site = json.loads((OUT / "content.json").read_text())
assert site["output_contracts"] == OUTPUT_CONTRACTS
assert len(site["notion_coverage"]["rows"]) == 23
assert all(
    set(row["scenarios"]) <= byid.keys() for row in site["notion_coverage"]["rows"]
)
assert site["graphs"] == GRAPHS and site["requirements"] == REQUIREMENTS
assert site["traces"] == traces
doc = (OUT / "design-v3.md").read_bytes()
project_doc = ROOT.parent / "final-project/ai/docs/langgraph-v3-design.md"
if project_doc.exists():
    assert doc == project_doc.read_bytes()
assert doc == (ROOT / "dist/design-v3.md").read_bytes()
assert (
    hashlib.sha256(doc).hexdigest()
    == json.loads((OUT / "build-info.json").read_text())["sha256"]
)
assert doc.count(b"```mermaid") == 8
assert all(r["id"].encode() in doc for r in REQUIREMENTS)
result = {
    "kind": "proposal_contract_tests",
    "production_model_api_tested": False,
    "compiled_graphs": len(compiled),
    "declared_edges_exercised": edge_runs,
    "scenario_node_visits": sum(len(t["steps"]) for t in traces),
    "scenario_count": len(traces),
    "notion_rows_mapped": 23,
    "output_profiles": len(OUTPUT_CONTRACTS),
    "semantic_output_quality_tested": False,
    "requirements_mapped": len(requirements),
    "external_dependencies": sum(r["status"] == "외부 계약 필요" for r in REQUIREMENTS),
    "future_requirements": sum(r["status"] == "후속 범위" for r in REQUIREMENTS),
}
(OUT / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
print(json.dumps(result, ensure_ascii=False))
