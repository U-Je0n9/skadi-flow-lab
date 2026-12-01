'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pretty=x=>JSON.stringify(x,null,2);
const roles={code:'Python 코드',llm:'LLM + 구조 검증',tool:'Python + MCP',branch:'조건 함수',subgraph:'하위 StateGraph'};
let DATA, graphId='MAIN', nodeId='load_context', turn=0, step=0, pinned=false, zoom=.8, stateView='patch', timer=null;
const q=new URLSearchParams(location.search);
const current=()=>DATA.traces[turn], currentStep=()=>current().steps[step];
const node=(gid,id)=>DATA.graphs[gid].nodes.find(n=>n.id===id);
function json(el,data){$(el).innerHTML=esc(pretty(data)).replace(/(&quot;.*?&quot;)(\s*:)?/g,(m,s,c)=>`<span class="${c?'json-key':'json-value'}">${s}</span>${c||''}`);}
function updateUrl(){const u=new URL(location.href);u.searchParams.set('version','3');u.searchParams.set('graph',graphId);u.searchParams.set('scenario',current().id);history.replaceState(null,'',u);}

function renderGraph(){
 const g=DATA.graphs[graphId];if(!node(graphId,nodeId))nodeId=g.nodes[0].id;
 $('#graph-tabs').innerHTML=Object.values(DATA.graphs).map(g=>`<button role="tab" data-graph="${g.id}" class="${g.id===graphId?'active':''}" aria-selected="${g.id===graphId}">${esc(g.title)}</button>`).join('');
 $$('[data-graph]').forEach(b=>b.onclick=()=>{graphId=b.dataset.graph;nodeId=DATA.graphs[graphId].nodes[0].id;pinned=false;renderGraph();fit();updateUrl();});
 $('#graph-title').textContent=g.title;$('#graph-description').textContent=g.description;
 const nw=228,nh=104,gap=270,row=155,pad=34;
 const positions=Object.fromEntries(g.nodes.map(n=>[n.id,{x:pad+n.col*gap,y:30+n.level*row}]));
 const width=Math.max(...g.nodes.map(n=>n.col))*gap+nw+pad*2+70,height=Math.max(...g.nodes.map(n=>n.level))*row+nh+75;
 $('#canvas').style.width=width+'px';$('#canvas').style.height=height+'px';
 $('#edges').setAttribute('width',width);$('#edges').setAttribute('height',height);
 let edges='<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10z" fill="#8ca080"/></marker></defs>';
 g.edges.forEach((e,i)=>{const a=positions[e.source],b=positions[e.target];let d,lx,ly;
   if(b.y<=a.y){const lane=Math.max(a.x,b.x)+nw+30+(i%3)*13;d=`M${a.x+nw} ${a.y+nh/2} H${lane} V${b.y+nh/2} H${b.x+nw}`;lx=lane-3;ly=(a.y+b.y)/2+nh/2-8;}
   else if(b.y-a.y>row*1.1){const lane=Math.max(a.x,b.x)+nw+25+(i%3)*12;d=`M${a.x+nw} ${a.y+nh/2} H${lane} V${b.y-18} H${b.x+nw/2} V${b.y}`;lx=lane-4;ly=a.y+nh/2+25;}
   else {const x1=a.x+nw/2,y1=a.y+nh,x2=b.x+nw/2,y2=b.y,mid=(y1+y2)/2;d=`M${x1} ${y1} V${mid} H${x2} V${y2}`;lx=(x1+x2)/2;ly=mid-6;}
   edges+=`<path class="edge" data-from="${e.source}" data-to="${e.target}" d="${d}"/><text class="edge-label" x="${lx}" y="${ly}" text-anchor="middle">${esc(e.label)}</text>`;
 });
 $('#edges').innerHTML=edges;
 $('#nodes').innerHTML=g.nodes.map(n=>`<button class="node" data-node="${n.id}" data-kind="${n.kind}" style="left:${positions[n.id].x}px;top:${positions[n.id].y}px;width:${nw}px;height:${nh}px" aria-label="${esc(n.name)} 상세" aria-pressed="false"><strong>${esc(n.name)}</strong><small>${esc(n.id)} · ${roles[n.kind]}</small>${n.tools.length?`<span class="tools">${esc(n.tools.join(' · '))}</span>`:''}</button>`).join('');
 $$('[data-node]').forEach(b=>{b.onpointerenter=e=>{if(!pinned)selectNode(b.dataset.node);if(e.pointerType!=='touch'){showTooltip(e,b.dataset.node);}};b.onpointermove=placeTooltip;b.onpointerleave=()=>$('#tooltip').hidden=true;b.onfocus=()=>{if(!pinned)selectNode(b.dataset.node);};b.onclick=()=>{pinned=true;selectNode(b.dataset.node);$('#tooltip').hidden=true;};b.ondblclick=()=>{if(DATA.graphs[b.dataset.node]){graphId=b.dataset.node;nodeId=DATA.graphs[graphId].nodes[0].id;renderGraph();fit();}};});
 $('#node-select').innerHTML=g.nodes.map(n=>`<option value="${n.id}">${esc(n.id)} · ${esc(n.name)}</option>`).join('');
 $('#graph-count').textContent=`${g.nodes.length} nodes · ${g.edges.length} edges · 제안 구조`;
 $('#graph-download').href=`graph-${graphId.toLowerCase()}.mmd`;
 applyZoom();selectNode(nodeId);highlight();
}
function applyZoom(){const w=parseFloat($('#canvas').style.width),h=parseFloat($('#canvas').style.height);$('#canvas').style.transform=`scale(${zoom})`;$('#graph-size').style.width=w*zoom+'px';$('#graph-size').style.height=h*zoom+'px';$('#zoom-value').textContent=Math.round(zoom*100)+'%';}
function fit(){zoom=Math.max(.33,Math.min(1,($('#viewport').clientWidth-12)/parseFloat($('#canvas').style.width)));applyZoom();}
function selectNode(id){nodeId=id;$$('[data-node]').forEach(b=>{b.classList.toggle('selected',b.dataset.node===id);b.setAttribute('aria-pressed',String(b.dataset.node===id));});$('#node-select').value=id;const n=node(graphId,id);
 $('#node-detail').innerHTML=`<h3>${esc(n.name)}</h3><span class="node-kind">${roles[n.kind]} · ${graphId}.${n.id}</span>${n.kind==='subgraph'?`<p><button data-enter-graph="${id}">내부 그래프 보기 →</button></p>`:''}<dl>${[['INPUT',n.input],['OUTPUT / STATE',n.output],['실행 위치',n.runtime],['구현 예정 파일','ai/src/skadi_ai/'+n.location],['현재 코드에서 재사용',n.reuse]].map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}<div><dt>MCP 도구</dt><dd>${n.tools.length?n.tools.map(t=>`<button class="tool-tag" data-open-tool="${t}">${esc(t)}</button>`).join(''):'없음'}</dd></div></dl><p class="node-note">${esc(n.note)}</p>`;
 $$('[data-enter-graph]').forEach(b=>b.onclick=()=>{graphId=b.dataset.enterGraph;nodeId=DATA.graphs[graphId].nodes[0].id;renderGraph();fit();updateUrl();});
 $$('[data-open-tool]').forEach(b=>b.onclick=()=>{renderTool(b.dataset.openTool);$('#contracts').scrollIntoView({behavior:'smooth'});});
 $('#unpin').textContent=pinned?'고정 해제':'마우스로 탐색';
}
function showTooltip(e,id){const n=node(graphId,id);$('#tooltip').innerHTML=`<strong>${esc(n.name)}</strong><div>${roles[n.kind]} · ${esc(n.runtime)}</div><div>입력: ${esc(n.input)}</div><div>출력: ${esc(n.output)}</div><div>도구: ${esc(n.tools.join(', ')||'없음')}</div>`;$('#tooltip').hidden=false;placeTooltip(e);}
function placeTooltip(e){const t=$('#tooltip');t.style.left=Math.max(8,Math.min(e.clientX+16,innerWidth-330))+'px';t.style.top=Math.max(8,Math.min(e.clientY+16,innerHeight-t.offsetHeight-10))+'px';}
function highlight(){const path=current().steps.map(s=>s.node),seen=new Set(path),now=currentStep().node;
 $$('[data-node]').forEach(b=>{const full=graphId+'.'+b.dataset.node;b.classList.toggle('in-path',seen.has(full));b.classList.toggle('current',full===now||(graphId==='MAIN'&&now.startsWith(b.dataset.node+'.')));});
 const consecutive=new Set(path.slice(1).map((x,i)=>path[i]+'>'+x));
 $$('.edge').forEach(e=>{const a=graphId+'.'+e.dataset.from,b=graphId+'.'+e.dataset.to;let active=consecutive.has(a+'>'+b);if(graphId==='MAIN'){const mainPath=path.filter(x=>x.startsWith('MAIN.'));active=mainPath.some((x,i)=>x===a&&mainPath[i+1]===b);}e.classList.toggle('active',active);});
 $('#graph-follow-label').textContent=`${current().id} / ${current().stage} · ${currentStep().node} · ${step+1}/${current().steps.length}`;
}
function jumpToStep(scroll=false){const [g,n]=currentStep().node.split('.');graphId=g;nodeId=n;pinned=true;renderGraph();fit();const b=$(`[data-node="${n}"]`);$('#viewport').scrollTop=Math.max(0,parseFloat(b.style.top)*zoom-200);$('#viewport').scrollLeft=Math.max(0,parseFloat(b.style.left)*zoom-$('#viewport').clientWidth/2+110*zoom);updateUrl();if(scroll)$('#flow').scrollIntoView({behavior:'smooth'});}
function stop(){if(timer){clearInterval(timer);timer=null;}$('#play').textContent='▶ 재생';}
function renderTrace(sync=true){const t=current(),s=currentStep(),[g,n]=s.node.split('.');
 $('#scenario-list').innerHTML=DATA.traces.map((c,i)=>`<button data-case="${i}" class="${i===turn?'active':''}" aria-pressed="${i===turn}"><span>${c.id} / ${c.stage}${c.separate?' · 예외':''}</span>${esc(c.question)}</button>`).join('');
 $$('[data-case]').forEach(b=>b.onclick=()=>{stop();turn=+b.dataset.case;step=0;renderTrace();updateUrl();});
 $('#scenario-meta').textContent=`SCENARIO ${t.id} · ${t.separate?'독립 예외':'같은 사건의 연속 대화'} · ${t.stage}`;
 $('#question').textContent=t.question;$('#requirement-tags').innerHTML=t.requirements.map(r=>`<a class="requirement-tag" href="#req-${r}">${r}</a>`).join('');
 $('#step-range').max=t.steps.length-1;$('#step-range').value=step;$('#step-counter').textContent=`${step+1}/${t.steps.length}`;$('#previous').disabled=step===0;$('#next').disabled=step===t.steps.length-1;
 $('#step-rail').innerHTML=t.steps.map((x,i)=>`<button data-step="${i}" class="${i===step?'active':''}">${i+1}. ${esc(x.node)}</button>`).join('');
 $$('[data-step]').forEach(b=>b.onclick=()=>{stop();step=+b.dataset.step;renderTrace();});
 $('#step-owner').textContent=roles[node(g,n).kind]+' · '+s.node;$('#step-name').textContent=node(g,n).name;
 json('#input',s.input);json('#output',s.output);renderState();
 const profile=DATA.output_contracts[t.output_profile];$('#response-shape').innerHTML=`<b>${esc(profile.title)} · 출력 계약</b><ol>${profile.sections.map(x=>`<li>${esc(x)}</li>`).join('')}</ol><small>${esc(profile.rule)}</small>`;
 $('#answer').textContent=t.response;
 const cites=t.final.turn.citations||[];
 if(cites.length){const box=document.createElement('div');box.className='demo-citations';box.innerHTML='<b>출처·딥링크 계약 예시 (합성 문서)</b>'+cites.map(c=>`<div>${esc(c.source_id)} p.${c.page_start} · <code>${esc(c.href)}</code></div>`).join('');$('#answer').appendChild(box);}
 $('#acceptance').innerHTML=t.expected.map(v=>`<li>${esc(v)}</li>`).join('');
 renderCharts(t);renderChecklist(t);
 if(sync&&$('#follow-graph').checked)jumpToStep();else highlight();
 const rail=$('#step-rail'),active=rail.querySelector('.active');if(active)rail.scrollLeft=active.offsetLeft-rail.offsetLeft-30;
}
function renderState(){json('#state',currentStep()[stateView]);$$('[data-state]').forEach(b=>b.classList.toggle('active',b.dataset.state===stateView));}
function renderCharts(t){$('#charts').innerHTML=t.charts.length?`<p class="eyebrow" style="margin-top:22px">SYNTHETIC CHARTS · 같은 시간축 예시</p><div class="chart-grid">${t.charts.map((c,ci)=>{const min=0,max=Math.ceil(Math.max(...t.charts.filter(x=>x.unit===c.unit).flatMap(x=>x.values))*1.1/10)*10||10,points=c.values.map((v,i)=>`${35+i*240/(c.values.length-1)},${125-(v-min)/(max-min)*100}`).join(' ');return `<div class="chart"><p><b>${esc(c.label)}</b> · ${esc(c.unit)}</p><svg viewBox="0 0 310 155" role="img" aria-label="${esc(c.label)} 합성 추이"><path d="M35 25 V125 H280" fill="none" stroke="#d6dfce"/><path d="M35 75 H280" stroke="#e7ecdf"/><text x="9" y="30" font-size="9" fill="#839077">${max}</text><text x="15" y="129" font-size="9" fill="#839077">0</text><polyline points="${points}" fill="none" stroke="${ci?'#cb8650':'#51876b'}" stroke-width="2.5"/><text x="35" y="146" font-size="10" fill="#657563">${c.start}</text><text x="249" y="146" font-size="10" fill="#657563">${c.end}</text></svg><small>계약 예시용 값 · 실제 센서 조회 아님</small></div>`;}).join('')}</div>`:'';}
function renderChecklist(t){const c=t.final.workflow?.checklist;let html='';if((t.stage==='S4'||['06','11','12','13','14','16'].includes(t.id))&&c){const groups=c.groups||[{id:null,title:'현장 점검'}];html='<div class="check-preview"><p class="eyebrow">최종 예상 체크 상태 · 읽기 전용 예시</p>'+groups.map((g,index)=>`<h4>${index+1}. ${esc(g.title)}</h4>${c.items.filter(i=>(i.group_id||null)===g.id).map(i=>`<div><label><input type="checkbox" disabled ${i.done?'checked':''}> ${esc(i.text)}</label><p class="item-reason">${esc(i.rationale||'근거에 따른 이유 확인 필요')}<br><small>${(i.evidence_refs||[]).map(ref=>esc(ref.replace(':',' p.'))).join(' · ')} · 검증: ${esc(i.verification||'pending')}</small></p>${i.status==='held'?'<small class="dependency">항목 보류 · 근거/조건 확인 필요</small>':''}${i.blocked_by?.length?`<small class="dependency">선행 조건 미충족: ${esc(i.blocked_by.join(', '))}</small>`:''}${i.prerequisites_satisfied===false?'<small class="dependency">수행 사실 기록 · 선행 조건 미충족</small>':''}</div>`).join('')}`).join('')+'</div>';}$('#checklist-preview').innerHTML=html;}
function renderTool(name){const t=DATA.tools.find(t=>t.name===name)||DATA.tools[0];$('#tool-list').innerHTML=DATA.tools.map(x=>`<button data-tool="${x.name}" class="${x.name===t.name?'active':''}">${esc(x.name)}<small>${x.status} · ${esc(x.purpose)}</small></button>`).join('');$$('[data-tool]').forEach(b=>b.onclick=()=>renderTool(b.dataset.tool));$('#tool-detail').innerHTML=`<p class="eyebrow">${esc(t.status)} · 제안 계약</p><h3>${esc(t.name)}</h3><p>${esc(t.purpose)}</p><h4>INPUT</h4><pre>${esc(pretty(t.input))}</pre><h4>OUTPUT · 핵심 필드</h4><pre>${esc(pretty(t.output))}</pre><h4>구현 / 재사용</h4><p>${esc(t.implementation)}</p><p class="dependency">${esc(t.dependency)}</p>`;}
function renderRequirements(){const query=$('#requirement-search').value.toLowerCase(),filter=$('#requirement-filter').value;const rows=DATA.requirements.filter(r=>(filter==='all'||r.status===filter)&&pretty(r).toLowerCase().includes(query));$('#coverage-count').textContent=`${rows.length} / ${DATA.requirements.length} 요구사항`;$('#requirements').innerHTML=rows.map(r=>`<details class="requirement" id="req-${r.id}"><summary><code>${r.id}</code><span>${esc(r.text)}</span><b class="status ${r.status==='외부 계약 필요'?'external':r.status==='후속 범위'?'future':''}">${r.status}</b></summary><div><p><b>수용 조건</b> · ${esc(r.acceptance)}</p><p><b>확인할 테스트</b> · <code>${esc(r.test)}</code></p><p><b>담당·의존성</b> · ${esc(r.dependency)}</p>${r.nodes.map(n=>`<button class="node-link" data-jump-node="${n}">${esc(n)} ↗</button>`).join('')}</div></details>`).join('')||'<div class="coverage-empty">해당하는 항목이 없어요.</div>';$$('[data-jump-node]').forEach(b=>b.onclick=()=>{[graphId,nodeId]=b.dataset.jumpNode.split('.');pinned=true;renderGraph();fit();updateUrl();$('#flow').scrollIntoView({behavior:'smooth'});});}
function renderOutputContracts(){
 $('#output-profile-grid').innerHTML=Object.entries(DATA.output_contracts).map(([key,p])=>`<article class="output-profile" id="output-${key}"><h3>${esc(p.title)}</h3><ol>${p.sections.map(x=>`<li>${esc(x)}</li>`).join('')}</ol><p>${esc(p.rule)}</p></article>`).join('');
 const audit=DATA.notion_coverage;
 $('#notion-audit').innerHTML=`<details><summary>노션 원본 ${audit.rows.length}개 행 연결 · 설계 대조</summary><p>${esc(audit.note)}</p><div class="audit-table"><table><thead><tr><th>원본 행</th><th>주체·단계</th><th>시나리오</th><th>범위</th></tr></thead><tbody>${audit.rows.map(r=>`<tr><td><a href="${esc(r.url)}" target="_blank" rel="noreferrer">${r.row} ↗</a></td><td>${esc(r.actor)} · ${esc(r.stage)}</td><td>${r.scenarios.map(id=>`<button data-audit-case="${id}">${id}</button>`).join(' ')}</td><td>${esc(r.scope)}</td></tr>`).join('')}</tbody></table></div></details>`;
 $$('[data-audit-case]').forEach(b=>b.onclick=()=>{stop();turn=DATA.traces.findIndex(t=>t.id===b.dataset.auditCase);step=0;renderTrace();updateUrl();$('#conversation').scrollIntoView({behavior:'smooth'});});
}
function bind(){
 $('#zoom-in').onclick=()=>{zoom=Math.min(1.6,zoom+.1);applyZoom();};$('#zoom-out').onclick=()=>{zoom=Math.max(.25,zoom-.1);applyZoom();};$('#fit').onclick=fit;
 $('#node-select').onchange=e=>{pinned=true;selectNode(e.target.value);};$('#unpin').onclick=()=>{pinned=false;selectNode(nodeId);};
 $('#previous').onclick=()=>{stop();if(step>0)step--;renderTrace();};$('#next').onclick=()=>{stop();if(step<current().steps.length-1)step++;renderTrace();};$('#step-range').oninput=e=>{stop();step=+e.target.value;renderTrace();};
 $('#play').onclick=()=>{if(timer)return stop();if(step===current().steps.length-1)step=0;$('#play').textContent='Ⅱ 정지';timer=setInterval(()=>{if(step>=current().steps.length-1)return stop();step++;renderTrace();},2200);};
 $$('[data-state]').forEach(b=>b.onclick=()=>{stateView=b.dataset.state;renderState();});$('#show-current').onclick=()=>jumpToStep();$('#step-graph').onclick=()=>jumpToStep(true);$('#follow-graph').onchange=e=>{if(e.target.checked)jumpToStep();};
 $('#requirement-search').oninput=renderRequirements;$('#requirement-filter').onchange=renderRequirements;
 addEventListener('keydown',e=>{if(e.key==='Escape'){$('#tooltip').hidden=true;stop();}});
 addEventListener('resize',()=>{if(DATA)fit();});
 addEventListener('hashchange',()=>{if(location.hash.startsWith('#req-')){const el=document.getElementById(location.hash.slice(1));if(el)el.open=true;}});
}
async function main(){document.body.classList.add('loading');const res=await fetch('content.json');if(!res.ok)throw Error('설계 데이터를 불러오지 못했어요. HTTP '+res.status);DATA=await res.json();graphId=DATA.graphs[q.get('graph')]?q.get('graph'):'MAIN';turn=Math.max(0,DATA.traces.findIndex(t=>t.id===q.get('scenario')));$('#stats').innerHTML=[['6','서브그래프'],[DATA.stats.nodes,'제안 노드'],[DATA.stats.tools,'도구 계약'],[DATA.stats.turns,'대화·예외'],[DATA.stats.requirements,'요구사항']].map(([n,l])=>`<div><strong>${n}</strong><span>${l}</span></div>`).join('');$('#decision-grid').innerHTML=DATA.decisions.map((d,i)=>`<article class="decision"><span>0${i+1}</span><h3>${esc(d.title)}</h3><p>${esc(d.text)}</p></article>`).join('');$('#baseline').textContent=`기준 코드 ${DATA.baseline.slice(0,7)} · ${DATA.date} · ${DATA.db_version} · 제안 v3`;renderOutputContracts();bind();renderGraph();fit();renderTrace(false);renderTool(DATA.tools[0].name);renderRequirements();document.body.classList.remove('loading');document.documentElement.dataset.ready='true';}
main().catch(e=>{document.body.classList.remove('loading');$('#graph-description').textContent=e.message;console.error(e);});
