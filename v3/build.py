"""Build the v3 proposal independently from preserved v2 runtime snapshots."""

import hashlib
import json
import shutil
from pathlib import Path

from contracts import OUTPUT_CONTRACTS, contract_markdown, output_contract_markdown
from model import (
    BASELINE,
    DB_VERSION,
    DECISIONS,
    DESIGN_DATE,
    GRAPHS,
    REQUIREMENTS,
    TOOLS,
)
from scenarios import build_traces

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "dist" / "v3"
OUT.mkdir(parents=True, exist_ok=True)
traces = build_traces(GRAPHS)
notion_coverage = json.loads((HERE / "notion-coverage.json").read_text())


def mermaid(graph):
    lines = ["flowchart TD"]
    for n in graph["nodes"]:
        # ASCII IDs and quoted plain labels avoid Mermaid punctuation issues.
        label = n["id"] + " · " + n["name"]
        label = label.replace('"', "'")
        lines.append(f'    {n["id"]}["{label}"]')
    for e in graph["edges"]:
        label = e["label"].replace('"', "'").replace("|", "/")
        lines.append(
            f"    {e['source']} -->"
            + (f'|"{label}"|' if label else "")
            + f" {e['target']}"
        )
    return "\n".join(lines)


def table_cell(text):
    return str(text).replace("|", " / ").replace("\n", "<br>")


