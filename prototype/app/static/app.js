const state = { patients: [], patient: null, modelCard: null, summary: null, config: null, view: "overview" };
const featureMeta = {
  tumor_size_mm: { label: "Tumour size", min: 1, max: 150, step: 1, unit: "mm" },
  positive_nodes: { label: "Positive nodes", min: 0, max: 20, step: 1, unit: "nodes" },
  ki67_percent: { label: "Ki-67", min: 0, max: 100, step: 1, unit: "%" },
  genomic_risk_score: { label: "Genomic risk score", min: 0, max: 100, step: 1, unit: "/100" },
  months_since_diagnosis: { label: "Months since diagnosis", min: 0, max: 60, step: 1, unit: "months" }
};
const eventFeatures = {
  tumor_size_mm: ["Tumour size", "mm"], grade: ["Histologic grade", "grade"], positive_nodes: ["Positive lymph nodes", "nodes"],
  stage: ["Tumour stage", "stage"], er_status: ["ER status (1 positive / 0 negative)", "boolean"], pr_status: ["PR status (1 positive / 0 negative)", "boolean"],
  her2_status: ["HER2 status (1 positive / 0 negative)", "boolean"], ki67_percent: ["Ki-67", "%"], genomic_risk_score: ["Genomic risk score", "0–100"], months_since_diagnosis: ["Months since diagnosis", "months"]
};
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const pct = value => `${(Number(value || 0) * 100).toFixed(1)}%`;
const dateFmt = value => value ? new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric" }).format(new Date(value)) : "—";
const dateTimeFmt = value => value ? new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(value)) : "—";
const initials = name => name.replace(/\(.*\)/, "").split(/\s+/).filter(Boolean).slice(0, 2).map(v => v[0]).join("").toUpperCase();
const escapeHtml = value => String(value ?? "").replace(/[&<>'"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[c]));

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json", ...(options.headers || {}) }, ...options });
  const type = response.headers.get("content-type") || "";
  const body = type.includes("json") ? await response.json() : await response.text();
  if (!response.ok) throw new Error(body.detail || body || `Request failed (${response.status})`);
  return body;
}

function toast(message, error = false) {
  const node = $("#toast"); node.textContent = message; node.className = `toast show${error ? " error" : ""}`;
  clearTimeout(toast.timer); toast.timer = setTimeout(() => node.className = "toast", 3000);
}

async function bootstrap() {
  try {
    const [patients, modelCard, summary, config] = await Promise.all([api("/api/patients"), api("/api/model-card"), api("/api/summary"), api("/api/config")]);
    state.patients = patients.items; state.modelCard = modelCard; state.summary = summary; state.config = config;
    $("#disclaimerText").textContent = config.disclaimer;
    renderPatientList(); renderModelCard();
    await selectPatient(state.patients[0].id);
    $("#bootScreen").remove(); $("#appShell").hidden = false;
  } catch (error) { $("#bootScreen strong").textContent = "Prototype could not start"; $("#bootScreen small").textContent = error.message; console.error(error); }
}

function renderPatientList() {
  $("#patientList").innerHTML = state.patients.map(patient => `<button class="patient-option ${state.patient?.patient.id === patient.id ? "active" : ""}" data-patient="${patient.id}"><span class="mini-avatar">${initials(patient.pseudonym)}</span><span><strong>${escapeHtml(patient.pseudonym.replace(" (synthetic)", ""))}</strong><small>${patient.id} · ${escapeHtml(patient.subtype)}</small></span><i class="risk-dot ${patient.risk_band}"></i></button>`).join("");
  $$("[data-patient]").forEach(button => button.addEventListener("click", () => selectPatient(button.dataset.patient)));
}

async function selectPatient(id) {
  state.patient = await api(`/api/patients/${id}`); renderPatientList(); renderPatient();
  if (state.view === "timeline") await renderAudit();
}

function renderPatient() {
  const { patient, state: twin, latest_prediction: prediction, trajectory, events, features } = state.patient;
  $("#patientInitials").textContent = initials(patient.pseudonym); $("#patientName").textContent = patient.pseudonym.replace(" (synthetic)", ""); $("#patientId").textContent = patient.id;
  $("#patientSubtype").textContent = twin.subtype; $("#diagnosisYear").textContent = `Diagnosed ${patient.diagnosis_year || "—"}`; $("#twinVersion").textContent = `v${twin.state_version}`; $("#lastUpdate").textContent = dateFmt(events[0]?.effective_at); $("#heroModelVersion").textContent = prediction.model_version;
  const risk = prediction.risk_probability; $("#riskPercent").textContent = pct(risk); $("#riskGauge").style.setProperty("--risk", `${risk * 360}deg`);
  $("#riskBand").textContent = `${prediction.risk_band} band`; $("#riskBand").className = `risk-band ${prediction.risk_band}`;
  const baselineDelta = (risk - prediction.baseline_probability) * 100; $("#riskCompare").textContent = `${Math.abs(baselineDelta).toFixed(1)} points ${baselineDelta >= 0 ? "above" : "below"} the logistic baseline.`;
  $("#confidenceValue").textContent = prediction.confidence; const confidenceWidth = { high: 94, moderate: 67, low: 35 }[prediction.confidence] || 0; $("#confidenceBar").style.width = `${confidenceWidth}%`;
  $("#completenessValue").textContent = pct(prediction.completeness); $("#completenessDonut").style.setProperty("--complete", `${prediction.completeness * 360}deg`); const observed = features.filter(f => f.observed).length; $("#observedCount").textContent = `${observed}/11`; $("#stateChip").textContent = `${observed} / 11 observed`;
  const quality = prediction.data_quality || (prediction.warnings?.length ? "caution" : "good"); $("#qualityPill").textContent = quality; $("#qualityPill").className = `status-pill ${quality === "good" ? "good" : quality === "limited" ? "limited" : ""}`; $("#modelStamp").textContent = prediction.model_version;
  renderWarnings(prediction.warnings || []); renderTrend(trajectory); renderContributions(prediction.contributions || []); renderFeatures(features); renderTimeline(events, "#recentTimeline"); renderWhatIfControls();
}

function renderWarnings(warnings) {
  $("#warningList").innerHTML = warnings.length ? warnings.map(item => `<div class="warning-item"><b>!</b><span>${escapeHtml(item)}</span></div>`).join("") : `<div class="warning-item ok"><b>✓</b><span>All required quality checks passed for this research estimate.</span></div>`;
}

function renderTrend(points) {
  const node = $("#trendChart"), width = 720, height = 220, pad = { l: 42, r: 18, t: 14, b: 32 };
  if (!points.length) { node.innerHTML = "<p>No predictions yet.</p>"; return; }
  const usableW = width - pad.l - pad.r, usableH = height - pad.t - pad.b, x = i => pad.l + (points.length === 1 ? usableW / 2 : i * usableW / (points.length - 1)), y = value => pad.t + (1 - value) * usableH;
  const path = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.risk_probability).toFixed(1)}`).join(" "); const area = `${path} L${x(points.length - 1)},${height - pad.b} L${x(0)},${height - pad.b} Z`;
  const grid = [0, .25, .5, .75, 1].map(v => `<line x1="${pad.l}" y1="${y(v)}" x2="${width-pad.r}" y2="${y(v)}" stroke="#e5eceb"/><text x="${pad.l-8}" y="${y(v)+3}" text-anchor="end" fill="#839398" font-size="9">${v*100}%</text>`).join("");
  const dots = points.map((p, i) => `<g><circle cx="${x(i)}" cy="${y(p.risk_probability)}" r="4.5" fill="#087f79" stroke="white" stroke-width="2"><title>v${p.state_version}: ${pct(p.risk_probability)} · ${dateFmt(p.created_at)}</title></circle>${(i===0||i===points.length-1)?`<text x="${x(i)}" y="${height-9}" text-anchor="${i===0?'start':'end'}" fill="#7c8d91" font-size="9">${dateFmt(p.created_at)}</text>`:""}</g>`).join("");
  node.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img"><defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1da59a" stop-opacity=".25"/><stop offset="1" stop-color="#1da59a" stop-opacity="0"/></linearGradient></defs>${grid}<path d="${area}" fill="url(#area)"/><path d="${path}" fill="none" stroke="#087f79" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>${dots}</svg>`;
}

