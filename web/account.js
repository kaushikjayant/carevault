/* account page (patients and doctors) + admin doctor-verification queue */
function accountScreen() {
  const u = S.user, doc = u.role === 'doctor';
  root().innerHTML = `${topbar()}<main class="wrap narrow"><div class="hero"><div><h1>My account</h1><p>${esc(u.role)}${doc ? (u.verified ? ' <span class="badge ok">verified</span>' : ' <span class="badge wait">awaiting verification</span>') : ''}</p></div><a class="btn ghost" href="#" id="back">&larr; Back</a></div>
  <section class="card"><h2>Profile</h2><form id="pf2"><label>Name<input name="name" value="${esc(u.name || '')}"></label>${doc ? `<label>Specialty<input name="specialty" value="${esc(u.specialty || '')}"></label><label>Medical registration number<input name="license" placeholder="changing this needs re-verification"></label>` : ''}<button class="btn primary">Save</button></form></section>
  <section class="card"><h2>Sign-in methods</h2><p>Email: <b>${esc(u.email || 'not added')}</b></p><p>Mobile: <b>${esc(u.phone || 'not added')}</b></p><p>Provider: ${esc(u.provider)}</p>
  ${u.email ? '' : '<div class="row"><input id="newemail" type="email" placeholder="add an email"><button class="btn" id="addemail">Add</button></div>'}
  ${u.phone ? '' : '<div class="row"><input id="newphone" type="tel" placeholder="add a mobile number"><button class="btn" id="sendlink">Send code</button></div><div class="row" id="linkrow" hidden><input id="linkcode" inputmode="numeric" maxlength="6" placeholder="6-digit code"><button class="btn" id="dolink">Verify</button></div>'}
  ${u.email ? '<h3>Password</h3><div class="row"><input id="newpw" type="password" minlength="8" placeholder="new password (8+ characters)"><button class="btn" id="setpw">Set</button></div>' : ''}<p class="err" id="aerr2"></p></section>
  ${u.admin ? '<section class="card"><h2>Doctor verification queue</h2><div id="adminq"><p class="small">Loading...</p></div></section>' : ''}</main>`;
  wireTop(); $('#back').onclick = e => { e.preventDefault(); location.hash = ''; start(); };
  const e2 = m => $('#aerr2').textContent = m || '', reload = async () => { S.user = await API.get('/api/auth/me'); accountScreen(); };
  $('#pf2').onsubmit = async e => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.target)); Object.keys(f).forEach(k => !f[k] && delete f[k]); try { S.user = { ...S.user, ...(await API.patch('/api/account', f)) }; toast('Saved'); accountScreen(); } catch (x) { e2(x.message); } };
  const ae = $('#addemail'); if (ae) ae.onclick = async () => { try { await API.post('/api/account/email', { email: $('#newemail').value }); await reload(); } catch (x) { e2(x.message); } };
  const sl = $('#sendlink'); if (sl) sl.onclick = async () => { try { const r = await API.post('/api/auth/phone/start', { phone: $('#newphone').value }); $('#linkrow').hidden = false; toast(r.dev_code ? 'Dev code: ' + r.dev_code : 'Code sent to ' + r.to, 8000); } catch (x) { e2(x.message); } };
  const dl = $('#dolink'); if (dl) dl.onclick = async () => { try { await API.post('/api/account/link-phone', { phone: $('#newphone').value, code: $('#linkcode').value }); await reload(); } catch (x) { e2(x.message); } };
  const sp = $('#setpw'); if (sp) sp.onclick = async () => { try { await API.post('/api/account/password', { new_password: $('#newpw').value, current_password: '' }); toast('Password set'); $('#newpw').value = ''; } catch (x) { e2(/Current/.test(x.message) ? (() => { const c = prompt('Enter your current password'); return c ? API.post('/api/account/password', { new_password: $('#newpw').value, current_password: c }).then(() => toast('Password changed')).catch(y => e2(y.message)) : null; })() : x.message); } };
  if (u.admin) adminQueue();
}
async function adminQueue() {
  const box = $('#adminq'), rows = await API.get('/api/admin/doctors?status=pending').catch(x => { box.innerHTML = `<p class="note">${esc(x.message)}</p>`; return null; }); if (!rows) return;
  box.innerHTML = rows.length ? `<div class="tw"><table><thead><tr><th>Name</th><th>Contact</th><th>Registration no.</th><th>Specialty</th><th></th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(r.name || '-')}</td><td>${esc(r.email || r.phone || '')}</td><td>${esc(r.license || '')}</td><td>${esc(r.specialty || '')}</td><td><button class="mini" data-ok="${r.id}">Approve</button> <button class="mini" data-no="${r.id}">Reject</button></td></tr>`).join('')}</tbody></table></div><p class="small">Check each registration number on the state medical council register before approving.</p>` : '<p class="small">No doctors are waiting.</p>';
  $$('[data-ok]', box).forEach(b => b.onclick = async () => { await API.post(`/api/admin/doctors/${b.dataset.ok}/verify`, { approve: true }); adminQueue(); });
  $$('[data-no]', box).forEach(b => b.onclick = async () => { const n = prompt('Reason for rejecting (optional)') || ''; await API.post(`/api/admin/doctors/${b.dataset.no}/verify`, { approve: false, note: n }); adminQueue(); });
}
