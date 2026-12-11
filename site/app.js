// Shared by all three pages. <body data-page="summary|players|breakouts"> picks which views render.
{
const $ = s => document.querySelector(s);
const PAGE = document.body.dataset.page || 'summary';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = (x, d = 1) => (x * 100).toFixed(d) + '%';
const num = n => Number(n).toLocaleString('en-US');
const ordn = n => { const s = ['th','st','nd','rd'], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); };
const fin = f => Number.isInteger(f) ? String(f) : 'T' + Math.floor(f);
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const store = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
let D = null, P = null, fmt = 'ppr', pos = 'WR', metric = 'balanced', week = null, poolOnly = false, bold = 0;
try { fmt = localStorage.getItem('rc-fmt') || 'ppr'; pos = localStorage.getItem('rc-pos') || 'WR'; metric = localStorage.getItem('rc-score') || 'balanced'; bold = +localStorage.getItem('rc-bold') || 0; } catch (e) {}
try { week = +sessionStorage.getItem('rc-week') || null; } catch (e) {}  // the week follows you between pages for this visit
if (!['balanced', 'breakouts'].includes(metric)) metric = 'balanced';
if (![0, 4, 6, 8, 12].includes(bold)) bold = 0;
// seasons come from the switch build_site.py stamps into each page, newest first; ?season=2025 picks an older one
const SEASONS = [...document.querySelectorAll('.seg button[data-s]')].map(b => +b.dataset.s);
let season = +new URLSearchParams(location.search).get('season');
if (!SEASONS.includes(season)) season = SEASONS[0];
const seasonQ = () => season === SEASONS[0] ? '' : '?season=' + season;
const WORD = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];
const NOUN = {WR: ['wide receiver', 'receivers', 'receiver'], RB: ['running back', 'running backs', 'running back'], QB: ['quarterback', 'quarterbacks', 'quarterback'], TE: ['tight end', 'tight ends', 'tight end']};
const N = () => NOUN[pos] || [pos, pos + 's', pos];
const C = id => D.creators.find(c => c.id === id);
// the rankers with boards at this position (not every channel ranks every position), in the site's fixed order
const IDS = () => D.creators.map(c => c.id).filter(id => P.season_scores[fmt].some(r => r.id === id));
const col = id => `var(--c${C(id).slot})`;
const chip = id => `<span class="sw" style="background:${col(id)}"></span>`;
const fi = () => D.formats.indexOf(fmt);
const W = w => P.weeks.find(x => x.week === w);
const hashFor = w => pos.toLowerCase() + '-week-' + w;
const rate = x => x == null ? '–' : pct(x);
const hm = a => `${num(a[0])}–${num(a[1])}`;
const hmRate = a => a[0] + a[1] ? a[0] / (a[0] + a[1]) : -1;
const plural = (n, one, many) => `${num(n)} ${n === 1 ? one : many}`;
const kinds = list => [list.filter(x => x.kind === 'breakout').length, list.filter(x => x.kind === 'bust').length];
const BAL = () => metric === 'balanced';
const sc = r => r[BAL() ? 'balanced_accuracy' : 'breakout_accuracy'];
const what = () => BAL() ? 'surprises' : 'breakouts';
const acc = (r, w) => r.weekly_by[metric][w] ?? null;
const LB = () => P.season_scores[fmt].slice().sort((a, b) => (sc(b) ?? -1) - (sc(a) ?? -1) || b.surprise_calls[0] - a.surprise_calls[0]);
const won = r => r.weeks_won_by[metric];
const rateHM = a => `${rate(hmRate(a) < 0 ? null : hmRate(a))} (${hm(a)})`;
const weekCounts = sp => { const [nb, nu] = kinds(sp); return BAL() ? `${plural(nb, 'breakout', 'breakouts')} and ${plural(nu, 'bust', 'busts')}` : plural(nb, 'breakout', 'breakouts'); };