function renderContributions(items) {
  const top = items.slice(0, 7), max = Math.max(...top.map(v => Math.abs(v.contribution)), .01);
  $("#contributionChart").innerHTML = top.map(item => { const width = Math.min(48, Math.abs(item.contribution) / max * 48); const side = item.contribution >= 0 ? "raise" : "lower"; return `<div class="contribution-row"><label title="${escapeHtml(item.label)}">${escapeHtml(item.label)}</label><div class="contribution-track"><i class="contribution-bar ${side}" style="width:${width}%"></i></div><span>${item.direction} risk</span></div>`; }).join("");
}

function renderFeatures(features) { $("#featureTable").innerHTML = features.map(item => `<div class="feature-item ${item.observed ? "" : "missing"}"><span>${escapeHtml(item.label)}</span><strong>${escapeHtml(item.display_value)}${item.observed && !["boolean","grade","stage","nodes"].includes(item.unit) ? ` ${escapeHtml(item.unit)}` : ""}</strong></div>`).join(""); }

function renderTimeline(events, selector) {
  const node = $(selector); node.innerHTML = events.map(event => `<div class="timeline-item"><time class="timeline-time">${dateTimeFmt(event.effective_at)}</time><div class="timeline-rail"><i class="timeline-dot"></i></div><div class="timeline-body"><strong>${escapeHtml(event.label)}</strong><p>${escapeHtml(event.display_value)} ${escapeHtml(event.unit || "")} ${event.payload.note ? `· ${escapeHtml(event.payload.note)}` : ""}</p></div><span class="timeline-source">${escapeHtml(event.source)}</span></div>`).join("");
}

