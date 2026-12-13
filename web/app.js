/* router + screens: sign-in, patient onboarding (upload-first), patient app, doctor portal */
const root = () => $('#root');
const NAV = [['overview', 'Overview', '&#9673;'], ['trends', 'Trends', '&#8767;'], ['results', 'Results', '&#9776;'], ['timeline', 'Timeline', '&#9202;'], ['profile/diabetes', 'Profiles', '&#10084;'], ['insights', 'AI analysis', '&#10024;'], ['upload', 'Add records', '&#10133;'], ['export', 'Export', '&#11015;'], ['share', 'Share', '&#128101;']];

function authScreen(mode = 'login') {
  const prov = S.providers;
  root().innerHTML = `<div class="gate"><form id="af" class="authcard"><div class="logo">&#10084;</div><h1>CareVault</h1><p class="small">Your family's health records, organised.</p>
  <div class="sso"><a class="btn sso-g ${prov.google ? '' : 'off'}" href="${prov.google ? '/api/auth/login/google' : '#'}" title="${prov.google ? '' : 'Not configured on this server'}">Continue with Google</a><a class="btn sso-f ${prov.facebook ? '' : 'off'}" href="${prov.facebook ? '/api/auth/login/facebook' : '#'}">Continue with Facebook</a></div><div class="or"><span>or use email</span></div>
  ${mode === 'register' ? `<label>Your name<input name="name" required></label><label>I am a<select name="role"><option value="patient">Patient / family member</option><option value="doctor">Doctor</option></select></label><div id="docf" hidden><label>Medical registration no.<input name="license"></label><label>Specialty<input name="specialty"></label></div>` : ''}
  <label>Email<input name="email" type="email" autocomplete="username" required></label><label>Password<input name="password" type="password" minlength="8" autocomplete="${mode === 'login' ? 'current-password' : 'new-password'}" required></label>
  <button class="btn primary" type="submit">${mode === 'login' ? 'Sign in' : 'Create account'}</button><p class="err" id="aerr"></p>
  <p class="small">${mode === 'login' ? 'New here? <a href="#" id="sw">Create an account</a>' : 'Have an account? <a href="#" id="sw">Sign in</a>'}</p></form></div>`;
  $('#sw').onclick = e => { e.preventDefault(); authScreen(mode === 'login' ? 'register' : 'login'); };
  const role = $('select[name=role]'); if (role) role.onchange = () => $('#docf').hidden = role.value !== 'doctor';
  $('#af').onsubmit = async e => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.target)); try { S.user = await API.post('/api/auth/' + (mode === 'login' ? 'login' : 'register'), f); await start(); } catch (x) { $('#aerr').textContent = x.message; } };
}

async function start() {
  S.user = S.user || await API.get('/api/auth/me').catch(() => null);
  if (!S.user) return authScreen();
  S.patients = await API.get('/api/patients');
  if (S.user.role === 'doctor') return doctorScreen();
  if (!S.patients.length) return onboarding();
  S.pid = S.pid && S.patients.some(p => p.id === S.pid) ? S.pid : S.patients[0].id;
  return appScreen();
}