// ---------- shared header: switches, nav links that carry the week ----------
function header() {
  document.querySelectorAll('.seg button').forEach(b => b.setAttribute('aria-pressed', b.dataset.s ? +b.dataset.s === season : b.dataset.f ? b.dataset.f === fmt : b.dataset.m ? b.dataset.m === metric : b.dataset.p === pos));
  document.querySelectorAll('.spots').forEach(e => { e.textContent = P.surprise_spots; });
  document.querySelectorAll('a[data-to]').forEach(a => { a.href = a.dataset.to + seasonQ() + (week ? '#' + hashFor(week) : ''); });
  document.querySelectorAll('a[data-home]').forEach(a => { const [path, h] = a.dataset.home.split('#'); a.href = path + seasonQ() + (h ? '#' + h : ''); });
  if (PAGE === 'players') $('#title').textContent = `${D.season}: every ranked ${N()[0]}`;
  else if (PAGE === 'breakouts') $('#title').textContent = `${D.season} ${N()[0]} ${BAL() ? 'breakouts and busts' : 'breakouts'}`;
  // a channel with no boards this season is left out; say so
  const on = D.creators.filter(c => c.active !== false), off = D.creators.filter(c => c.active === false);
  const note = $('#season-note');
  if (note) { note.textContent = off.length ? `${off.map(c => c.name).join(' and ')} posted no weekly rankings in ${D.season}, so ${D.season} covers ${WORD[on.length] || on.length} channels.` : ''; note.hidden = !off.length; }
  if ($('#who')) $('#who').textContent = `${D.season}: ` + on.map(c => c.full_name).join(', ') + '.' + (off.length ? ` ${off.map(c => c.full_name).join(' and ')} posted no weekly rankings that season.` : '') + ' More channels are on the way.';
  $('#foot').textContent = `Rank Check. Updated ${D.updated}. Fantasy points from Sleeper's public stats. Rankings belong to their creators; every week links to the video we graded.`;
}

function chips() {
  $('#chips').innerHTML = P.weeks.map(w => `<button data-w="${w.week}" aria-pressed="${w.week === week}">Wk ${w.week}</button>`).join('');
}

// ---------- summary page ----------
function hero() {
  const lb = LB();
  $('#title').textContent = `${D.season} ${N()[0]} rankings`;
  $('#chart-title').textContent = BAL() ? 'Balanced score by week' : 'Breakouts called right, by week';
  $('#scoreboard').innerHTML = lb.map((r, i) => `<div class="sb${i ? '' : ' lead'}"><span class="pos">${i + 1}</span>
    <span class="who">${chip(r.id)}<a href="${esc(C(r.id).channel_url)}">${esc(C(r.id).name)}</a></span>
    <span class="big">${rate(sc(r))}</span>
    <span class="meta">${BAL() ? `Breakouts ${hm(r.breakout_calls)} · busts ${hm(r.bust_calls)}` : `${num(r.breakout_calls[0])} of ${num(r.breakout_calls[0] + r.breakout_calls[1])} breakouts right`}<br>${plural(won(r), 'week', 'weeks')} won</span></div>`).join('');
  $('#legend').innerHTML = lb.map(r => `<span>${chip(r.id)}${esc(C(r.id).name)}</span>`).join('');
}