async function renderAudit() {
  const id = state.patient.patient.id; const audit = await api(`/api/patients/${id}/audit`); $("#eventCount").textContent = `${state.patient.events.length} events`; renderTimeline(state.patient.events, "#fullTimeline");
  $("#auditList").innerHTML = audit.items.map(item => `<div class="audit-item"><strong>${escapeHtml(item.action.replaceAll("-", " "))}</strong><span>${dateTimeFmt(item.created_at)}</span><code>${escapeHtml(JSON.stringify(item.detail))}</code></div>`).join("");
}

function renderWhatIfControls() {
  const twin = state.patient.state; $("#whatIfControls").innerHTML = Object.entries(featureMeta).map(([feature, meta]) => { const value = twin[feature] ?? Math.round((meta.min + meta.max) / 2); return `<div class="control-group"><div class="control-head"><label for="wi-${feature}">${meta.label}</label><output id="out-${feature}">${value} ${meta.unit}</output></div><input type="range" id="wi-${feature}" data-feature="${feature}" min="${meta.min}" max="${meta.max}" step="${meta.step}" value="${value}"><div class="range-labels"><span>${meta.min}</span><span>${meta.max} ${meta.unit}</span></div></div>`; }).join("");
  $$("#whatIfControls input").forEach(input => input.addEventListener("input", () => { const meta = featureMeta[input.dataset.feature]; $(`#out-${input.dataset.feature}`).textContent = `${input.value} ${meta.unit}`; }));
}

