/* sign-in / sign-up: Google, phone (OTP) and email. Patients and doctors share the screen; the role picks the sign-up fields. */
const AUTH = { mode: 'signin', role: 'patient', method: 'phone', phone: null, timer: null };
const err = m => { const e = $('#aerr'); if (e) e.textContent = m || ''; };

function authScreen(mode) {
  if (mode) AUTH.mode = mode;
  const up = AUTH.mode === 'signup', doc = AUTH.role === 'doctor', pr = S.providers || {};
  root().innerHTML = `<div class="gate"><div class="authcard"><div class="logo">&#10084;</div><h1>CareVault</h1>
  <p class="small">${up ? 'Create your account' : 'Sign in to your account'}</p>
  <div class="seg"><button type="button" data-role="patient" class="${!doc ? 'on' : ''}">I am a patient / family</button><button type="button" data-role="doctor" class="${doc ? 'on' : ''}">I am a doctor</button></div>
  <a class="btn sso-g ${pr.google ? '' : 'off'}" ${pr.google ? `href="/api/auth/login/google?role=${AUTH.role}"` : 'role="button" aria-disabled="true" title="Google sign-in is not set up on this server yet"'}>Continue with Google</a>
  ${pr.google ? '' : '<p class="tiny">Google sign-in needs the server administrator to add Google keys.</p>'}
  <div class="or"><span>or</span></div>
  <div class="seg small2"><button type="button" data-method="phone" class="${AUTH.method === 'phone' ? 'on' : ''}">Mobile number</button><button type="button" data-method="email" class="${AUTH.method === 'email' ? 'on' : ''}">Email</button></div>
  <div id="authbody"></div><p class="err" id="aerr" role="alert"></p>
  <p class="small">${up ? 'Already registered? <a href="#" id="sw">Sign in</a>' : 'New here? <a href="#" id="sw">Create an account</a>'}</p>
  <p class="tiny">A record-keeping aid, not medical advice.</p></div></div>`;
  $$('[data-role]').forEach(b => b.onclick = () => { AUTH.role = b.dataset.role; AUTH.phone = null; authScreen(); });
  $$('[data-method]').forEach(b => b.onclick = () => { AUTH.method = b.dataset.method; authScreen(); });
  $('#sw').onclick = e => { e.preventDefault(); AUTH.phone = null; authScreen(up ? 'signin' : 'signup'); };
  AUTH.method === 'phone' ? phoneForm() : emailForm();
}

const docFields = () => AUTH.role === 'doctor' && AUTH.mode === 'signup' ? '<label>Medical registration number<input name="license" required autocomplete="off"></label><label>Specialty<input name="specialty" placeholder="e.g. Cardiology"></label>' : '';

function emailForm() {
  const up = AUTH.mode === 'signup';
  $('#authbody').innerHTML = `<form id="ef">${up ? '<label>Full name<input name="name" required autocomplete="name"></label>' : ''}${docFields()}
    <label>Email<input name="email" type="email" required autocomplete="username"></label>
    <label>Password<input name="password" type="password" minlength="8" required autocomplete="${up ? 'new-password' : 'current-password'}"></label>
    <button class="btn primary" type="submit">${up ? 'Create account' : 'Sign in'}</button></form>`;
  $('#ef').onsubmit = async e => {
    e.preventDefault(); err(); const f = Object.fromEntries(new FormData(e.target)), b = e.target.querySelector('button'); b.disabled = true;
    try { S.user = await API.post('/api/auth/' + (up ? 'register' : 'login'), up ? { ...f, role: AUTH.role } : f); await start(); } catch (x) { err(x.message); b.disabled = false; }
  };
}

function phoneForm() {
  const up = AUTH.mode === 'signup';
  if (AUTH.phone) return codeForm(up);
  $('#authbody').innerHTML = `<form id="pf">${up ? '<label>Full name<input name="name" required autocomplete="name"></label>' : ''}${docFields()}
    <label>Mobile number<input name="phone" type="tel" inputmode="tel" placeholder="98765 43210 or +91..." required autocomplete="tel"></label>
    <button class="btn primary" type="submit">Send code</button></form><p class="tiny">We text you a 6-digit code. Standard SMS charges may apply.</p>`;
  $('#pf').onsubmit = async e => {
    e.preventDefault(); err(); const f = Object.fromEntries(new FormData(e.target)), b = e.target.querySelector('button'); b.disabled = true;
    try { const r = await API.post('/api/auth/phone/start', { phone: f.phone }); AUTH.phone = { number: f.phone, masked: r.to, extra: f, dev: r.dev_code }; codeForm(up); }
    catch (x) { err(x.message); b.disabled = false; }
  };
}

function codeForm(up) {
  const p = AUTH.phone;
  $('#authbody').innerHTML = `<form id="cf"><p>Enter the code sent to <b>${esc(p.masked)}</b></p>${p.dev ? `<p class="note">Development mode - your code is <b>${esc(p.dev)}</b> (no SMS is sent).</p>` : ''}
    <label>6-digit code<input name="code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required autocomplete="one-time-code" autofocus></label>
    <button class="btn primary" type="submit">${up ? 'Verify & create account' : 'Verify & sign in'}</button>
    <button type="button" class="mini" id="resend" disabled>Resend in 45s</button> <button type="button" class="mini" id="chg">Change number</button></form>`;
  let left = 45; const rs = $('#resend'); clearInterval(AUTH.timer);
  AUTH.timer = setInterval(() => { left--; rs.textContent = left > 0 ? `Resend in ${left}s` : 'Resend code'; rs.disabled = left > 0; if (left <= 0) clearInterval(AUTH.timer); }, 1000);
  rs.onclick = async () => { try { const r = await API.post('/api/auth/phone/start', { phone: p.number }); p.dev = r.dev_code; toast('New code sent'); codeForm(up); } catch (x) { err(x.message); } };
  $('#chg').onclick = () => { AUTH.phone = null; clearInterval(AUTH.timer); phoneForm(); };
  $('#cf').onsubmit = async e => {
    e.preventDefault(); err(); const b = e.target.querySelector('button'); b.disabled = true; const x = p.extra || {};
    try {
      const r = await API.post('/api/auth/phone/verify', { phone: p.number, code: new FormData(e.target).get('code'), name: x.name || '', role: AUTH.role, license: x.license || '', specialty: x.specialty || '' });
      S.user = r.user; AUTH.phone = null; clearInterval(AUTH.timer); await start();
    } catch (z) { err(z.message); b.disabled = false; }
  };
}