function standings() {
  const lb = LB();
  $('#season-title').textContent = `Season standings: ${weekCounts(P.weeks.flatMap(w => w.surprises[fmt]))}`;
  const cols = [
    ['Balanced', r => r.balanced_accuracy ?? -1, r => rate(r.balanced_accuracy)],
    ['Breakouts', r => hmRate(r.breakout_calls), r => rateHM(r.breakout_calls)],
    ['Busts', r => hmRate(r.bust_calls), r => rateHM(r.bust_calls)],
    ['All surprises', r => r.surprise_accuracy ?? -1, r => rate(r.surprise_accuracy)],
    ['Weeks won', won, won],
    // lower is better, so the "best" lookup below compares negated gaps, rounded as shown so a shown tie bolds both
    ['Accuracy gap', r => -Number(r.accuracy_gap.toFixed(1)), r => r.accuracy_gap.toFixed(1) + ' pts', 'Average points off per player, FantasyPros-style. Lower is better.'],
    ['Pair accuracy', r => r.pairwise_accuracy_shared, r => pct(r.pairwise_accuracy_shared)],
    ['Top-12 hits', r => r.top12_hit_rate, r => pct(r.top12_hit_rate, 0)],
    ['Top-12 pts / wk', r => r.avg_top12_points, r => r.avg_top12_points.toFixed(1)]];
  const best = cols.map(([, g]) => Math.max(...lb.map(g)));
  $('#standings').innerHTML = `<thead><tr><th>Ranker</th>${cols.map(c => `<th${c[3] ? ` title="${esc(c[3])}"` : ''}>${c[0]}</th>`).join('')}</tr></thead><tbody>${lb.map(r =>
    `<tr><td class="name" data-l="Ranker">${chip(r.id)} ${esc(C(r.id).name)}</td>${cols.map(([h, g, f], i) =>
      `<td data-l="${h}">${g(r) === best[i] ? `<strong>${f(r)}</strong>` : f(r)}</td>`).join('')}</tr>`).join('')}</tbody>`;
}

function weekWinner(w) {
  const s = W(w).scores[fmt], v = Object.values(s).map(sc).filter(x => x != null);
  if (!v.length) return [];
  const best = Math.max(...v);
  return Object.keys(s).filter(id => sc(s[id]) === best);
}