async function runWhatIf(event) {
  event.preventDefault(); const changes = {}; $$("#whatIfControls input").forEach(input => { const original = Number(state.patient.state[input.dataset.feature]); if (!Number.isNaN(original) && Number(input.value) !== original) changes[input.dataset.feature] = Number(input.value); });
  if (!Object.keys(changes).length) return toast("Change at least one scenario input", true);
  try { const result = await api(`/api/patients/${state.patient.patient.id}/what-if`, { method: "POST", body: JSON.stringify({ changes }) }); const current = state.patient.latest_prediction.risk_probability, scenario = result.prediction.risk_probability, delta = (scenario-current)*100; $("#scenarioResult").innerHTML = `<div class="panel-head"><div><span class="panel-kicker">SENSITIVITY RESULT</span><h3>Model response</h3></div><span class="risk-band ${result.prediction.risk_band}">${result.prediction.risk_band}</span></div><div class="scenario-comparison"><div class="scenario-score"><span>Stored twin</span><strong>${pct(current)}</strong></div><div class="scenario-arrow">→</div><div class="scenario-score"><span>Scenario</span><strong>${pct(scenario)}</strong></div></div><div class="scenario-delta">${delta>=0?"+":""}${delta.toFixed(1)} percentage points</div><p class="scenario-warning">${escapeHtml(result.non_causal_notice)}</p>`; } catch(error){ toast(error.message,true); }
}

function renderModelCard() {
  const card = state.modelCard; $("#modelIdentity").innerHTML = `<div><span class="panel-kicker">ACTIVE ARTIFACT</span><h3>${escapeHtml(card.model_name)}</h3><p>${escapeHtml(card.intended_use)}</p></div><code class="model-version">${escapeHtml(card.model_version)}</code>`;
  const metrics = card.metrics.candidate_calibrated, base = card.metrics.baseline_logistic; const items = [["AUROC",metrics.auroc,base.auroc],["AUPRC",metrics.auprc,base.auprc],["Brier score",metrics.brier,base.brier],["Calibration error",metrics.ece,base.ece]];
  $("#modelMetrics").innerHTML = items.map(([label,value,baseline]) => `<article class="metric-card"><div class="metric-title">${label}</div><strong class="metric-value">${Number(value).toFixed(3)}</strong><div class="metric-compare">Logistic baseline: ${Number(baseline).toFixed(3)}</div></article>`).join(""); renderCalibration(card.calibration_curve); $("#limitationsList").innerHTML = card.limitations.map((item,i)=>`<div class="limitation"><b>${String(i+1).padStart(2,"0")}</b><span>${escapeHtml(item)}</span></div>`).join("");
}

function renderCalibration(curve) {
  const width=520,height=275,pad=38,x=v=>pad+v*(width-pad*1.4),y=v=>height-pad-v*(height-pad*1.5); const points=curve.predicted.map((v,i)=>`${x(v)},${y(curve.observed[i])}`).join(" "); const dots=curve.predicted.map((v,i)=>`<circle cx="${x(v)}" cy="${y(curve.observed[i])}" r="4" fill="#087f79"><title>Predicted ${pct(v)}, observed ${pct(curve.observed[i])}</title></circle>`).join("");
  $("#calibrationChart").innerHTML=`<svg viewBox="0 0 ${width} ${height}"><line x1="${pad}" y1="${height-pad}" x2="${width-pad*.4}" y2="${y(1)}" stroke="#b4c4c6" stroke-dasharray="5 5"/><polyline points="${points}" fill="none" stroke="#087f79" stroke-width="2.5"/>${dots}<text x="${width/2}" y="${height-6}" text-anchor="middle" font-size="10" fill="#718488">Mean predicted probability</text><text x="12" y="${height/2}" transform="rotate(-90 12 ${height/2})" text-anchor="middle" font-size="10" fill="#718488">Observed frequency</text></svg>`;
}

