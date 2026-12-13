/* fixed-design-size SVG trend chart (never stretched): s = {unit, ref:[lo,hi], pts:[{d,v}]} */
function chart(name, s) {
  const W = 360, H = 190, L = 50, R = 22, T = 26, B = 30, pts = s.pts; if (!pts.length) return '';
  const t0 = Math.min(...pts.map(p => dts(p.d))), t1 = Math.max(...pts.map(p => dts(p.d))), pad = Math.max((t1 - t0) * .08, 864e5 * 20), a = t0 - pad, b = t1 + pad;
  const X = d => L + (dts(d) - a) / (b - a) * (W - L - R), vals = pts.map(p => p.v).concat(s.ref.filter(v => v != null));
  let lo = Math.min(...vals), hi = Math.max(...vals); lo = lo >= 0 ? Math.max(0, lo - (hi - lo) * .15 - (lo === hi ? 1 : 0)) : lo * 1.15; hi = hi + (hi - lo) * .12 + (lo === hi ? 1 : 0);
  const Y = v => T + (hi - v) / (hi - lo) * (H - T - B), ok = v => (s.ref[0] == null || v >= s.ref[0]) && (s.ref[1] == null || v <= s.ref[1]);
  const o = [`<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(name)} trend"><text x="${L}" y="16" class="ct">${esc(name)} <tspan class="cu">(${esc(s.unit)})</tspan></text>`];
  const z0 = Math.max(s.ref[0] == null ? lo : s.ref[0], lo), z1 = Math.min(s.ref[1] == null ? hi : s.ref[1], hi);
  if (s.ref.some(v => v != null) && z1 > z0) o.push(`<rect x="${L}" y="${Y(z1).toFixed(1)}" width="${W - L - R}" height="${(Y(z0) - Y(z1)).toFixed(1)}" class="refband"/>`);
  o.push(`<line x1="${L}" y1="${T}" x2="${L}" y2="${H - B}" class="ax"/><line x1="${L}" y1="${H - B}" x2="${W - R}" y2="${H - B}" class="ax"/>`);
  [lo, (lo + hi) / 2, hi].forEach(v => o.push(`<text x="${L - 4}" y="${(Y(v) + 3).toFixed(1)}" class="tk" text-anchor="end">${fmt(+v.toPrecision(2))}</text>`));
  const seen = new Set(); pts.forEach(p => { const y = p.d.slice(0, 7); if (!seen.has(y)) { seen.add(y); o.push(`<text x="${X(p.d).toFixed(1)}" y="${H - B + 16}" class="tk" text-anchor="middle">${MON[+p.d.slice(5, 7) - 1] || ''} ${p.d.slice(2, 4)}</text>`); } });
  const xy = pts.map(p => [X(p.d), Y(p.v)]); if (xy.length > 1) o.push(`<polyline class="ln" points="${xy.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ')}"/>`);
  pts.forEach((p, i) => { const [x, y] = xy[i], last = i === xy.length - 1, first = i === 0, below = xy.length > 1 && ((!last && xy[i + 1][1] < y) || (last && xy[i - 1][1] < y));
    o.push(`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4" class="${ok(p.v) ? 'pt ok' : 'pt'}"><title>${esc(dshow(p.d))}: ${fmt(p.v)}</title></circle><text x="${(x + (last && xy.length > 1 ? -6 : first && xy.length > 1 ? 6 : 0)).toFixed(1)}" y="${Math.min(below ? y + 16 : y - 8, H - B - 5).toFixed(1)}" class="vl" text-anchor="${last && xy.length > 1 ? 'end' : first && xy.length > 1 ? 'start' : 'middle'}">${fmt(p.v)}</text>`); });
  return o.join('') + '</svg>';
}