function drawChart() {
  const box = $('#chart'); if (!box || !D) return;
  const svg = box.querySelector('svg'), Wd = box.clientWidth, H = box.clientHeight;
  if (!Wd) return;
  const lb = LB(), wks = P.weeks.map(w => w.week), narrow = Wd < 520;
  const vals = lb.flatMap(r => wks.map(w => acc(r, w))).filter(v => v != null);
  const vmin = Math.min(...vals, .5), vmax = Math.max(...vals, .5), st = vmax - vmin > .35 ? .1 : .05;
  const k0 = Math.max(0, Math.floor((vmin - .02) / st)), k1 = Math.min(Math.round(1 / st), Math.ceil((vmax + .02) / st));
  const lo = k0 * st, hi = k1 * st;
  const m = {l: 40, r: narrow ? 52 : 104, t: 12, b: 62};
  const x = w => m.l + (wks.indexOf(w) + .5) * (Wd - m.l - m.r) / wks.length;
  const y = v => m.t + (hi - v) / (hi - lo) * (H - m.t - m.b);
  const step = (Wd - m.l - m.r) / wks.length;
  let g = '';
  for (let k = k0; k <= k1; k++) { const v = k * st; g += `<line x1="${m.l}" x2="${Wd - m.r}" y1="${y(v)}" y2="${y(v)}" style="stroke:var(--rule)"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${Math.round(v * 100)}%</text>`; }
  g += `<line x1="${m.l}" x2="${Wd - m.r}" y1="${y(.5)}" y2="${y(.5)}" style="stroke:var(--mute)" stroke-dasharray="4 4"/><text x="${m.l + 6}" y="${y(.5) - 6}">Coin flip</text>`;
  if (week) g += `<rect x="${x(week) - step / 2}" y="${m.t}" width="${step}" height="${H - m.t - m.b + 28}" style="fill:var(--soft)"/>`;
  wks.forEach((w, i) => { if (step >= 22 || i % 2 === 0 || w === week) g += `<text x="${x(w)}" y="${H - m.b + 18}" text-anchor="middle">${step < 46 ? w : 'Wk ' + w}</text>`; });
  if (step < 46) g += `<text x="${m.l - 6}" y="${H - m.b + 18}" text-anchor="end">Wk</text>`;
  g += `<text x="${m.l - 6}" y="${H - 14}" text-anchor="end">Best</text>`;
  wks.forEach(w => { const win = weekWinner(w), bw = Math.min(16, step - 4) / Math.max(1, win.length);
    win.forEach((id, k) => g += `<rect x="${x(w) - Math.min(16, step - 4) / 2 + k * bw}" y="${H - 26}" width="${bw - (win.length > 1 ? 1 : 0)}" height="16" rx="3" style="fill:${col(id)}"><title>Week ${w}: ${esc(C(id).name)}</title></rect>`); });
  IDS().forEach(id => { const c = C(id), r = lb.find(z => z.id === id); let d = '', pen = false;
    wks.forEach(w => { const v = acc(r, w); if (v == null) { pen = false; return; } d += `${pen ? 'L' : 'M'}${x(w)},${y(v)}`; pen = true; });
    g += `<path class="line" d="${d}" fill="none" style="stroke:${col(c.id)}" stroke-width="2" stroke-linejoin="round"/>`;
    g += wks.filter(w => acc(r, w) != null).map(w => `<circle cx="${x(w)}" cy="${y(acc(r, w))}" r="4" style="fill:${col(c.id)};stroke:var(--bg)" stroke-width="2"/>`).join(''); });
  const last = wks[wks.length - 1], lastVal = r => { for (let i = wks.length - 1; i >= 0; i--) if (acc(r, wks[i]) != null) return acc(r, wks[i]); return .5; };
  const ends = lb.map(r => ({id: r.id, y: y(lastVal(r))})).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 16);
  ends.forEach(e => g += `<text x="${x(last) + 10}" y="${e.y + 4}" style="fill:var(--ink)">${esc(narrow || C(e.id).name.length > 14 ? C(e.id).abbr : C(e.id).name)}</text>`);
  g += wks.map(w => `<rect data-w="${w}" x="${x(w) - step / 2}" y="${m.t}" width="${step}" height="${H - m.t}" fill="transparent" style="cursor:pointer"/>`).join('');
  g += `<line id="xh" y1="${m.t}" y2="${H - m.b}" style="stroke:var(--mute)" visibility="hidden"/>`;
  svg.innerHTML = g;
  let tip = box.querySelector('.tip'); if (!tip) { tip = document.createElement('div'); tip.className = 'tip'; tip.hidden = true; box.appendChild(tip); }
  svg.querySelectorAll('rect[data-w]').forEach(r => {
    const w = +r.dataset.w, show = () => {
      const xh = svg.querySelector('#xh'); xh.setAttribute('x1', x(w)); xh.setAttribute('x2', x(w)); xh.setAttribute('visibility', 'visible');
      const s = W(w).scores[fmt], rows = lb.map(z => [z.id, acc(z, w)]).sort((a, b) => (b[1] ?? -1) - (a[1] ?? -1)), win = weekWinner(w);
      const [tb, tu] = kinds(W(w).surprises[fmt]), x2 = id => s[id].breakout_calls;
      tip.innerHTML = `<b>Week ${w}: ${BAL() ? `${plural(tb, 'breakout', 'breakouts')}, ${plural(tu, 'bust', 'busts')}` : plural(tb, 'breakout', 'breakouts')}</b>` + rows.map(([id, v]) =>
        `<div>${chip(id)}${esc(C(id).name)}${win.includes(id) ? ' ★' : ''}<em>${rate(v)}${BAL() ? '' : ` · ${x2(id)[0]} of ${x2(id)[0] + x2(id)[1]}`}</em></div>`).join('');
      tip.hidden = false; const tw = tip.offsetWidth; tip.style.left = (x(w) + 14 + tw > Wd ? x(w) - 14 - tw : x(w) + 14) + 'px'; tip.style.top = m.t + 'px'; };
    r.addEventListener('mouseenter', show); r.addEventListener('focus', show);
    r.addEventListener('mouseleave', () => { tip.hidden = true; svg.querySelector('#xh')?.setAttribute('visibility', 'hidden'); });
    r.addEventListener('click', () => { location.hash = hashFor(w); });
  });
}

