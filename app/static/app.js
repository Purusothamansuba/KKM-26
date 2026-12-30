const $=id=>document.getElementById(id), esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const money=n=>n==null?"—":new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:0}).format(n);
const status=s=>'<span class="badge '+esc(s)+'">'+esc(s.replaceAll("_"," "))+'</span>';
const clause=c=>c?'<div class="ref"><strong>§ '+esc(c.id)+'</strong> '+esc(c.text)+(c.page?' · <a target="_blank" rel="noopener" href="'+esc(c.url)+'">PDF p. '+c.page+'</a>':'')+'</div>':'';
let reviewRecord=null;let sources=[];let schemes=[],activeScheme=null,plan=null,audits=[];
async function api(path,body){const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});let data=await r.json();if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:JSON.stringify(data.detail));return data}
function report(e){$("error").textContent=e.message||String(e);$("error").hidden=false}
function clearError(){$("error").hidden=true}
async function run(fn,button){clearError();if(button)button.disabled=true;try{await fn()}catch(e){report(e)}finally{if(button)button.disabled=false}}
function switchTab(tab){document.querySelectorAll(".view").forEach(x=>x.hidden=x.id!==tab);document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x.dataset.tab===tab));$("pageTitle").textContent=({planner:"Project planning",compliance:"Scheme compliance",repository:"Scheme repository",audits:"Audit history"})[tab];if(tab==="audits")run(loadAudits)}
document.querySelectorAll(".nav").forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
async function loadSchemes(){schemes=await api("/api/schemes");$("count").textContent=schemes.length+" checklists";const old=$("schemeSelect").value;$("schemeSelect").innerHTML=schemes.map(s=>'<option value="'+esc(s.id)+'">'+esc(s.name)+' · v'+s.version+'</option>').join("");if(schemes.some(s=>s.id===old))$("schemeSelect").value=old;renderRepo();loadChecklist()}
$("example").onclick=()=>{$("objective").value="I want to solarise all government buildings in my Village Panchayat";$("budget").value=1000000;$("location").value="Rural Village Panchayat";$("owner").value="Government / Panchayat"};
function collectPlan(){const baseline={};document.querySelectorAll("[data-survey]").forEach(x=>baseline[x.dataset.survey]=x.value);return{objective:$("objective").value,budget:$("budget").value?Number($("budget").value):null,location:$("location").value,beneficiary:$("owner").value,baseline}}
$("planForm").onsubmit=e=>{e.preventDefault();run(async()=>{plan=await api("/api/plan",{...collectPlan(),baseline:{}});renderPlan()},e.submitter)};
function renderPlan(){
 const p=plan, result=$("planResult");
 const leads=p.leads?.length?'<div class="card"><h2>Official sources for review</h2><p>Check applicability with the issuing authority before using these sources.</p>'+p.leads.map(r=>'<p>'+sourceLink(r)+' · '+esc(r.categories.join(" / "))+'<br>'+esc(r.summary.slice(0,220))+'</p>').join("")+p.review_pairs.map(r=>'<h3>Possible convergence · review required</h3><p>'+esc(r.names.join(" + "))+'</p>'+esc(r.condition)+' '+sourceLink({name:"Ministry reference",url:r.url})).join("")+'</div>':"";
 if(!p.comparisons.length){result.innerHTML='<div class="card empty">'+esc(p.strategy)+'</div>'+leads;return}
 const comparison=p.comparisons.map(x=>{const s=x.scheme;return '<tr><td><strong>'+esc(s.name)+'</strong><br><small>'+esc(s.categories?.join(" / ")||s.government_level)+' · '+esc(s.agency)+' · '+esc(s.source_type)+' v'+s.version+'</small><br><small>Matched: '+esc(x.matched.join(", ")||"Text similarity")+'</small></td><td>'+status(x.status)+'<br><small>'+esc([...x.issues,...x.missing].join("; "))+'</small></td><td>'+(x.funding_note?esc(x.funding_note):s.share_percent+'%<br><small>Ceiling '+money(s.ceiling)+'</small>')+'</td><td class="money">'+money(x.max_funding)+'<br><small>Balance '+money(x.balance)+'</small></td><td>'+esc(s.timeline)+'</td><td><button class="secondary" data-check="'+esc(s.id)+'">Check</button><button class="secondary" data-pathway="'+esc(s.id)+'" '+(x.status!=="potential_match"?'disabled':'')+'>Pathway</button></td></tr>'}).join("");
 const pending=!p.recommended&&p.comparisons.some(x=>x.status==="needs_information")
 const routeLabel=p.selected_pathway||p.recommended|| (pending?"Awaiting eligibility answers":"No eligible route")
 const convergence=p.convergence.length?p.convergence.map(x=>'<div class="tile"><h3>'+esc(x.names.join(" + "))+'</h3><p>'+esc(x.condition)+'</p>'+x.clauses.map(clause).join("")+'</div>').join(""):pending?'<p>Complete the eligibility questions to check possible convergence.</p>':'<p>No mapped convergence in the checked guidelines.</p>';
 const eligibility=p.questions.map(q=>{
   const field='data-survey="'+esc(q.key)+'"'
   const input=q.kind==="boolean"
    ? '<select '+field+'><option value="">Unknown</option><option value="true" '+(q.answer==="true"?"selected":"")+'>Yes</option><option value="false" '+(q.answer==="false"?"selected":"")+'>No</option></select>'
    : q.kind==="select"
    ? '<select '+field+'><option value="">Select…</option>'+[...q.options,"Other / not listed"].map(v=>'<option '+(v===q.answer?'selected':'')+'>'+esc(v)+'</option>').join("")+'</select>'
    : '<input type="number" min="0" step="any" '+field+' value="'+esc(q.answer)+'" placeholder="Number">'
   return '<div class="question"><small>'+esc(q.scheme)+'</small><label>'+esc(q.label)+input+'</label>'+clause(q.clause)+'</div>'
 }).join("")
 const survey=p.survey.map(q=>'<div class="question"><label>'+esc(q.question)+'</label><input data-survey="'+esc(q.question)+'" value="'+esc(q.answer)+'" placeholder="Enter survey finding or evidence reference"><div class="ref">'+esc(q.references.map(r=>r.scheme_id+" § "+r.clause.id).join(" · "))+'</div></div>').join("");
 const stages=(p.pathways?.[p.selected_pathway]||p.pathway).map((s,i)=>'<div class="stage"><span class="num">'+(i+1)+'</span><div><h3>'+esc(s.stage)+'</h3><p>'+esc(s.action)+'</p><div class="meta"><span><strong>Document:</strong> '+esc(s.document)+'</span><span><strong>Format:</strong> '+esc(s.format)+'</span><span><strong>Authority:</strong> '+esc(s.authority)+'</span></div><div class="ref">Portal: '+esc(s.portal)+'</div>'+clause(s.reference)+'</div></div>').join("");
 result.innerHTML='<div class="card"><div class="cardtitle"><div><h2>Scheme comparison</h2><p>'+p.comparisons.length+(p.comparisons.length===1?' candidate · ':' candidates · ')+esc(p.note)+'</p></div><span class="step">2 / 4</span></div><div class="tablewrap"><table><thead><tr><th>Scheme / agency</th><th>Eligibility</th><th>Funding pattern</th><th>Estimated funding</th><th>Timeline</th><th></th></tr></thead><tbody>'+comparison+'</tbody></table></div><div class="strategy"><strong>Suggested strategy</strong><br>'+esc(p.strategy)+'<p>'+esc(p.selection_basis||"")+'</p></div><h3>Potential convergence</h3><div class="cards">'+convergence+'</div></div><div class="card"><div class="cardtitle"><div><h2>Baseline information and survey</h2><p>Provide the fields required by matched schemes.</p></div><span class="step">3 / 4</span></div>'+eligibility+(survey||'<p>No survey required until a candidate is found.</p>')+'<div class="actions"><button class="primary" id="updatePlan">Recalculate eligibility &amp; funding</button></div></div><div class="card"><div class="cardtitle"><div><h2>Implementation pathway</h2><p>'+esc(routeLabel)+' · '+p.survey.filter(x=>x.complete).length+'/'+p.survey.length+' baseline fields completed. Verify all information before application.</p></div><span class="step">4 / 4</span></div><div class="timeline">'+(stages||(pending?'<p>Recalculate after answering the questions above to see the implementation steps.</p>':'<p>No pathway available.</p>'))+'</div><div class="actions"><button class="secondary" id="downloadPlan">Export plan (JSON)</button></div></div>';
 result.insertAdjacentHTML("beforeend",leads);
 result.querySelectorAll("[data-pathway]").forEach(b=>b.onclick=()=>{plan.selected_pathway=b.dataset.pathway;renderPlan()});
 result.querySelectorAll("[data-check]").forEach(b=>b.onclick=()=>{$("schemeSelect").value=b.dataset.check;loadChecklist();
 const hit=p.comparisons.find(x=>x.scheme.id===b.dataset.check)
 document.querySelectorAll("#checkForm [data-field]").forEach(input=>{
   const value=hit.prefill[input.dataset.field]
   if(value==null||value==="")return
   input.value=String(value)
   if(input.value===""&&input.tagName==="SELECT")input.value="Other / not listed"
 })
 document.querySelectorAll('#checkForm [data-multi="proposed_components"] [data-option]').forEach(box=>{
   if(box.value===hit.prefill.work&&hit.scheme.work_types.includes(box.value))box.checked=true
 })
 switchTab("compliance");window.scrollTo(0,0)});$("updatePlan").onclick=e=>run(async()=>{plan=await api("/api/plan",collectPlan());renderPlan();result.scrollIntoView()},e.currentTarget);$("downloadPlan").onclick=()=>download(plan,"project-plan.json")
}
function loadChecklist(){
 activeScheme=schemes.find(s=>s.id===$("schemeSelect").value);$("checkResult").innerHTML="";if(!activeScheme){$("checklist").innerHTML="";return}
 const s=activeScheme,ruleHTML=r=>{
 let input="",value=r.value;
 if(r.kind==="select")input='<select data-field="'+esc(r.field)+'"><option value="">Select answer…</option>'+[...value,"Other / not listed"].map(v=>'<option>'+esc(v)+'</option>').join("")+'</select>';
 else if(r.kind==="boolean")input='<select data-field="'+esc(r.field)+'" data-type="bool"><option value="">Not answered</option><option value="true">Yes</option><option value="false">No</option></select>';
 else if(r.kind==="number")input='<input type="number" min="0" step="any" data-type="number" data-field="'+esc(r.field)+'" placeholder="Enter number">';
 else if(r.kind==="multi")input='<div data-multi="'+esc(r.field)+'"><label><input type="checkbox" data-none> No prohibited components</label><div class="choices">'+[...value,"Other / unverified component"].map(v=>'<label><input type="checkbox" value="'+esc(v)+'" data-option>'+esc(v)+'</label>').join("")+'</div></div>';
 else input='<input data-field="'+esc(r.field)+'">';
 return '<div class="question"><label>'+esc(r.label)+'</label>'+input+clause(s.clauses.find(c=>c.id===r.clause))+(r.evidence?'<label>Evidence reference — '+esc(r.evidence)+'</label><input data-evidence="'+esc(r.field)+'" placeholder="Document filename / record ID (no contents uploaded)">':'')+'</div>'
 };
 const groups=[...new Set(s.rules.map(r=>r.category))];$("checklist").innerHTML='<div class="card"><div class="cardtitle"><div><h2>'+esc(s.name)+'</h2><p>'+esc(s.guideline_title)+' · Revision '+s.version+' · '+esc(s.source_type)+'</p></div></div><form id="checkForm">'+groups.map(g=>'<h3 style="margin-top:20px">'+esc(g)+'</h3>'+s.rules.filter(r=>r.category===g).map(ruleHTML).join("")+(g==="Compliance"?'<div class="question"><label>Select proposed permissible components</label><div class="choices" data-multi="proposed_components">'+s.work_types.map(v=>'<label><input type="checkbox" data-option value="'+esc(v)+'">'+esc(v)+'</label>').join("")+'<label><input type="checkbox" data-option value="Other / not listed">Other / not listed</label></div>'+clause(s.clauses.find(c=>c.id===(s.references?.work||"3.1")))+'</div>':'')).join("")+'<div class="actions"><button type="submit" class="primary">Validate & record audit</button></div></form></div>';
 document.querySelectorAll("[data-multi]").forEach(group=>{const none=group.querySelector("[data-none]");if(none){none.onchange=()=>{if(none.checked)group.querySelectorAll("[data-option]").forEach(x=>x.checked=false)};group.querySelectorAll("[data-option]").forEach(x=>x.onchange=()=>{if(x.checked)none.checked=false})}});
 $("checkForm").onsubmit=e=>{e.preventDefault();run(async()=>{const answers={},evidence={};document.querySelectorAll("#checkForm [data-field]").forEach(x=>{if(x.value!=="")answers[x.dataset.field]=x.dataset.type==="bool"?x.value==="true":x.dataset.type==="number"?Number(x.value):x.value});document.querySelectorAll("#checkForm [data-multi]").forEach(group=>{const checked=[...group.querySelectorAll("[data-option]:checked")].map(x=>x.value);if(checked.length||group.querySelector("[data-none]:checked"))answers[group.dataset.multi]=checked});document.querySelectorAll("#checkForm [data-evidence]").forEach(x=>{if(x.value.trim())evidence[x.dataset.evidence]=x.value.trim()});const a=await api("/api/check",{scheme_id:s.id,version:s.version,answers,evidence,officer:$("officer").value});renderAudit(a,"checkResult");$("checkResult").scrollIntoView({behavior:"smooth"})},e.submitter)}
}
$("schemeSelect").onchange=loadChecklist;
function download(data,name){const a=document.createElement("a");const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function renderAudit(a,id){const el=$(id);el.innerHTML='<div class="card"><div class="cardtitle"><div><h2>Compliance checklist & audit</h2><p>'+esc(a.scheme_name)+' · v'+a.scheme_version+' · '+esc(a.created_at)+'</p></div>'+status(a.status)+'</div><div class="stats">'+Object.entries(a.counts).map(([k,v])=>'<div class="stat"><small>'+esc(k)+'</small><strong>'+v+'</strong></div>').join("")+'</div><div class="tablewrap"><table><thead><tr><th>Requirement</th><th>Status</th><th>Reason / guideline reference</th><th>Evidence reference</th></tr></thead><tbody>'+a.checks.map(c=>'<tr><td><strong>'+esc(c.label)+'</strong><br><small>'+esc(c.category)+'</small></td><td>'+status(c.status)+'</td><td>'+esc(c.reason)+clause(c.clause)+'</td><td>'+esc(c.evidence||"—")+'</td></tr>').join("")+'</tbody></table></div><p>'+esc(a.disclaimer)+'</p><div class="actions"><button class="secondary" data-export>Export audit (JSON)</button></div></div>';el.querySelector("[data-export]").onclick=()=>download(a,"audit-"+a.id+".json")}
function renderRepo(){const query=$("repoSearch").value.toLowerCase();renderSources(query);const filtered=schemes.filter(s=>[s.name,s.agency,s.summary,s.government_level,...(s.categories||[]),...s.tags].join(" ").toLowerCase().includes(query));$("repoList").innerHTML=filtered.map(s=>'<div class="tile"><div>'+status(s.source_type)+' <span class="badge">v'+s.version+'</span></div><h3>'+esc(s.name)+'</h3><p>'+esc(s.categories?.join(" / ")||s.government_level)+' · '+esc(s.agency)+'</p><p>'+esc(s.summary)+'</p><p>'+(s.funding_pattern?esc(s.funding_pattern):'Ceiling '+money(s.ceiling))+'</p><button class="secondary" data-details="'+esc(s.id)+'">View guidelines</button></div>').join("")||'<p>No records match.</p>';$("repoList").querySelectorAll("[data-details]").forEach(b=>b.onclick=()=>run(()=>details(b.dataset.details)))}
$("repoSearch").oninput=renderRepo;
async function details(id){const revisions=await api("/api/schemes/"+encodeURIComponent(id)+"/history");const s=revisions[0];$("schemeDetails").innerHTML='<div class="card"><div class="cardtitle"><div><h2>'+esc(s.guideline_title)+'</h2><p>'+esc(s.source_type)+' · Effective '+esc(s.effective_date)+' · Current v'+s.version+'</p></div><button class="secondary" id="editCurrent" '+(s.source_type==="official"?"hidden":"")+'>Update guidelines</button></div><p style="overflow-wrap:anywhere">Source: '+esc(s.source_url||"Fictional demo guidelines")+'</p>'+(s.source_type==="official"?'<button class="secondary" data-review="'+esc(s.id)+'">Review mapping</button>':'')+revisions.map(r=>'<details '+(r.version===s.version?"open":"")+'><summary>Revision '+r.version+' · '+esc(r.updated_at)+'</summary>'+documentButton(r)+r.clauses.map(clause).join("")+'</details>').join("")+'</div>';$("editCurrent").onclick=()=>openEditor(s);$("schemeDetails").scrollIntoView()}
function openEditor(s){reviewRecord=null;$("reviewFields").hidden=true;$("editor").hidden=false;const {version,updated_at,...record}=s||{};$("revision").value=version||0;$("recordJson").value=s?JSON.stringify(record,null,2):"";$("editor").scrollIntoView({behavior:"smooth"})}
$("addScheme").onclick=()=>openEditor(null);$("cancelEdit").onclick=()=>{$("editor").hidden=true};$("saveRecord").onclick=e=>run(async()=>{const scheme=JSON.parse($("recordJson").value);if(reviewRecord){
 await api("/api/sources/"+encodeURIComponent(reviewRecord.id)+"/review",{
 expected_version:Number($("revision").value),sha256:reviewRecord.sha256,officer:$("reviewOfficer").value,
 notes:$("reviewNotes").value,starts:$("reviewStarts").value,expires:$("reviewExpires").value,
 period_reference:$("reviewPeriod").value,scheme});
 await refreshSources();
 }else{await api("/api/schemes",{scheme,expected_version:Number($("revision").value)})};$("editor").hidden=true;await loadSchemes();await details(scheme.id)},e.currentTarget);
async function loadAudits(){audits=await api("/api/audits");$("auditList").innerHTML=audits.length?'<div class="tablewrap"><table><thead><tr><th>Scheme</th><th>Officer</th><th>Recorded</th><th>Status</th><th></th></tr></thead><tbody>'+audits.map(a=>'<tr><td>'+esc(a.scheme_name)+'<br><small>v'+a.scheme_version+'</small></td><td>'+esc(a.officer)+'</td><td>'+esc(new Date(a.created_at).toLocaleString())+'</td><td>'+status(a.status)+'</td><td><button class="secondary" data-audit="'+esc(a.id)+'">Open</button></td></tr>').join("")+'</tbody></table></div>':'<div class="empty">No audits yet. Run a scheme compliance check.</div>';$("auditList").querySelectorAll("[data-audit]").forEach(b=>b.onclick=()=>renderAudit(audits.find(a=>a.id===b.dataset.audit),"auditDetails"))}
$("refreshAudits").onclick=()=>run(loadAudits);run(refreshSources)

function sourceLink(r){
 return '<a href="'+esc(r.url)+'" target="_blank" rel="noopener">'+esc(r.name)+'</a>'
}
function renderSources(query){
 const rows=sources.filter(r=>r.status!=="active" && [r.name,r.level,r.summary,r.status,...r.tags].join(" ").toLowerCase().includes(query))
 $("sources").innerHTML='<h2>Scheme listings and government orders</h2><p>New or revised listings appear here automatically. Expiry applies to the published period. Confirm any extension with the issuing department.</p>'+rows.map(r=>'<details><summary>'+status(r.status)+' '+esc(r.name)+' · '+esc(r.categories.join(' / '))+' · v'+r.version+'</summary><p>'+esc(r.summary)+'</p><p>Archive '+esc(r.archive_status||"See document details")+'</p>'+(r.download_error?'<strong>'+esc(r.download_error)+'</strong> · ':'')+(r.document_error?'<strong>'+esc(r.document_error)+'</strong> · ':'')+sourceLink(r)+(r.orders?' · <a href="'+esc(r.orders)+'" target="_blank" rel="noopener">Orders</a>':'')+documentButton(r)+'<button class="secondary" data-source-history="'+esc(r.id)+'">Source history</button>'+(r.sha256?'<button class="secondary" data-review="'+esc(r.id)+'">Review mapping</button>':'')+'<div data-history-panel="'+esc(r.id)+'"></div>'+'<p>Checked '+esc(new Date(r.checked).toLocaleString())+' '+esc(r.period_reference)+'</p></details>').join("")
}
let lastFinished
function showSync(data){
 lastFinished=data.last?.finished
 const last=data.last
 $("syncStatus").textContent=(data.running?"Collecting sources. Cached records remain available. ":"")+(data.automatic?"Daily while running. ":"Manual refresh. ")+(last?sources.length+" records checked through "+new Date(last.finished).toLocaleString()+". "+last.errors.length+(last.errors.length===1?" refresh error. ":" refresh errors. "):"Waiting for first collection. ")
 $("syncStatus").title=last?.errors.join("\n")||""
 $("syncErrors").innerHTML=last?.errors.length?'<details><summary>Source refresh errors ('+last.errors.length+')</summary><ul>'+last.errors.map(e=>'<li>'+esc(e)+'</li>').join("")+'</ul></details>':""
}
$("refreshSources").onclick=e=>run(async()=>{
 const result=await api("/api/sources/refresh",{});
 $("syncStatus").textContent=result.status==="running"?"Source collection is already running.":"Source collection started. Existing records remain available.";
 setTimeout(()=>run(refreshSources),3000);
},e.currentTarget);
async function refreshSources(){
 const data=await api("/api/sources")
 const last=data.last
 sources=data.items
 showSync(data)
 await loadSchemes()
 $("addScheme").hidden=data.automatic||!!last||sources.length>0
 setTimeout(()=>run(pollSources),last?60000:8000)
}

async function pollSources(){
 const data=await api("/api/sources")
 const changed=data.items.length!==sources.length||data.items.some((r,i)=>r.id!==sources[i]?.id||r.version!==sources[i]?.version||r.status!==sources[i]?.status)
 if(changed){$("planResult").innerHTML="";$("schemeDetails").innerHTML="";await refreshSources();return}
 if(data.last && data.last.finished!==lastFinished) {
   sources=data.items
   showSync(data)
   renderRepo()
 }
 setTimeout(()=>run(pollSources),60000)
}

function documentButton(r){
 if(!r.sha256?.match(/^[a-f0-9]{64}$/))return ""
 if(!r.page_count&&!r.source_url)return ""
 return '<div><button class="secondary" data-document="'+esc(r.sha256)+'">Inspect PDF text</button><div></div></div>'
}
document.addEventListener("click",event=>{
 const history=event.target.closest("[data-source-history]");
 if(history){run(async()=>{
 const revisions=await api("/api/sources/"+encodeURIComponent(history.dataset.sourceHistory)+"/history");
 const panel=[...document.querySelectorAll("[data-history-panel]")].find(p=>p.dataset.historyPanel===history.dataset.sourceHistory);
 panel.innerHTML=revisions.map(r=>'<details><summary>v'+r.version+' · '+esc(r.updated_at)+' · '+esc(r.status)+'</summary><p>'+esc(r.sha256||"No document fingerprint")+'</p>'+sourceLink(r)+documentButton(r)+'</details>').join("");
 },history);return}
 const review=event.target.closest("[data-review]");
 if(review){run(async()=>{
 const revisions=await api("/api/sources/"+encodeURIComponent(review.dataset.review)+"/history");
 const r=revisions[0];openEditor(r.scheme||null);reviewRecord=r;
 $("reviewFields").hidden=false;$("revision").value=r.version;
 $("reviewStarts").value=r.starts||"";$("reviewExpires").value=r.expires||"";
 $("reviewPeriod").value=r.period_reference||"";
 if(!r.scheme)$("recordJson").value=JSON.stringify({id:r.id,name:r.name,source_type:"official",source_url:r.url},null,2);
 },review);return}
 const b=event.target.closest("[data-document]")
 if(!b)return
 run(async()=>{
   const base="/api/documents/"+encodeURIComponent(b.dataset.document)
   const pages=await api(base+"/pages")
   const panel=b.nextElementSibling
   panel.innerHTML='<p>Search aids only. Check wording and amounts against the original scan. <a href="'+base+'/pdf">Download saved PDF</a></p><input type="search" aria-label="Search PDF text" placeholder="Find a phrase or topic"><div></div>'
   const input=panel.querySelector("input")
   input.oninput=()=>{
     const q=input.value.trim().toLowerCase()
     input.nextElementSibling.innerHTML=pages.filter(p=>[p.text,...p.topics].join(" ").toLowerCase().includes(q)).map(p=>
       '<details><summary>Page '+p.number+' · '+esc(p.method)+' · '+esc(p.topics.join(", "))+'</summary><p style="overflow-wrap:anywhere">'+esc(p.text||"No readable text. Inspect the PDF.")+'</p></details>').join("")||"<p>No matching pages.</p>"
   }
   input.oninput()
   input.focus()
 },b)
})
