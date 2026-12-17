/* Domain scorecard, shared by admin.html (Scorecard builder) and dashboard.html (Scorecard page).
   Layout follows the printed Lagos scorecard: S/N · domain · indicator · source · numerator, denominator and value in percent per period,
   each cell coloured by the score matrix (Green / Amber / Red / No information).
   A scorecard: {id, title, bands:{green, amber}, years:[...], rows:[{id, area, name, source, numLabel, denLabel, type, dir, v:{year: raw}}]}
   type: pct (rated) · ctx (percent, not rated) · num (count, not rated).  dir: higher | lower (lower rates on 100 − value).
   A raw cell value is a number (98.5 or 98.5%) or a fraction (12/40 → 30.0). */
(function(){
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmtN = n => n == null ? '—' : Number(n).toLocaleString('en-GB', {maximumFractionDigits: 2});
  /* Labels follow the workbook's Scorecard sheet legend. */
  const COL = {green:{bg:'var(--good)', label:'On Track'}, amber:{bg:'var(--fair)', label:'Progress'}, red:{bg:'var(--poor)', label:'Not on Track'},
    none:{bg:'var(--nod)', label:'No data'}, check:{bg:'var(--chk-t)', label:'Check data (above 100%)'},
    ctx:{bg:'var(--surface)', label:'Percent, not rated'}, num:{bg:'var(--surface)', label:'Count, not rated'}};

  const parse = raw => {
    const t = String(raw ?? '').trim().replace(/,/g, ''); if (!t) return null;
    const m = t.match(/^(-?\d*\.?\d+)\s*\/\s*(-?\d*\.?\d+)$/);
    if (m) return +m[2] ? +m[1] / +m[2] * 100 : null;
    const n = Number(t.replace(/%$/, '')); return isFinite(n) ? n : null;
  };
  const rate = (s, r, v) => {
    if (r.type === 'num' || r.type === 'ctx') return v == null ? 'none' : r.type;
    if (v == null) return 'none';
    if (v > 100) return 'check';
    const x = r.dir === 'lower' ? 100 - v : v;
    return x >= s.bands.green ? 'green' : x >= s.bands.amber ? 'amber' : 'red';
  };
  /* [numerator, denominator] of a fraction value ("12/40"), or null. */
  const fracOf = raw => { const m = String(raw ?? '').replace(/,/g, '').match(/^\s*(-?\d*\.?\d+)\s*\/\s*(-?\d*\.?\d+)\s*$/); return m ? [+m[1], +m[2]] : null; };
  const fmt = (r, v) => v == null ? '' : r.type === 'num' ? fmtN(v) : v.toFixed(1);
  /* Domain groups in first-seen order. Rows carrying a domain number (group) are grouped by it,
     so two domains with the same name stay separate; otherwise rows are grouped by area name. */
  const gkey = r => r.group != null ? 'g' + r.group : 'a:' + (r.area || 'Unassigned');
  const areas = s => { const seen = new Map(); s.rows.forEach(r => { const k = gkey(r); if (!seen.has(k)) seen.set(k, {key:k, label:r.area || 'Unassigned', group:r.group}); }); return [...seen.values()]; };
  const inArea = (s, a) => s.rows.filter(r => gkey(r) === a.key);
  function stats(s, rows, y){
    const c = {green:0, amber:0, red:0, none:0, check:0};
    rows.forEach(r => { if (r.type === 'pct') c[rate(s, r, parse(r.v[y]))]++; });
    const rated = c.green + c.amber + c.red;
    return {...c, rated, score: rated ? Math.round((c.green * 100 + c.amber * 50) / rated) : null};
  }
  const cellStyle = k => `background:${COL[k].bg};color:${k === 'num' || k === 'ctx' || k === 'check' ? 'var(--ink)' : '#111'}`;
  const bandText = s => ({green:`${s.bands.green}% – 100%`, amber:`${s.bands.amber}% – ${s.bands.green - 1}%`, red:`less than ${s.bands.amber}%`, none:'No information'});
  function legend(s){
    const t = bandText(s);
    return `<div class="sc-legend"><span class="sm" style="font-weight:700">Score matrix</span>${['green', 'amber', 'red', 'none'].map(k => `<span><span class="sc-sw" style="${cellStyle(k)}">${COL[k].label}</span>${t[k]}</span>`).join('')}</div>`;
  }
  const scoreKey = (s, v) => v == null ? null : v >= s.bands.green ? 'green' : v >= s.bands.amber ? 'amber' : 'red';
  function summary(s, opt){
    if (!s.years.length) return '<span class="sub">Add a period to compute the scorecard.</span>';
    const ly = s.years.at(-1);
    const cell = st => `<td class="c" style="${st.score == null ? '' : cellStyle(scoreKey(s, st.score))};font-weight:700">${st.score == null ? '—' : st.score}</td>`;
    return `<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(320px,1fr))">
    ${opt && opt.noPeriod ? '' : `<div class="tblwrap"><table style="min-width:0"><thead><tr><th>Period</th><th class="c">Green</th><th class="c">Amber</th><th class="c">Red</th><th class="c">No info</th><th class="c">Score /100</th></tr></thead><tbody>
    ${s.years.map(y => { const st = stats(s, s.rows, y); return `<tr><td style="font-weight:600">${esc(y)}</td><td class="c">${st.green}</td><td class="c">${st.amber}</td><td class="c">${st.red}</td><td class="c">${st.none + st.check}</td>${cell(st)}</tr>`; }).join('')}</tbody></table></div>`}
    <div class="tblwrap"><table style="min-width:0"><thead><tr><th>Domain · ${esc(ly)}</th><th class="c">Rated</th><th class="c">Green</th><th class="c">Amber</th><th class="c">Red</th><th class="c">Score /100</th></tr></thead><tbody>
    ${areas(s).map(a => { const st = stats(s, inArea(s, a), ly); return `<tr><td style="font-weight:600">${esc(a.label)}</td><td class="c">${st.rated}</td><td class="c">${st.green}</td><td class="c">${st.amber}</td><td class="c">${st.red}</td>${cell(st)}</tr>`; }).join('')}</tbody></table></div></div>
    <div class="sub" style="margin-top:8px">Score = rated indicators averaged with Green = 100, Amber = 50, Red = 0. Counts and context percentages are shown but not rated; blank cells and values above 100% count as no information.</div>`;
  }
  function view(s){
    let n = 0;
    const body = areas(s).map(a => { const rs = inArea(s, a);
      return rs.map((r, ix) => `<tr><td class="c">${++n}</td>${ix ? '' : `<td rowspan="${rs.length}" class="sc-area">${esc(a.label)}</td>`}
        <td>${esc(r.name)}${r.type === 'num' ? '<div class="sm">count · not rated</div>' : r.type === 'ctx' ? '<div class="sm">context · not rated</div>' : r.dir === 'lower' ? '<div class="sm">lower is better</div>' : ''}</td>
        <td class="sm">${esc(r.source)}</td>
        ${s.years.map(y => { const raw = r.v[y], v = parse(raw), k = rate(s, r, v);
          const tip = `${y}: ${v == null ? 'No information' : fmt(r, v) + (r.type === 'num' ? '' : '%') + (k === 'check' ? ' · above 100%, check data' : r.type === 'pct' ? ' · ' + COL[k].label : '')}${/\//.test(raw || '') ? ` (${String(raw).split('/').map(x => fmtN(+x)).join(' of ')})` : ''}${r.numLabel ? `\nNumerator: ${r.numLabel}\nDenominator: ${r.denLabel || '—'}` : ''}`;
          const nd = fracOf(raw);
          return `<td class="sc-nd-v" title="${esc(r.numLabel ? 'Numerator: ' + r.numLabel : '')}">${nd ? fmtN(nd[0]) : ''}</td><td class="sc-nd-v" title="${esc(r.denLabel ? 'Denominator: ' + r.denLabel : '')}">${nd ? fmtN(nd[1]) : ''}</td><td class="sc-cell" style="${cellStyle(k)}" title="${esc(tip)}">${fmt(r, v)}${k === 'check' ? '<div class="sm">check</div>' : ''}</td>`; }).join('')}</tr>`).join(''); }).join('');
    return `<div class="tblwrap"><table class="sc-tbl"><thead><tr><th class="c" rowspan="2">S/N</th><th rowspan="2">Domain</th><th rowspan="2">Indicator</th><th rowspan="2">Source</th>${s.years.map(y => `<th class="c sc-yr" colspan="3">${esc(y)}</th>`).join('')}</tr>
      <tr>${s.years.map(() => '<th class="c sc-nh">Numerator</th><th class="c sc-nh">Denominator</th><th class="c">Value in percent</th>').join('')}</tr></thead>
      <tbody>${body || `<tr><td colspan="${4 + 3 * s.years.length}" class="sub">No indicators yet.</td></tr>`}</tbody></table></div>`;
  }

  /* Whether a saved scorecard was made on the indicator list in this build (data.js › scorecard.rev). */
  const current = (D, s) => !!(s && s.wb && D.scorecard && s.rev === D.scorecard.rev);
  /* The workbook scorecard (data.js › scorecard) with values from the indicators passed in
     (already carrying any values published from the admin console). Indicators with no usable figure stay blank. */
  function fromData(D, inds){
    if (!D.scorecard) return null;
    const by = Object.fromEntries(inds.map(i => [i.id, i])), y = String(D.period);
    return {id:'sc-workbook', title:D.scorecard.title, rev:D.scorecard.rev, bands:{green:61, amber:35}, years:[y], builtIn:true,
      rows:D.scorecard.rows.map((r, ix) => {
        const src = r.ids.map(id => by[id]).filter(Boolean);
        const ok = src.length > 0 && src.every(i => !i.dummy && i.status !== 'nodata' && i.num != null && i.den > 0);
        const num = ok ? src.reduce((a, i) => a + i.num, 0) : 0, den = ok ? src.reduce((a, i) => a + i.den, 0) : 0;
        const rule = src[0] ? src[0].rule[0] : r.rule || 'higher';
        return {id:'wb' + (ix + 1), group:r.group, area:r.area, name:r.name, numLabel:r.numLabel, denLabel:r.denLabel,
          source:[...new Set(src.map(i => i.source).filter(Boolean))].join('; ') || r.source || '',
          type: rule === 'context' ? 'ctx' : 'pct', dir: rule === 'lower' ? 'lower' : 'higher',
          /* Absolute values (e.g. NDHS survey estimates) have no numerator/denominator: the reported percentage is used. */
          v: ok ? {[y]: `${num}/${den}`} : src.length === 1 && src[0].absolute && src[0].pct != null ? {[y]: String(src[0].pct)} : {}};
      })};
  }
  window.Scorecard = {COL, parse, rate, fmt, fracOf, current, areas, stats, cellStyle, legend, summary, view, fromData};
})();