function summaryWeek() {
  const wk = W(week), s = wk.scores[fmt], sp = wk.surprises[fmt];
  const order = Object.keys(s).sort((a, b) => (sc(s[b]) ?? -1) - (sc(s[a]) ?? -1) || s[b].pairwise_accuracy_shared - s[a].pairwise_accuracy_shared);
  $('#week-title').textContent = `Week ${week}: ${weekCounts(sp)}`;
  const sa = id => sc(s[id]) ?? -1;
  const place = id => { const above = order.filter(o => sa(o) > sa(id)).length, tied = order.filter(o => o !== id && sa(o) === sa(id)).length;
    return `${tied ? 'Tied ' : ''}${ordn(above + 1)} this week`; };
  $('#cards').innerHTML = order.map(id => { const r = s[id], src = wk.sources[id];
    const rw = a => `${a[0]} right, ${a[1]} wrong`;
    return `<article class="card"><div class="hd">${chip(id)}${esc(C(id).name)}<small>${place(id)}</small></div>
      <div class="big">${rate(sc(r))}<small>${BAL() ? 'balanced' : `${r.breakout_calls[0]} of ${r.breakout_calls[0] + r.breakout_calls[1]} breakouts`}</small></div>
      <dl class="facts"><dt>Breakouts</dt><dt>Busts</dt><dd>${rw(r.breakout_calls)}</dd><dd>${rw(r.bust_calls)}</dd>
      <dt>Accuracy gap</dt><dt>Pair accuracy</dt><dd>${r.accuracy_gap.toFixed(1)} pts</dd><dd>${pct(r.pairwise_accuracy_shared)}</dd>
      <dt>Top-12 hits</dt><dt>Players ranked</dt><dd>${r.top12_hits} of 12</dd><dd>${r.ranked}</dd>
      <dt class="full">Sat out</dt><dd class="full">${r.did_not_play.length ? esc(r.did_not_play.join(', ')) : 'None'}</dd></dl>
      <a class="vid" href="${esc(src.video_url)}">${esc(src.title)}</a></article>`; }).join('');
  $('#to-breakouts').textContent = `Week ${week} ${what()} →`;
  $('#to-players').textContent = `Every ranked ${N()[2]}, week ${week} →`;
}