payload = {
    "version": "3",
    "kind": "proposal",
    "baseline": BASELINE,
    "date": DESIGN_DATE,
    "db_version": DB_VERSION,
    "notice": "설계 계약 재생 · 합성 데이터 · 실제 LLM/DB/MCP 실행 아님",
    "graphs": GRAPHS,
    "tools": TOOLS,
    "requirements": REQUIREMENTS,
    "decisions": DECISIONS,
    "traces": traces,
    "output_contracts": OUTPUT_CONTRACTS,
    "notion_coverage": notion_coverage,
    "stats": {
        "stages": 6,
        "graphs": len(GRAPHS),
        "nodes": sum(len(g["nodes"]) for g in GRAPHS.values()),
        "tools": len(TOOLS),
        "requirements": len(REQUIREMENTS),
        "turns": len(traces),
    },
}
(OUT / "content.json").write_text(
    json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
for name in ("index.html", "style.css", "app.js"):
    shutil.copyfile(HERE / name, OUT / name)

doc = [
    "# SKADI AI · LangGraph / MCP v3 설계\n",
    "기준일: "
    + DESIGN_DATE
    + " · DB: "
    + DB_VERSION
    + " · 기준 코드: `"
    + BASELINE
    + "`\n",
    "> 설계 및 구현 계획. 서비스 구현/실제 연동 완료와 구분한다. 노드·도구·대조표는 사이트와 같은 model.py에서 생성한다.\n",
    (HERE / "design-notes.md")
    .read_text()
    .replace("{{TURN_CONTRACT}}", contract_markdown())
    .replace("{{OUTPUT_CONTRACTS}}", output_contract_markdown())
    .replace("{{DB_CONTRACT}}", (HERE / "db-contract.md").read_text())
    .replace("{{MODEL_PLAN}}", (HERE / "model-plan.md").read_text()),
]
roles = {
    "code": "Python 코드",
    "llm": "LLM + 구조 검증",
    "tool": "Python + MCP",
    "branch": "조건 함수",
    "subgraph": "하위 StateGraph",
}
for i, (gid, g) in enumerate(GRAPHS.items(), 8):
    doc += [
        f"\n## {i}. {g['title']}",
        g["description"],
        "\n```mermaid\n" + mermaid(g) + "\n```",
        "\n| 등록 예정 노드 | 실행 주체/위치 | 입력 | 출력/State | MCP | 현재 재사용 위치 / 조건 |",
        "|---|---|---|---|---|---|",
    ]
    for n in g["nodes"]:
        doc.append(
            "| "
            + " | ".join(
                table_cell(x)
                for x in [
                    f"`{n['id']}` · {n['name']}",
                    roles[n["kind"]] + " · AI API / `" + n["location"] + "`",
                    n["input"],
                    n["output"],
                    ", ".join(n["tools"]) or "없음",
                    n["reuse"] + " — " + n["note"],
                ]
            )
            + " |"
        )
    (OUT / f"graph-{gid.lower()}.mmd").write_text(mermaid(g) + "\n")
doc += [
    "\n## 16. MCP 도구 계약",
    "현재 12개 도구의 경계를 유지하고, 필요한 3개를 추가하는 제안이다. 아래 출력은 핵심 계약의 예이며 전체 JSON Schema 구현은 다음 단계다. 공통 반환은 `{data, error, meta}`로 통일하고 실패/빈 결과를 구분한다. 인증은 런타임 컨텍스트로만 전달한다.",
]
for t in TOOLS:
    doc += [
        f"\n### `{t['name']}` · {t['status']}",
        t["purpose"],
        "입력:\n```json\n"
        + json.dumps(t["input"], ensure_ascii=False, indent=2)
        + "\n```",
        "출력 핵심:\n```json\n"
        + json.dumps(t["output"], ensure_ascii=False, indent=2)
        + "\n```",
        "구현: " + t["implementation"],
        "의존성: " + t["dependency"],
    ]
doc += [
    "\n## 17. 요구사항 추적 및 수용 조건",
    "**설계 반영은 구현 통과를 뜻하지 않는다.** 각 항목은 노드와 수용 조건까지 연결했으며, 외부 계약 필요/후속 범위를 별도로 표시한다.",
    "| ID | 요구사항 | 연결 노드 | 확인할 테스트 | 수용 조건 | 상태/담당 |",
    "|---|---|---|---|---|---|",
]
for r in REQUIREMENTS:
    doc.append(
        "| "
        + " | ".join(
            table_cell(x)
            for x in [
                r["id"],
                r["text"],
                ", ".join(r["nodes"]),
                r["test"],
                r["acceptance"],
                r["status"] + " · " + r["dependency"],
            ]
        )
        + " |"
    )
doc += [
    "\n## 18. 표의 전체 대화와 예외 시나리오",
    "사이트에서는 아래 각 턴의 노드별 입력/출력/전후 State를 볼 수 있다. 합성 문서 ID `DEMO-*`, 태그 `DEMO-*`, 수치는 화면/계약 검토용이며 실제 매뉴얼 지시 또는 API 응답이 아니다. 실제 코드에서 재현하려면 위 수용 테스트를 구현해야 한다.",
]
doc += [
    "### 노션 원본 23행 대조",
    "원본의 사용자·관리자 행도 누락하지 않고 연결한다. 아래 매핑은 설계 점검이며 실제 서비스 완료 판정이 아니다.",
    "| 원본 행 | 주체·단계 | 확인 시나리오 | 범위 |",
    "|---|---|---|---|",
]
for row in notion_coverage["rows"]:
    doc.append(
        f"| [{row['row']}]({row['url']}) | {row['actor']} · {row['stage']} | {', '.join(row['scenarios'])} | {row['scope']} |"
    )
for t in traces:
    doc += [
        f"\n### {t['id']}. {t['question']} · {t['stage']}",
        "연결 요구사항: " + ", ".join(t["requirements"]),
        "출력 계약: "
        + OUTPUT_CONTRACTS[t["output_profile"]]["title"]
        + " — "
        + " → ".join(OUTPUT_CONTRACTS[t["output_profile"]]["sections"]),
        "입력 선반영: `"
        + (" → ".join(t["input_phase"]) or "사용자 보고 저장 / 변경 없으면 통과")
        + "`",
        "작업 계획: `"
        + json.dumps(t["tasks"], ensure_ascii=False)
        + "` · control: `"
        + str(t["control"])
        + "`",
        "서브그래프 경로(첫 작업; 전체는 사이트 State 참조): `"
        + " → ".join(t["path"])
        + "`",
        "후처리: `" + " → ".join(t["phase_path"]) + "`",
        "기대 출력 형태:\n\n"
        + "\n".join("> " + line for line in t["response"].splitlines()),
        "수용 조건: " + " / ".join(t["expected"]),
    ]
doc += [
    "\n## 19. 이번 산출물과 다음 구현의 경계",
    "이번 작업: 실제 소스 대조, S1~S6/후처리 설계, 제안 노드·도구·State·API 계약, 요구사항 추적표, v3 학습 사이트와 합성 경로 검증.\n\n아직 하지 않은 작업: 서비스 AI 코드 변경, DB/BE/FE 계약 구현, 실제 모델 호출 평가, 실제 문서/센서 E2E. 학습 사이트의 공개 배포와 서비스 구현 완료는 별개다.\n\n설계상 전 항목의 처리 경로를 마련했지만 외부 계약 필요 항목은 해당 구현과 통합 테스트를 마쳐야 완료다. 자동 체크리스트 항목 추가(F01)는 원본 표의 후속 범위로 유지한다.",
]
text = "\n\n".join(doc) + "\n"
(OUT / "design-v3.md").write_text(text, encoding="utf-8")
(ROOT / "dist" / "design-v3.md").write_text(text, encoding="utf-8")
project_doc = ROOT.parent / "final-project" / "ai" / "docs" / "langgraph-v3-design.md"
if project_doc.parent.is_dir():
    project_doc.write_text(text, encoding="utf-8")
(OUT / "build-info.json").write_text(
    json.dumps(
        {
            "version": "3",
            "baseline": BASELINE,
            "sha256": hashlib.sha256(text.encode()).hexdigest(),
        },
        indent=2,
    )
)
print(f"v3 proposal built: {payload['stats']}; design: {project_doc}")
