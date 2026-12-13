/* views rendered inside the main pane */
const V = {};
V.overview = d => {
  const L = Object.fromEntries(d.latest.map(r => [r.test, r])), pick = ['NT-proBNP', 'LVEF', 'HbA1c', 'TSH', 'Haemoglobin', 'LDL cholesterol', 'Creatinine', 'SpO2'].filter(k => L[k]);
  const dm = d.demographics, p = d.patient;
  return `<div class="hero"><div><h1>${esc(p.name)}</h1><p>${[dm.age || p.age ? (dm.age || p.age) + ' y' : '', (dm.sex || p.sex) === 'F' ? 'Female' : (dm.sex || p.sex) === 'M' ? 'Male' : '', p.city].filter(Boolean).map(esc).join(' &middot; ')} &middot; ${d.counts.records} records &middot; ${d.counts.abnormal} results out of range</p></div></div>
  <div class="kpis">${pick.map(k => kpi(k, fmt(L[k].value) + `<small>${esc(L[k].unit)}</small>`, `${esc(dshow(L[k].date))}${L[k].trend.pct != null ? ' &middot; ' + L[k].trend.verdict : ''}`, L[k].status === 'ok' ? 'good' : 'bad')).join('')}</div>
  ${card('Alerts', alertsHTML(d.flags), 'alertcard')}
  ${card('Health profiles', `<div class="profgrid">${d.profiles.filter(x => x.tests || x.abnormal).map(x => `<a class="prof ${x.abnormal ? 'bad' : 'good'}" href="#profile/${x.key}"><b>${esc(x.title)}</b><span>${x.tests} tests tracked${x.abnormal ? ' &middot; ' + x.abnormal + ' out of range' : ' &middot; all in range'}</span></a>`).join('')}</div>`)}
  ${card('Results needing attention', resultRows(d.latest.filter(r => r.status !== 'ok')) || '')}`;
};
V.trends = d => card('Trends over time', `<div class="chartgrid">${Object.entries(d.series).filter(([, s]) => s.pts.length).map(([n, s]) => `<figure class="chart">${chart(n, s)}</figure>`).join('')}</div>`);
V.results = d => card('All latest results', resultRows(d.latest));
V.timeline = d => card('Timeline', timelineHTML(d.timeline, true));
V.profile = async (d, cat) => {
  const p = await API.get(`/api/patients/${d.patient.id}/profile/${cat}`);
  return `<div class="hero"><div><h1>${esc(p.title)}</h1><p>${p.abnormal} of ${p.tests.length} tracked tests out of range</p></div><div class="exp">
    <a class="btn" href="/api/patients/${d.patient.id}/export?fmt=html&profile=${cat}" target="_blank">Print / PDF</a><a class="btn ghost" href="/api/patients/${d.patient.id}/export?fmt=csv&profile=${cat}">CSV</a><a class="btn ghost" href="/api/patients/${d.patient.id}/export?fmt=json&profile=${cat}">JSON</a></div></div>
  ${card('Tests', p.tests.length ? `<div class="chartgrid">${p.tests.map(t => `<figure class="chart">${chart(t.test, t)}</figure>`).join('')}</div>` : '<p class="small">No tests for this area yet.</p>')}
  ${card('Medicines mentioned', p.medicines.length ? `<ul>${p.medicines.map(m => `<li><b>${esc(m.name)}</b> ${esc([m.dose, m.frequency].filter(Boolean).join(' - '))} <small>(${esc(dshow(m.date))})</small></li>`).join('')}</ul>` : '<p class="small">None.</p>')}
  ${card('Related records', p.records.length ? `<ul>${p.records.map(r => `<li><b>${esc(dshow(r.date))}</b> ${esc(r.title)}</li>`).join('')}</ul>` : '<p class="small">None.</p>')}`;
};
V.export = d => card('Export', `<p>Download the whole record or one health area. HTML opens a print-ready page - use <b>Print &rarr; Save as PDF</b>.</p><div class="profgrid"><div class="prof"><b>Complete record</b><span><a href="/api/patients/${d.patient.id}/export?fmt=html" target="_blank">Print / PDF</a> &middot; <a href="/api/patients/${d.patient.id}/export?fmt=json">JSON</a> &middot; <a href="/api/patients/${d.patient.id}/export?fmt=csv">CSV</a></span></div>${d.profiles.map(x => `<div class="prof"><b>${esc(x.title)}</b><span><a href="/api/patients/${d.patient.id}/export?fmt=html&profile=${x.key}" target="_blank">Print / PDF</a> &middot; <a href="/api/patients/${d.patient.id}/export?fmt=csv&profile=${x.key}">CSV</a> &middot; <a href="/api/patients/${d.patient.id}/export?fmt=json&profile=${x.key}">JSON</a></span></div>`).join('')}</div>`);
V.insights = async (d, _, refresh) => {
  let i; try { i = await API.post(`/api/patients/${d.patient.id}/insights?refresh=${refresh ? 1 : 0}`); } catch (e) { return card('AI analysis', `<p class="note">${esc(e.message)}</p><p class="small">Set GEMINI_API_KEY on the server (free key from aistudio.google.com/api-keys), then reload.</p>`); }
  const L = (a, f) => (a || []).map(f).join('');
  return `<div class="note disc">${esc(i.disclaimer)} <small>Model: ${esc(i.model)}${i.cached ? ' (cached)' : ''}</small> <button class="mini" id="regen">Regenerate</button></div>
  ${card('Summary', `<p>${esc(i.summary)}</p>`)}${card('Key issues', L(i.key_issues, x => `<div class="alert medium"><b>${esc(x.issue)}</b><span>${esc(x.why_it_matters)} <i>${esc(x.evidence)}</i></span></div>`))}
  ${card('Prognosis', `<p>${esc(i.prognosis?.outlook)}</p><div class="two"><div><h4>Helping</h4><ul>${L(i.prognosis?.factors_improving, x => `<li>${esc(x)}</li>`)}</ul></div><div><h4>Hurting</h4><ul>${L(i.prognosis?.factors_worsening, x => `<li>${esc(x)}</li>`)}</ul></div></div><p class="small">Confidence: ${esc(i.prognosis?.confidence)}</p>`)}
  ${card('Predicted risks', L(i.predictions, x => `<div class="alert ${x.likelihood === 'high' ? 'high' : x.likelihood === 'moderate' ? 'medium' : 'low'}"><b>${esc(x.risk)} - ${esc(x.likelihood)} (${esc(x.timeframe)})</b><span>${esc(x.reasoning)}</span></div>`))}
  ${card('Suggested tests', `<div class="tw"><table><tbody>${L(i.suggested_tests, x => `<tr><td><b>${esc(x.test)}</b></td><td>${esc(x.reason)}</td><td>${pill(x.urgency, x.urgency === 'urgent' ? 'bad' : 'stable')}</td></tr>`)}</tbody></table></div><button class="btn" data-near="lab">Find labs near me</button><div id="near-lab"></div>`)}
  ${card('Suggested specialists', `<div class="tw"><table><tbody>${L(i.suggested_specialists, x => `<tr><td><b>${esc(x.specialty)}</b></td><td>${esc(x.reason)}</td><td>${pill(x.urgency, x.urgency === 'urgent' ? 'bad' : 'stable')}</td></tr>`)}</tbody></table></div><button class="btn" data-near="doctor">Find doctors on CareVault</button><button class="btn ghost" data-near="hospital">Find hospitals near me</button><div id="near-hospital"></div><div id="near-doctor"></div>`)}
  ${card('Lifestyle', `<ul>${L(i.lifestyle, x => `<li>${esc(x)}</li>`)}</ul>`)}${card('Questions for the doctor', `<ol class="qa">${L(i.questions_for_doctor, x => `<li>${esc(x)}</li>`)}</ol>`)}
  ${card('Go to emergency care if', `<ul class="redflags">${L(i.red_flags, x => `<li>${esc(x)}</li>`)}</ul>`, 'alertcard')}`;
};
V.share = async d => {
  const sh = await API.get(`/api/patients/${d.patient.id}/shares`);
  return card('Share with a doctor', `<p>Doctors you add can view this profile (read-only). You can remove them at any time; every view is logged.</p><div class="row"><input id="dq" placeholder="Search doctor by name or specialty"><button class="btn" id="dsearch">Search</button></div><div id="dres"></div><h3>Shared with</h3><ul id="dshared">${sh.map(x => `<li>${esc(x.name || 'Doctor')} <small>${esc(x.specialty || '')}</small> <button class="mini" data-unshare="${x.id}">Remove</button></li>`).join('') || '<li class="small">Nobody yet.</li>'}</ul>`);
};