// ---------- breakouts page ----------
function surprisesView() {
  const wk = W(week), s = wk.scores[fmt], ids = IDS(), sp = wk.surprises[fmt];
  const team = Object.fromEntries(wk.players.map(p => [p.n, p.t])), depth = wk.surprise_depth;
  const base = BAL() ? sp : sp.filter(x => x.kind === 'breakout');
  // how far a ranker sat from the consensus, using the same cut-off ranks the consensus was built from
  const off = (x, id) => { const r = x.ranks[id]; return (r == null || r > depth ? depth + 1 : r) - x.consensus; };
  const isBold = (x, id) => bold > 0 && Math.abs(off(x, id)) > bold;
  const shown = bold ? base.filter(x => ids.some(id => isBold(x, id))) : base;
  $('#bold').options[0].text = `All ${what()}`;
  $('#sp-title').textContent = `Week ${week}: ${weekCounts(sp)}`;
  const order = ids.slice().sort((a, b) => (sc(s[b]) ?? -1) - (sc(s[a]) ?? -1));
  $('#sp-tally').innerHTML = base.length ? order.map(id => { const r = s[id];
    return `<span>${chip(id)}<b>${esc(C(id).name)}</b> ${BAL() ? `${rate(r.balanced_accuracy)} <small>breakouts ${hm(r.breakout_calls)}, busts ${hm(r.bust_calls)}</small>`
      : `${r.breakout_calls[0]} of ${r.breakout_calls[0] + r.breakout_calls[1]} right`}</span>`; }).join('') : '';
  $('#sp-lede').textContent = !base.length ? `No ${what()} this week.`
    : !shown.length ? 'No bold calls this week.'
    : bold ? `Showing ${shown.length} of ${base.length}.` : '';
  $('#sp-lede').hidden = !$('#sp-lede').textContent;
  const cell = (x, id) => { const r = x.ranks[id], ok = x.right.includes(id), no = x.wrong.includes(id), b = isBold(x, id), d = off(x, id);
    const tip = b ? ` title="${Math.abs(d).toFixed(1)} spots ${d < 0 ? 'higher' : 'lower'} than the consensus"` : '';
    return `<td class="${ok ? 'ok' : no ? 'no' : 'push'}${b ? ' bold' : ''}"${tip} data-l="${esc(C(id).name)}"><span>${r ?? '–'}<small>${ok ? '✓' : no ? '✗' : 'push'}</small></span></td>`; };
  $('#surprises').innerHTML = shown.length ? `<thead><tr><th class="name">Player</th><th>Surprise</th><th>Consensus</th><th>Finish</th><th>Pts</th>${ids.map(id => `<th title="${esc(C(id).name)}">${chip(id)} ${esc(C(id).abbr)}</th>`).join('')}</tr></thead><tbody>${shown.map(x =>
    `<tr><td class="name" data-l="Player"><span>${esc(x.player)}<small>${esc(team[x.player] || '')}</small></span></td><td data-l="Surprise">${x.kind === 'breakout' ? 'Breakout' : 'Bust'}</td><td data-l="Consensus">${x.consensus}</td><td data-l="Finish">${fin(x.finish)}</td><td data-l="Pts">${Number(x.points).toFixed(1)}</td>${ids.map(id => cell(x, id)).join('')}</tr>`).join('')}</tbody>` : '';
}

// ---------- every-player page ----------
function playersView() {
  const wk = W(week), i = fi(), ids = IDS();
  $('#week-title').textContent = `Week ${week}: ${plural(wk.players.length, `ranked ${N()[2]}`, `ranked ${N()[1]}`)}`;
  const tint = (rank, f) => { if (f == null) return ''; const d = f - rank, a = Math.max(0, Math.min(Math.abs(d), 30) - 4) / 26 * 45;
    return a ? `background:color-mix(in srgb,var(${d > 0 ? '--hi' : '--lo'}) ${a.toFixed(0)}%,var(--bg))` : ''; };
  const rows = wk.players.filter(p => !poolOnly || p.s).slice().sort((a, b) => (a.fin == null) - (b.fin == null) || (a.fin && b.fin ? a.fin[i] - b.fin[i] : 0));
  $('#players').innerHTML = `<thead><tr><th>Finish</th><th class="name">Player</th><th>Pts</th>${P.line_cols.map(h => `<th class="hide-s">${esc(h)}</th>`).join('')}${ids.map(id => `<th title="${esc(C(id).name)}">${chip(id)} ${esc(C(id).abbr)}</th>`).join('')}</tr></thead><tbody>${rows.map(p =>
    `<tr class="${p.fin ? '' : 'dnp'}${p.s ? ' pool' : ''}"><td>${p.fin ? fin(p.fin[i]) : 'Out'}</td><td class="name">${esc(p.n)}<small>${esc(p.t || '')}</small></td>
    <td>${p.pts ? p.pts[i].toFixed(1) : '–'}</td>${P.line_cols.map((_, k) => `<td class="hide-s">${p.line ? esc(p.line[k]) : ''}</td>`).join('')}
    ${ids.map(id => { const r = p.r[id]; return r ? `<td class="rk" style="${tint(r[0], p.fin && p.fin[i])}">${r[0]}<small>${esc(r[1])}</small></td>` : '<td style="color:var(--mute)">–</td>'; }).join('')}</tr>`).join('')}</tbody>`;
}

