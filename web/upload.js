/* upload-first onboarding & add-records: many files -> one AI read -> review (ask for missing dates) -> save */
function uploadPane(el, pid) {
  el.innerHTML = `<section class="card"><h2>${pid ? 'Add records' : 'Upload documents'}</h2><p class="small">Select as many PDFs and images as you like in one go. Photos are first cleaned like a real scan (cropped, straightened, shadows removed, brightened); only then are they read, and the cleaned copy is what you see. Pages of the same report are grouped automatically. Date, doctor and every value are taken from the documents.</p>
  <label>Files<input id="uf" type="file" multiple accept="application/pdf,image/*"></label><label>Your Gemini API key <small>(optional if the server has one)</small><input id="uk" type="password" placeholder="AIza..." autocomplete="off"></label>
  <button class="btn primary" id="ugo">Read documents</button><pre id="ulog" class="ulog"></pre><div id="urev"></div></section>`;
  $('#ugo').onclick = async () => {
    const files = $('#uf').files; if (!files.length) return toast('Choose files first');
    const fd = new FormData(); Array.from(files).forEach(f => fd.append('files', f)); fd.append('gemini_key', $('#uk').value.trim());
    $('#ugo').disabled = true; $('#ulog').textContent = `Cleaning ${files.length} file(s), then reading them together...`; $('#urev').innerHTML = '';
    try { const x = await API.form('/api/extract', fd); $('#ulog').textContent = `Cleaned ${x.cleanup.length} file(s) (crop, straighten, remove shadows, brighten) and read them with ${x.model}: ${x.records.length} record(s) found.\n` + x.cleanup.map(c => ' - ' + c.name + ': ' + c.steps.join('; ')).join('\n'); review(x, pid); } catch (e) { $('#ulog').textContent = '! ' + e.message; }
    $('#ugo').disabled = false;
  };
}
function review(x, pid) {
  const p = x.patient || {};
  const prof = pid ? '' : `<div class="rv"><h3>Patient (from the documents)</h3><div class="g2"><label>Name<input id="pn" value="${esc(p.name || '')}"></label><label>Age<input id="pa" value="${esc(p.age ?? '')}"></label><label>Sex<select id="ps"><option value="">-</option><option ${p.sex === 'F' ? 'selected' : ''} value="F">Female</option><option ${p.sex === 'M' ? 'selected' : ''} value="M">Male</option></select></label><label>Date of birth<input id="pd" value="${esc(p.dob || '')}" placeholder="YYYY-MM-DD"></label><label>City<input id="pc" placeholder="for nearby labs & doctors"></label></div>${p.name ? '' : '<p class="note">No name found on the documents - please enter it.</p>'}</div>`;
  const cards = x.records.map((r, i) => `<div class="rv" data-i="${i}"><label class="keep"><input type="checkbox" class="k" checked> Save</label><div class="g2"><label>Date<input class="d ${r.date ? '' : 'bad'}" value="${esc(r.date)}" placeholder="YYYY-MM-DD"></label><label>Type<select class="t">${Object.entries(KIND).map(([k, v]) => `<option value="${k}" ${k === r.kind ? 'selected' : ''}>${v}</option>`).join('')}</select></label><label class="w">Title<input class="ti" value="${esc(r.title)}"></label></div>${r.date ? '' : '<p class="note"><b>Date needed</b> - not shown on the document. Enter it so the record sits in the right place in the timeline.</p>'}<p class="small">${esc(r.summary)}</p><p class="small">${r.labs.length} results &middot; ${r.medicines.length} medicines${r.uncertain.length ? ' &middot; unclear: ' + esc(r.uncertain.join('; ')) : ''}</p></div>`).join('');
  $('#urev').innerHTML = `<h3>Review</h3>${prof}${cards}<button class="btn primary" id="usave">Save &amp; build my records</button>`;
  $('#usave').onclick = async () => {
    const recs = []; let bad = null;
    $$('#urev .rv[data-i]').forEach(c => { if (!$('.k', c).checked) return; const r = x.records[+c.dataset.i], d = $('.d', c).value.trim(); $('.d', c).classList.remove('bad'); if (!/^\d{4}(-\d{2}){0,2}$/.test(d)) { $('.d', c).classList.add('bad'); bad = bad || $('.d', c); } recs.push({ date: d, kind: $('.t', c).value, title: $('.ti', c).value.trim() || r.title, data: { ...r, date: d, kind: $('.t', c).value }, source_files: r.source_files.length ? r.source_files : x.files.map(f => f.index) }); });
    if (bad) { bad.focus(); return toast('A date (YYYY-MM-DD or YYYY-MM) is needed for every record.', 6000); }
    if (!recs.length) return toast('Nothing ticked.');
    const body = { batch: x.batch, files: x.files, records: recs }; if (pid) body.patient_id = pid; else { const n = $('#pn').value.trim(); if (!n) return toast('Patient name is required.'); body.new_patient = { name: n, age: +$('#pa').value || null, sex: $('#ps').value || null, dob: $('#pd').value || null, city: $('#pc').value || null }; }
    try { const r = await API.post('/api/import', body); S.pid = r.patient.id; toast('Saved - profile updated'); location.hash = 'overview'; await start(); } catch (e) { toast(e.message, 7000); }
  };
}