function topbar() { return `<header class="top"><b>&#10084; CareVault</b><span class="grow"></span>${S.user.role === 'patient' && S.patients.length ? `<select id="psel">${S.patients.map(p => `<option value="${p.id}" ${p.id === S.pid ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}<option value="new">+ New patient...</option></select>` : ''}<span class="who">${esc(S.user.name || S.user.email)} <small>${S.user.role}</small></span><button class="mini" id="lo">Sign out</button></header>`; }
function wireTop() { $('#lo').onclick = async () => { await API.post('/api/auth/logout'); S.user = null; S.pid = null; authScreen(); }; const ps = $('#psel'); if (ps) ps.onchange = () => { if (ps.value === 'new') { location.hash = 'upload'; S.pid = null; return onboarding(); } S.pid = +ps.value; appScreen(); }; }

function onboarding() {
  root().innerHTML = `${topbar()}<main class="wrap narrow"><div class="hero"><div><h1>Create a patient profile</h1><p>Upload the first set of documents - prescriptions, lab reports, scans, discharge summaries. We read name, age, sex, dates and every result from them.</p></div></div><div id="uploadpane"></div></main>`;
  wireTop(); uploadPane($('#uploadpane'), null);
}

async function appScreen() {
  const view = (location.hash.slice(1) || 'overview');
  root().innerHTML = `${topbar()}<div class="layout">${nav(NAV, view.startsWith('profile') ? 'profile/diabetes' : view)}<main class="wrap" id="main"><p class="small">Loading...</p></main></div>`;
  wireTop();
  try { S.dash = await API.get(`/api/patients/${S.pid}/dashboard`); } catch (e) { return $('#main').innerHTML = `<p class="note">${esc(e.message)}</p>`; }
  const [v, arg] = view.split('/'); const m = $('#main');
  if (v === 'upload') return uploadPane(m, S.pid);
  const fn = V[v] || V.overview; m.innerHTML = '<p class="small">Loading...</p>'; m.innerHTML = await fn(S.dash, arg);
  if (v === 'profile') m.insertAdjacentHTML('afterbegin', `<div class="chips">${S.dash.profiles.map(x => `<a class="chip ${x.key === arg ? 'on' : ''}" href="#profile/${x.key}">${esc(x.title.replace(' profile', ''))}</a>`).join('')}</div>`);
  wireMain(m); loadFiles(m);
}

async function loadFiles(m) {
  const recs = await API.get(`/api/patients/${S.pid}/records`).catch(() => []);
  $$('.evf', m).forEach(el => { const r = recs.find(x => x.id === +el.dataset.rec); if (r && r.files.length) el.innerHTML = r.files.map(f => `<a href="/api/files/${f}" target="_blank" class="filelink">&#128206; scan ${f}</a>`).join(' '); });
}

function wireMain(m) {
  $$('[data-delrec]', m).forEach(b => b.onclick = async () => { if (confirm('Remove this record and its files?')) { await API.del('/api/records/' + b.dataset.delrec); appScreen(); } });
  const rg = $('#regen'); if (rg) rg.onclick = async () => { m.innerHTML = '<p class="small">Re-analysing...</p>'; m.innerHTML = await V.insights(S.dash, null, true); wireMain(m); };
  $$('[data-near]', m).forEach(b => b.onclick = () => near(b.dataset.near, b));
  const ds = $('#dsearch'); if (ds) ds.onclick = async () => { const r = await API.get('/api/doctors?q=' + encodeURIComponent($('#dq').value)); $('#dres').innerHTML = r.map(x => `<div class="card2"><b>${esc(x.name || 'Doctor')}</b> <small>${esc(x.specialty || '')}</small> ${x.verified ? pill('verified', 'good') : ''} <button class="mini" data-share="${x.id}">Share</button></div>`).join('') || '<p class="small">No doctors found.</p>'; $$('[data-share]').forEach(b => b.onclick = async () => { await API.post(`/api/patients/${S.pid}/share/${b.dataset.share}`); toast('Shared'); appScreen(); }); };
  $$('[data-unshare]', m).forEach(b => b.onclick = async () => { await API.del(`/api/patients/${S.pid}/share/${b.dataset.unshare}`); appScreen(); });
}

async function near(kind, btn) {
  const box = $('#near-' + kind) || btn.parentElement; box.innerHTML = '<p class="small">Searching nearby...</p>';
  try {
    if (kind === 'doctor') { const sp = S.dash ? '' : ''; const r = await API.get('/api/doctors?q='); box.innerHTML = r.length ? r.map(x => `<div class="card2"><b>${esc(x.name || 'Doctor')}</b> <small>${esc(x.specialty || '')}</small> ${x.verified ? pill('verified', 'good') : ''}</div>`).join('') : '<p class="small">No doctors registered yet.</p>'; return; }
    let r; try { r = await API.get(`/api/patients/${S.pid}/nearby?kind=${kind}`); } catch (e) { if (/city/i.test(e.message)) { const c = prompt('Which city / area are you in?'); if (!c) return box.innerHTML = ''; await API.patch('/api/patients/' + S.pid, { city: c }); r = await API.get(`/api/patients/${S.pid}/nearby?kind=${kind}`); } else throw e; }
    box.innerHTML = `<p class="small">Near ${esc(r.origin.label)} (OpenStreetMap data - confirm hours and availability by phone)</p>` + (r.results.map(x => `<div class="card2"><b>${esc(x.name)}</b> <small>${x.km} km</small><br><small>${esc(x.address || '')} ${x.phone ? '&middot; ' + esc(x.phone) : ''}</small> <a href="${esc(x.map)}" target="_blank" rel="noopener">map</a></div>`).join('') || '<p class="small">Nothing found in this radius.</p>');
  } catch (e) { box.innerHTML = `<p class="note">${esc(e.message)}</p>`; }
}
window.addEventListener('hashchange', () => { if (S.user && S.pid && S.user.role === 'patient') appScreen(); });
(async () => { S.providers = await API.get('/api/auth/providers').catch(() => ({})); start(); })();