// ---------- wiring ----------
function weekViews() {
  chips();
  if (PAGE === 'summary') { summaryWeek(); drawChart(); }
  else if (PAGE === 'breakouts') surprisesView();
  else if (PAGE === 'players') playersView();
}

function all() {
  header();
  if (PAGE === 'summary') { hero(); standings(); }
  weekViews();
}

function setPos(p) {
  pos = p; P = D.positions[pos]; store('rc-pos', pos);
  if (!week || !W(week)) setWeek(P.weeks[P.weeks.length - 1].week);
}

function setWeek(w) { week = w; try { sessionStorage.setItem('rc-week', w); } catch (e) {} }

// #rb-week-5 opens a position and week; returns whether the hash named one
function fromHash() {
  const m = location.hash.match(/^#(?:([a-z]+)-)?week-(\d+)$/i); if (!m) return false;
  const p = (m[1] || pos).toUpperCase(); if (!D.positions[p]) return false;
  if (p !== pos) setPos(p);
  if (W(+m[2])) setWeek(+m[2]);
  return true;
}

function route() {
  if (!D || !fromHash()) return;
  all();
  if (PAGE === 'summary') $('#weeks').scrollIntoView();
}

document.querySelectorAll('.seg button[data-s]').forEach(b => b.addEventListener('click', () => {
  const s = +b.dataset.s; if (!D || s === season) return;
  season = s; history.replaceState(null, '', location.pathname + seasonQ() + location.hash);
  load().then(all).catch(e => { const n = $('#season-note'); n.textContent = `Could not load the ${s} scores (${e.message}).`; n.hidden = false; });
}));
document.querySelectorAll('.seg button[data-f]').forEach(b => b.addEventListener('click', () => { fmt = b.dataset.f; store('rc-fmt', fmt); if (D) all(); }));
document.querySelectorAll('.seg button[data-m]').forEach(b => b.addEventListener('click', () => { metric = b.dataset.m; store('rc-score', metric); if (D) all(); }));
document.querySelectorAll('.seg button[data-p]').forEach(b => b.addEventListener('click', () => {
  if (!D || !D.positions[b.dataset.p]) return; setPos(b.dataset.p);
  if (/week-\d+$/.test(location.hash)) history.replaceState(null, '', '#' + hashFor(week)); all(); }));
$('#chips').addEventListener('click', e => { const b = e.target.closest('button[data-w]'); if (b) location.hash = hashFor(b.dataset.w); });
$('#pool-only')?.addEventListener('change', e => { poolOnly = e.target.checked; if (D) playersView(); });
if ($('#bold')) {
  $('#bold').value = String(bold);
  $('#bold').addEventListener('change', e => { bold = +e.target.value; store('rc-bold', bold); if (D) surprisesView(); });
}
// the scoring notes are folded; the "How it's scored" link opens them
const openMethod = () => { if (location.hash === '#method') $('#method details')?.setAttribute('open', ''); };
openMethod();
window.addEventListener('hashchange', () => { openMethod(); route(); });
if ($('#chart')) new ResizeObserver(() => drawChart()).observe($('#chart'));

// load the selected season's scores; keeps the position and week when that season has them
function load() {
  return fetch(`data-${season}.json`, {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(d => {
    D = d; if (!D.formats.includes(fmt)) fmt = 'ppr';
    document.querySelectorAll('.seg button[data-p]').forEach(b => { b.hidden = !D.positions[b.dataset.p]; });
    setPos(D.positions[pos] ? pos : Object.keys(D.positions)[0]);
  });
}

load().then(() => {
  const hashed = fromHash();
  $('#status')?.remove();
  all();
  if (hashed && PAGE === 'summary') $('#weeks').scrollIntoView();
}).catch(e => { const s = $('#status'); if (s) s.textContent = `Could not load the scores (${e.message}).`; });
}