function setView(view) {
  state.view=view; $$(".view").forEach(v=>v.classList.toggle("active",v.id===`${view}View`)); $$(".nav-item").forEach(v=>v.classList.toggle("active",v.dataset.view===view)); const titles={overview:["PATIENT DIGITAL TWIN","Overview"],timeline:["PROVENANCE & STATE","Event & audit trail"],whatif:["MODEL SENSITIVITY","What-if laboratory"],model:["GOVERNANCE","Model card"]}; $("#pageEyebrow").textContent=titles[view][0]; $("#pageTitle").textContent=titles[view][1]; if(view==="timeline") renderAudit(); $(".sidebar").classList.remove("open"); window.scrollTo({top:0,behavior:"smooth"});
}

function openEventModal() { const now=new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,16); $("#eventTime").value=now; $("#eventModal").showModal(); updateEventPreview(); }
function updateEventPreview(){const code=$("#eventCode").value,[label,unit]=eventFeatures[code]; $("#eventPreview").textContent=`${label} will update twin ${state.patient?.patient.id||"—"}. Supported range is validated by the API; unit: ${unit}.`;}
async function submitEvent(event,asFhir=false){event.preventDefault();const code=$("#eventCode").value,value=Number($("#eventValue").value),effective=new Date($("#eventTime").value).toISOString(),source=$("#eventSource").value,note=$("#eventNote").value; try { let path=`/api/patients/${state.patient.patient.id}/events`,payload={event_type:code==="months_since_diagnosis"?"follow-up":"observation",effective_at:effective,source,code,value,note}; if(asFhir){path=`/api/patients/${state.patient.patient.id}/fhir`;payload={resourceType:"Observation",id:`demo-${Date.now()}`,status:"final",effectiveDateTime:effective,code:{coding:[{system:"https://oncotwin.local/codes",code:code.replaceAll("_","-")}],text:eventFeatures[code][0]},valueQuantity:{value,unit:eventFeatures[code][1]}};} await api(path,{method:"POST",body:JSON.stringify(payload)}); $("#eventModal").close(); await refreshPatients(); toast(asFhir?"FHIR Observation mapped and appended":"Twin event appended and risk recalculated"); } catch(error){toast(error.message,true);} }
async function refreshPatients(){const patients=await api("/api/patients");state.patients=patients.items;await selectPatient(state.patient.patient.id);}
async function resetDemo(){if(!confirm("Reset all synthetic twins and remove demo changes?"))return;try{await api("/api/admin/reset-demo",{method:"POST",body:JSON.stringify({confirmation:"RESET DEMO"})});const patients=await api("/api/patients");state.patients=patients.items;await selectPatient(state.patients[0].id);toast("Synthetic demonstration reset");}catch(error){toast(error.message,true);}}

function bindEvents(){Object.entries(eventFeatures).forEach(([value,[label]])=>$("#eventCode").insertAdjacentHTML("beforeend",`<option value="${value}">${label}</option>`));$("#eventCode").addEventListener("change",updateEventPreview);$("#addEventButton").addEventListener("click",openEventModal);$("#eventForm").addEventListener("submit",e=>submitEvent(e,false));$("#sendFhirButton").addEventListener("click",e=>submitEvent(e,true));$("#whatIfForm").addEventListener("submit",runWhatIf);$("#resetWhatIf").addEventListener("click",()=>{renderWhatIfControls();$("#scenarioResult").innerHTML='<div class="empty-state"><span>⌁</span><h3>No scenario run yet</h3><p>Adjust one or more supported variables, then run the sensitivity check.</p></div>';});$$(".nav-item").forEach(button=>button.addEventListener("click",()=>setView(button.dataset.view)));$$("[data-view-target]").forEach(button=>button.addEventListener("click",()=>setView(button.dataset.viewTarget)));$("#reportButton").addEventListener("click",()=>window.open(`/api/patients/${state.patient.patient.id}/report?download=true`,"_blank"));$("#resetDemoButton").addEventListener("click",resetDemo);$("#bannerInfo").addEventListener("click",()=>$("#infoModal").showModal());$("#closeInfo").addEventListener("click",()=>$("#infoModal").close());$("#mobileMenu").addEventListener("click",()=>$(".sidebar").classList.toggle("open"));}

bindEvents(); bootstrap();
