'use strict';
// PanelGo telefon ilovasi: 12 sahifa (bosh, AI, ish, GitHub, tizim, jarayonlar, tugmalar,
// musiqa, fokus, dunyo, bildirishnomalar, ekran).

const $ = (id) => document.getElementById(id);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const wsBase = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host;
const pad = (n) => String(n).padStart(2, '0');
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

// ------------------------------------------------------------ to'liq ekran, yotiq holat, uyg'oq ekran
function goFullscreen() {
  const d = document.documentElement;
  if (document.fullscreenElement || !d.requestFullscreen) return;
  d.requestFullscreen({ navigationUI: 'hide' })
    .then(() => screen.orientation && screen.orientation.lock && screen.orientation.lock('landscape').catch(() => {}))
    .catch(() => {});
}
document.addEventListener('click', goFullscreen);
document.addEventListener('touchend', goFullscreen);

let wakeLock = null;
async function keepAwake() {
  try {
    if ('wakeLock' in navigator && !wakeLock) {
      wakeLock = await navigator.wakeLock.request('screen');
      wakeLock.onrelease = () => { wakeLock = null; };
    }
  } catch (_) { /* foydalanuvchi tegmaguncha ruxsat yo'q */ }
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) keepAwake(); });
document.addEventListener('click', keepAwake);
keepAwake();

// ------------------------------------------------------------ sahifalar va nuqtalar
const pager = $('pager');
const pages = $$('.page');
const SYM = { notes: '🔔', screen: '🖥' };
let pageIdx = -1;

pages.forEach((p, i) => {
  const b = el('button', 'dot-btn');
  b.dataset.go = i;
  b.setAttribute('aria-label', p.getAttribute('aria-label'));
  b.append(SYM[p.dataset.page] ? el('span', 'sym', SYM[p.dataset.page]) : el('i'));
  if (p.dataset.page === 'notes') { const badge = el('b'); badge.id = 'badge'; badge.hidden = true; b.append(badge); }
  b.addEventListener('click', () => goTo(i));
  $('dots').append(b);
});

function goTo(i) {
  // Silliq aylantirish scroll-snap bilan birga ba'zan yarim yo'lda to'xtaydi, shuning uchun darhol o'tamiz
  pager.scrollLeft = i * pager.clientWidth;
  onPage();
}

function onPage() {
  const i = Math.round(pager.scrollLeft / pager.clientWidth);
  if (i === pageIdx || !pages[i]) return;
  pageIdx = i;
  localStorage.setItem('pg-page', i);
  $$('.dot-btn').forEach((b) => b.classList.toggle('active', +b.dataset.go === i));
  const name = pages[i].dataset.page;
  document.body.classList.toggle('on-screen', name === 'screen');
  if (name === 'notes') { unread = 0; updateBadge(); }
  if (name === 'screen') screenConnect(); else screenClose();
  if (state) renderAll();  // grafiklar faqat ko'rinadigan sahifada chiziladi
}
pager.addEventListener('scroll', onPage, { passive: true });
window.addEventListener('resize', () => goTo(Math.max(pageIdx, 0)));
const visible = (name) => pages[pageIdx] && pages[pageIdx].dataset.page === name;

// ------------------------------------------------------------ soat va sana
const DAYS = ['Yakshanba', 'Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba'];
const DAYS_S = ['Ya', 'Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh'];
const MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
const MONTHS_T = MONTHS.map((m) => m[0].toUpperCase() + m.slice(1));

function tick() {
  const d = new Date();
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  $$('[data-c=hm]').forEach((e) => { e.textContent = hm; });
  $$('[data-c=sec]').forEach((e) => { e.textContent = pad(d.getSeconds()); });
  const date = `${DAYS[d.getDay()]}, ${d.getDate()}-${MONTHS[d.getMonth()]}`;
  $$('[data-c=date]').forEach((e) => { e.textContent = date; });
  if (visible('world')) renderWorld();
}
tick();
setInterval(tick, 1000);

// ------------------------------------------------------------ yordamchilar
const WICON = { sun: '☀️', moon: '🌙', 'cloud-sun': '⛅', cloud: '☁️', fog: '🌫️', rain: '🌧️', snow: '❄️', storm: '⛈️' };
const COLORS = { cpu: '#2dd4bf', gpu: '#84cc16', ram: '#a78bfa', disk: '#60a5fa', net: '#f59e0b', up: '#f472b6' };
const hist = { cpu: [], gpu: [], ram: [], net: [], up: [] };
const HIST_MAX = 90;

function fmtTime(s) {
  s = Math.max(0, Math.floor(s || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  return h ? `${h}:${pad(m)}:${pad(s % 60)}` : `${m}:${pad(s % 60)}`;
}
function fmtRate(b) {
  if (b >= 1048576) return [(b / 1048576).toFixed(1), 'MB/s'];
  return [Math.round(b / 1024), 'KB/s'];
}
function fmtIn(sec) {
  if (!sec || sec < 0) return '';
  const d = Math.floor(sec / 86400); const h = Math.floor((sec % 86400) / 3600); const m = Math.floor((sec % 3600) / 60);
  if (d) return `${d} kun ${h} soat`;
  if (h) return `${h} soat ${m} daq`;
  return `${m} daq`;
}

function drawLines(canvas, series, max) {
  const w = Math.round(canvas.clientWidth * devicePixelRatio);
  const h = Math.round(canvas.clientHeight * devicePixelRatio);
  if (!w || !h) return;
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  const g = canvas.getContext('2d');
  g.clearRect(0, 0, w, h);
  const top = max || Math.max(1, ...series.flatMap((s) => s.values));
  for (const { values, color, n } of series) {
    if (values.length < 2) continue;
    const count = n || values.length;
    const step = w / (count - 1);
    const off = count - values.length;
    g.beginPath();
    values.forEach((v, i) => {
      const x = (i + off) * step; const y = h - (v / top) * (h - 3) - 1;
      if (i) g.lineTo(x, y); else g.moveTo(x, y);
    });
    g.strokeStyle = color;
    g.lineWidth = 2 * devicePixelRatio;
    g.stroke();
    g.lineTo(w, h);
    g.lineTo(off * step, h);
    g.closePath();
    const grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, color + '50');
    grad.addColorStop(1, color + '00');
    g.fillStyle = grad;
    g.fill();
  }
}

// ------------------------------------------------------------ holat
let state = null;
let mediaAt = 0;
let thumb = null;

function pushHist(st, gpu) {
  for (const [k, v] of [['cpu', st.cpu], ['gpu', gpu ? gpu.util : 0], ['ram', st.ram], ['net', st.down], ['up', st.up]]) {
    hist[k].push(v);
    if (hist[k].length > HIST_MAX) hist[k].shift();
  }
}

function renderAll() {
  const s = state;
  if (!s) return;
  $$('[data-s=host]').forEach((e) => { e.textContent = s.host; });
  if (visible('home')) renderHome(s);
  renderMedia();
  if (visible('ai') || visible('home')) renderQuotas(s.quotas);
  if (visible('work')) { renderSessions(s.sessions); renderGithub(s.github); }
  if (visible('github')) renderGithub(s.github);
  if (visible('system')) renderSystem(s);
  if (visible('procs')) renderProcs(s.procs);
  if (visible('music')) renderDaily(s.weather);
  if (visible('world')) renderHourly(s.weather);
}

function renderHome(s) {
  const st = s.stats;
  const gpu = s.gpu;
  if (st) {
    $('t-cpu').textContent = st.cpu;
    $('t-cpu-sub').textContent = st.cpu_name.replace(/\(R\)|\(TM\)|CPU|Processor/g, '').replace(/\s+/g, ' ').trim();
    $('t-ram').textContent = st.ram;
    $('t-ram-sub').textContent = `${st.ram_used} / ${st.ram_total} GB`;
    const [dv, du] = fmtRate(st.down);
    const [uv, uu] = fmtRate(st.up);
    $('t-net').textContent = dv;
    $('t-net-u').textContent = du;
    $('t-net-sub').textContent = `↑ ${uv} ${uu}`;
    $('pc-bat-wrap').hidden = st.battery == null;
    if (st.battery != null) $('pc-bat').textContent = `💻 ${st.battery}%${st.charging ? ' ⚡' : ''}`;
  }
  $('t-gpu').textContent = gpu ? gpu.util : '–';
  $('t-gpu-sub').textContent = gpu ? `${gpu.temp}°C · ${gpu.vram_used}/${gpu.vram_total} GB` : 'NVIDIA topilmadi';
  for (const k of ['cpu', 'gpu', 'ram', 'net']) {
    drawLines($('s-' + k), [{ values: hist[k].slice(-40), color: COLORS[k], n: 40 }], k === 'net' ? 0 : 100);
  }
  const w = s.weather;
  $('weather').hidden = !w;
  if (w) {
    $('wicon').textContent = WICON[w.icon] || '☁️';
    $('wtemp').textContent = `${w.temp}°`;
    $('wdesc').textContent = `${w.text}${s.place ? ' · ' + s.place : ''}`;
    $('wsub').textContent = `↑${w.max}° ↓${w.min}° · his qilinadi ${w.feels}°`;
  }
}

// --- musiqa (ikkala kartochka bitta shablondan)
$$('[data-media-card]').forEach((card) => card.append($('tpl-media').content.cloneNode(true)));

function renderMedia() {
  const m = state && state.media;
  const pos = m && m.duration ? Math.min(m.position + (m.playing ? (Date.now() - mediaAt) / 1000 : 0), m.duration) : 0;
  const url = m && m.has_thumb && thumb ? `url("${thumb}")` : '';
  $$('[data-media-card]').forEach((c) => {
    const q = (k) => c.querySelector(`[data-m=${k}]`);
    q('app').textContent = m ? m.app : 'Musiqa';
    q('title').textContent = m ? (m.title || 'Nomsiz') : 'Hech narsa ijro etilmayapti';
    q('artist').textContent = m ? (m.artist || '') : '';
    q('play').textContent = m && m.playing ? '❚❚' : '▶';
    const art = q('art');
    if (art.dataset.url !== url) { art.style.backgroundImage = url; art.dataset.url = url; }
    art.classList.toggle('has', !!url);
    q('fill').style.width = m && m.duration ? `${(pos / m.duration) * 100}%` : '0';
    q('pos').textContent = fmtTime(pos);
    q('dur').textContent = fmtTime(m && m.duration);
  });
}
setInterval(renderMedia, 1000);

function cmd(obj) { if (evWs && evWs.readyState === 1) evWs.send(JSON.stringify(obj)); }
document.addEventListener('click', (e) => {
  const mb = e.target.closest('[data-media]');
  if (mb) {
    if (mb.dataset.media === 'toggle' && state && state.media) { state.media.playing = !state.media.playing; renderMedia(); }
    cmd({ t: 'media', a: mb.dataset.media });
  }
  const vb = e.target.closest('[data-vol]');
  if (vb) cmd({ t: 'volume', a: vb.dataset.vol });
});

// --- AI limitlari
const LIM_UZ = (l) => l.replace('5-hour session', '5 soatlik').replace('5-hour', '5 soatlik').replace('Weekly', 'Haftalik');
function renderQuotas(qs) {
  // bosh sahifadagi holat qatorida Claude 5 soatlik limit
  const claude = qs && qs.find((p) => p.name === 'Claude');
  $('quota-wrap').hidden = !(claude && claude.limits.length);
  if (claude && claude.limits.length) $('quota-line').textContent = `Claude ${claude.limits[0].pct}%`;
  if (!visible('ai')) return;
  const box = $('quotas');
  box.textContent = '';
  if (!qs) {
    box.append(el('p', 'empty-s', "Limitlar topilmadi. Claude uchun shu kompyuterda Claude Code'ga, Antigravity uchun Antigravity'ga kirilgan bo'lishi kerak."));
    return;
  }
  const now = Date.now() / 1000;
  for (const p of qs) {
    const card = el('div', 'prov');
    const name = el('div', 'prov-name', p.name);
    if (p.plan && p.plan !== p.name) name.append(el('small', null, p.plan));
    card.append(name);
    if (p.error) card.append(el('div', 'lim-err', p.error));
    for (const l of p.limits) {
      const row = el('div', 'lim' + (l.level === 'critical' || l.pct >= 90 ? ' crit' : l.pct >= 70 ? ' warn' : ''));
      const top = el('div', 'lim-top');
      top.append(el('span', null, LIM_UZ(l.label)), el('b', null, `${l.pct}%`));
      const bar = el('div', 'lim-bar');
      const fill = el('i');
      fill.style.width = `${Math.min(l.pct, 100)}%`;
      bar.append(fill);
      row.append(top, bar);
      if (l.resets) row.append(el('div', 'lim-sub', `Yangilanadi: ${fmtIn(l.resets - now)} dan keyin`));
      card.append(row);
    }
    box.append(card);
  }
  $('q-note').textContent = 'shu kompyuterdan o\'qiladi';
}

// --- AI sessiyalari
const ST_UZ = { working: 'ISHLAYAPTI', waiting: 'KUTYAPTI', idle: 'BOʻSH' };
function renderSessions(list) {
  const ul = $('sessions');
  ul.textContent = '';
  const active = (list || []).filter((s) => s.status !== 'idle').length;
  $('sess-note').textContent = list && list.length ? `${active} faol · ${list.length} ta (24 soat)` : '';
  if (!list || !list.length) { ul.append(el('li', 'empty-s', "So'nggi 24 soatda sessiya yo'q")); return; }
  for (const s of list) {
    const li = el('li', 'row');
    const tx = el('div', 'tx');
    tx.append(el('div', 't1', s.name), el('div', 't2', `${s.app} · ${ago(Date.now() / 1000 - s.age)}`));
    li.append(el('span', 'ic', '🤖'), tx, el('span', 'badge ' + s.status, ST_UZ[s.status]));
    ul.append(li);
  }
}

// --- GitHub
const GH_IC = { PullRequest: '🔀', Issue: '🐞', Release: '🏷️', CheckSuite: '⚙️', Discussion: '💬' };
function renderGithub(g) {
  $$('[data-gh=user]').forEach((e) => { e.textContent = g ? '@' + g.user : ''; });
  // Ish sahifasi: PR'lar va bildirishnomalar
  $$('[data-gh=activity]').forEach((ul) => {
    ul.textContent = '';
    if (!g) { ul.append(el('li', 'empty-s', 'GitHub ma\'lumoti yuklanmoqda…')); return; }
    const rows = [...g.prs.map((p) => ['🔀', p.title, `${p.repo} #${p.number}`]),
      ...g.notifications.map((n) => [GH_IC[n.type] || '🔔', n.title, n.repo])].slice(0, 8);
    if (!rows.length) {
      ul.append(el('li', 'empty-s', "Ochiq PR va o'qilmagan xabar yo'q ✓"));
      for (const r of g.repos.slice(0, 4)) {
        const li = el('li', 'row');
        const tx = el('div', 'tx');
        tx.append(el('div', 't1', r.name), el('div', 't2', `Oxirgi push: ${ago(Date.parse(r.pushed) / 1000)}`));
        li.append(el('span', 'ic', '📦'), tx);
        ul.append(li);
      }
      return;
    }
    for (const [ic, t1, t2] of rows) {
      const li = el('li', 'row');
      const tx = el('div', 'tx');
      tx.append(el('div', 't1', t1), el('div', 't2', t2));
      li.append(el('span', 'ic', ic), tx);
      ul.append(li);
    }
  });
  if (!visible('github')) return;
  const nl = $('gh-notes');
  nl.textContent = '';
  if (g && !g.notifications.length) nl.append(el('li', 'empty-s', "O'qilmagan bildirishnoma yo'q ✓"));
  for (const n of (g ? g.notifications : [])) {
    const li = el('li', 'row');
    const tx = el('div', 'tx');
    tx.append(el('div', 't1', n.title), el('div', 't2', `${n.repo} · ${n.reason}`));
    li.append(el('span', 'ic', GH_IC[n.type] || '🔔'), tx);
    nl.append(li);
  }
  const sl = $('gh-stars');
  sl.textContent = '';
  for (const r of (g ? g.repos : [])) {
    const li = el('li', 'row');
    const tx = el('div', 'tx');
    tx.append(el('div', 't1', r.name), el('div', 't2', `🍴 ${r.forks} · 🐞 ${r.issues}`));
    li.append(tx, el('span', 'rt', `⭐ ${r.stars}`));
    sl.append(li);
  }
}

// --- Tizim
function meter(label, value, pct, color) {
  const box = el('div');
  const top = el('div', 'meter-top');
  top.append(el('span', null, label), el('b', null, value));
  const bar = el('div', 'meter-bar');
  const fill = el('i');
  fill.style.width = `${Math.min(pct, 100)}%`;
  fill.style.background = color;
  bar.append(fill);
  box.append(top, bar);
  return box;
}
function renderSystem(s) {
  const st = s.stats;
  const gpu = s.gpu;
  if (st) {
    $('c-cpu').textContent = `${st.cpu}%`;
    const [dv, du] = fmtRate(st.down);
    const [uv, uu] = fmtRate(st.up);
    $('c-net').textContent = `↓ ${dv} ${du}  ↑ ${uv} ${uu}`;
  }
  $('c-gpu').textContent = gpu ? `${gpu.util}% · ${gpu.temp}°C` : '–';
  drawLines($('ch-cpu'), [{ values: hist.cpu, color: COLORS.cpu, n: HIST_MAX }], 100);
  drawLines($('ch-gpu'), [{ values: hist.gpu, color: COLORS.gpu, n: HIST_MAX }], 100);
  drawLines($('ch-net'), [{ values: hist.net, color: COLORS.net, n: HIST_MAX }, { values: hist.up, color: COLORS.up, n: HIST_MAX }]);
  const m = $('meters');
  m.textContent = '';
  if (st) m.append(meter('RAM', `${st.ram_used} / ${st.ram_total} GB`, st.ram, COLORS.ram));
  if (gpu) m.append(meter(`VRAM · ${gpu.name}`, `${gpu.vram_used} / ${gpu.vram_total} GB`, (gpu.vram_used / gpu.vram_total) * 100, COLORS.gpu));
  for (const d of s.disks || []) m.append(meter(`Disk ${d.name}`, `${d.used} / ${d.total} GB`, d.pct, COLORS.disk));
}

// --- Jarayonlar
function renderProcs(list) {
  const tb = $('procs');
  tb.textContent = '';
  const top = Math.max(1, ...(list || []).map((p) => p.cpu));
  for (const p of (list || []).slice(0, 10)) {
    const tr = el('tr');
    const bar = el('div', 'pbar');
    const fill = el('i');
    fill.style.width = `${(p.cpu / top) * 100}%`;
    bar.append(fill);
    const bc = el('td', 'bar-c');
    bc.append(bar);
    tr.append(el('td', null, p.count > 1 ? `${p.name} (${p.count})` : p.name), el('td', null, `${p.cpu}%`),
      el('td', null, p.mem >= 1024 ? `${(p.mem / 1024).toFixed(1)} GB` : `${p.mem} MB`), bc);
    tb.append(tr);
  }
}

// --- Tezkor tugmalar
let deckKey = '';
function renderDeck(list) {
  const key = JSON.stringify(list);
  if (key === deckKey) return;
  deckKey = key;
  const deck = $('deck');
  deck.textContent = '';
  for (const s of list || []) {
    const b = el('button', 'key');
    b.append(el('span', 'k-ic', s.icon), el('span', null, s.label));
    b.addEventListener('click', () => {
      const run = () => {
        cmd({ t: 'shortcut', id: s.id });
        b.classList.add('done');
        setTimeout(() => b.classList.remove('done'), 600);
        if (navigator.vibrate) navigator.vibrate(25);
      };
      if (s.confirm) ask(`${s.label}?`, run); else run();
    });
    deck.append(b);
  }
}
function ask(text, onYes) {
  $('confirm-text').textContent = text;
  $('confirm').hidden = false;
  $('confirm-yes').onclick = () => { $('confirm').hidden = true; onYes(); };
  $('confirm-no').onclick = () => { $('confirm').hidden = true; };
}

// --- Ob-havo (haftalik va soatlik)
function renderDaily(w) {
  const ul = $('daily');
  ul.textContent = '';
  if (!w) return;
  w.daily.forEach((d, i) => {
    const dt = new Date(d.date + 'T12:00');
    const li = el('li');
    const t = el('span', 'd-t');
    t.append(el('b', null, `${d.max}°`), el('span', null, `${d.min}°`));
    li.append(el('span', null, i === 0 ? 'Bugun' : DAYS[dt.getDay()].slice(0, 3)), el('span', 'd-ic', WICON[d.icon] || '☁️'),
      el('span', 'd-rain', d.rain ? `💧${d.rain}%` : ''), t);
    ul.append(li);
  });
}
function renderHourly(w) {
  const box = $('hourly');
  box.textContent = '';
  if (!w) return;
  $('hourly-note').textContent = `${w.text} · 💨 ${w.wind} km/s · 🌅 ${w.sunrise} 🌇 ${w.sunset}`;
  const temps = w.hourly.map((h) => h.temp);
  const lo = Math.min(...temps); const hi = Math.max(...temps);
  for (const h of w.hourly) {
    const c = el('div', 'hr');
    const bar = el('div', 'h-bar');
    bar.style.height = `${4 + ((h.temp - lo) / Math.max(hi - lo, 1)) * 14}vh`;
    c.append(el('span', 'h-t', `${h.temp}°`), bar, el('span', 'h-ic', WICON[h.icon] || '☁️'),
      el('span', 'h-rain', h.rain ? `${h.rain}%` : ''), el('span', 'h-time', h.time));
    box.append(c);
  }
}

// --- Dunyo soatlari va kalendar
let clocksKey = '';
function renderWorld() {
  const list = (state && state.worldclocks) || [['Toshkent', 'Asia/Tashkent']];
  const box = $('worldclocks');
  const key = JSON.stringify(list);
  if (key !== clocksKey) {
    clocksKey = key;
    box.textContent = '';
    for (const [name, tz] of list) {
      const c = el('div', 'card wc');
      c.dataset.tz = tz;
      c.append(el('span', null, name), el('b'), el('small'));
      box.append(c);
    }
  }
  const now = new Date();
  for (const c of box.children) {
    try {
      const parts = new Intl.DateTimeFormat('en-GB', { timeZone: c.dataset.tz, hour: '2-digit', minute: '2-digit', hourCycle: 'h23', day: 'numeric' }).formatToParts(now);
      const get = (t) => (parts.find((p) => p.type === t) || {}).value;
      c.children[1].textContent = `${get('hour')}:${get('minute')}`;
      // shu mintaqadagi soat ko'rsatkichi, telefon soatiga nisbatan
      const there = new Date(now.toLocaleString('en-US', { timeZone: c.dataset.tz }));
      const mine = new Date(now.toLocaleString('en-US'));
      const diff = Math.round((there - mine) / 3600000);
      const dayDiff = +get('day') - now.getDate();
      c.children[2].textContent = (diff === 0 ? 'shu yerda' : `${diff > 0 ? '+' : ''}${diff} soat`) + (dayDiff > 0 ? ' · ertaga' : dayDiff < 0 ? ' · kecha' : '');
    } catch (_) { c.children[1].textContent = '--:--'; }
  }
  renderCal(now);
}
let calKey = '';
function renderCal(now) {
  const key = now.toDateString();
  if (key === calKey) return;
  calKey = key;
  $('cal-title').textContent = `${MONTHS_T[now.getMonth()]} ${now.getFullYear()}`;
  const cal = $('cal');
  cal.textContent = '';
  for (const d of ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya']) cal.append(el('span', 'dn', d));
  const first = new Date(now.getFullYear(), now.getMonth(), 1);
  const start = new Date(first);
  start.setDate(1 - ((first.getDay() + 6) % 7));
  for (let i = 0; i < 42; i++) {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    if (i >= 35 && d.getMonth() !== now.getMonth()) break;
    const c = el('span', 'd', d.getDate());
    if (d.getMonth() !== now.getMonth()) c.classList.add('out');
    if (d.toDateString() === now.toDateString()) c.classList.add('today');
    cal.append(c);
  }
}
void DAYS_S;

// --- Fokus: pomodoro va eslatma
const POMO = { work: 25 * 60, break: 5 * 60 };
const pomo = JSON.parse(localStorage.getItem('pg-pomo') || 'null') || { phase: 'work', left: POMO.work, running: false, endAt: 0, done: 0 };
function pomoSave() { localStorage.setItem('pg-pomo', JSON.stringify(pomo)); }
function pomoLeft() { return pomo.running ? Math.max(0, Math.round((pomo.endAt - Date.now()) / 1000)) : pomo.left; }
function pomoRender() {
  let left = pomoLeft();
  if (pomo.running && left === 0) {
    if (pomo.phase === 'work') pomo.done++;
    pomo.phase = pomo.phase === 'work' ? 'break' : 'work';
    pomo.left = POMO[pomo.phase];
    pomo.endAt = Date.now() + pomo.left * 1000;
    left = pomo.left;
    pomoSave();
    if (navigator.vibrate) navigator.vibrate([200, 100, 200, 100, 200]);
    toast({ app: 'Fokus', title: pomo.phase === 'work' ? 'Ishga qaytish vaqti' : 'Tanaffus vaqti', text: '', time: Date.now() / 1000 });
  }
  $('pomo-time').textContent = `${pad(Math.floor(left / 60))}:${pad(left % 60)}`;
  $('pomo-phase').textContent = pomo.phase === 'work' ? 'Ish vaqti' : 'Tanaffus';
  $('pomo-count').textContent = pomo.done ? `🍅 × ${pomo.done}` : '';
  $('pomo-go').textContent = pomo.running ? 'Pauza' : 'Boshlash';
  document.querySelector('.pomo').classList.toggle('break', pomo.phase === 'break');
  $('pomo-ring').style.strokeDashoffset = 326.7 * (1 - left / POMO[pomo.phase]);
}
$('pomo-go').addEventListener('click', () => {
  if (pomo.running) { pomo.left = pomoLeft(); pomo.running = false; } else { pomo.endAt = Date.now() + pomo.left * 1000; pomo.running = true; }
  pomoSave();
  pomoRender();
});
$('pomo-reset').addEventListener('click', () => {
  Object.assign(pomo, { phase: 'work', left: POMO.work, running: false });
  pomoSave();
  pomoRender();
});
setInterval(pomoRender, 1000);
pomoRender();
$('note').value = localStorage.getItem('pg-note') || '';
$('note').addEventListener('input', () => localStorage.setItem('pg-note', $('note').value));

// ------------------------------------------------------------ bildirishnomalar
let items = [];
let unread = 0;
const hiddenIds = new Set(JSON.parse(localStorage.getItem('pg-hidden') || '[]'));

function ago(t) {
  const s = Math.max(0, Date.now() / 1000 - t);
  if (s < 60) return 'hozir';
  if (s < 3600) return Math.floor(s / 60) + ' daq';
  if (s < 86400) return Math.floor(s / 3600) + ' soat';
  const d = new Date(t * 1000);
  return `${d.getDate()}-${MONTHS[d.getMonth()]}`;
}

function noteEl(n) {
  const li = el('li', 'card note');
  const top = el('div', 'note-top');
  const when = el('span', 'note-time', ago(n.time));
  when.dataset.t = n.time;
  top.append(el('span', 'note-app', n.app), when);
  li.append(top);
  if (n.title) li.append(el('div', 'note-title', n.title));
  if (n.text) li.append(el('div', 'note-text', n.text));
  return li;
}

function render() {
  const list = $('list');
  list.textContent = '';
  const vis = items.filter((n) => !hiddenIds.has(n.id)).slice().reverse();
  vis.forEach((n) => list.append(noteEl(n)));
  $('empty').hidden = vis.length > 0;
  $('notes-count').textContent = vis.length ? `· ${vis.length}` : '';
}

function updateBadge() {
  const b = $('badge');
  if (b) { b.hidden = unread === 0; b.textContent = unread > 99 ? '99+' : unread; }
  $('unread-wrap').hidden = unread === 0;
  $('unread-line').textContent = `🔔 ${unread}`;
}

let toastTimer;
function toast(n) {
  const t = $('toast');
  t.textContent = '';
  const card = noteEl(n);
  card.className = 'note';
  t.append(card);
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 7000);
  if (navigator.vibrate) navigator.vibrate([60, 40, 60]);
}
$('toast').addEventListener('click', () => { $('toast').hidden = true; goTo(pages.findIndex((p) => p.dataset.page === 'notes')); });

$('clear').addEventListener('click', () => {
  items.forEach((n) => hiddenIds.add(n.id));
  localStorage.setItem('pg-hidden', JSON.stringify([...hiddenIds].slice(-300)));
  render();
});

setInterval(() => $$('.note-time').forEach((e) => { e.textContent = ago(+e.dataset.t); }), 30000);

// Nazoratchi: Wi-Fi almashganda ulanish uzilmasdan "osilib" qolishi mumkin.
// 25 soniya xabar kelmasa ulanishni qayta ochamiz; 45 soniya ulanib bo'lmasa sahifani qayta yuklaymiz
// (ilovada bu kompyuterni tarmoqdan qayta qidirishga olib keladi).
setInterval(() => {
  const now = Date.now();
  if (evWs && evWs.readyState === WebSocket.OPEN && now - lastMsg > 25000) {
    if (!lostSince) lostSince = now;
    const old = evWs;
    evWs = null;
    old.onclose = null;
    try { old.close(); } catch (_) { /* allaqachon yopiq */ }
    $$('.conn').forEach((e) => e.classList.remove('on'));
    eventsConnect();
  } else if (IN_APP && lostSince && now - lostSince > 45000 && navigator.onLine !== false) {
    // faqat ilovada: Chrome'da qayta yuklash xato sahifasida to'xtab qoladi, ilova esa kompyuterni qayta qidiradi
    location.reload();
  }
}, 5000);

// ------------------------------------------------------------ voqealar ulanishi
let evWs;
const IN_APP = /; wv\)/.test(navigator.userAgent);  // PanelGo Android ilovasi (WebView)
let lastMsg = Date.now();     // oxirgi xabar vaqti: agent har 2 soniyada holat yuboradi
let lostSince = 0;            // ulanish qachondan beri yo'q
function eventsConnect() {
  const ws = new WebSocket(wsBase + '/ws');
  evWs = ws;
  ws.onopen = () => { lastMsg = Date.now(); lostSince = 0; $$('.conn').forEach((e) => e.classList.add('on')); };
  ws.onclose = () => {
    if (evWs !== ws) return;  // nazoratchi almashtirgan eski ulanish
    $$('.conn').forEach((e) => e.classList.remove('on'));
    if (!lostSince) lostSince = Date.now();
    setTimeout(eventsConnect, 2000);
  };
  ws.onmessage = (e) => {
    lastMsg = Date.now();
    const msg = JSON.parse(e.data);
    if (msg.type === 'history') {
      items = msg.items;
      render();
    } else if (msg.type === 'state') {
      state = msg;
      mediaAt = Date.now();
      if (msg.stats) pushHist(msg.stats, msg.gpu);
      renderDeck(msg.shortcuts);
      renderAll();
    } else if (msg.type === 'thumb') {
      thumb = msg.data;
      renderMedia();
    } else if (msg.type === 'notification') {
      items.push(msg.item);
      items = items.slice(-60);
      render();
      if (!visible('notes')) { unread++; updateBadge(); }
      toast(msg.item);
    }
  };
}
eventsConnect();

// ------------------------------------------------------------ ekran
let scWs = null;
let mode = localStorage.getItem('pg-mode') || 'mirror';
let lastUrl = null;
let rightNext = false;

function setModeButtons() {
  $$('.seg button').forEach((b) => {
    const on = b.dataset.mode === mode;
    b.classList.toggle('on', on);
    b.setAttribute('aria-checked', on);
  });
}
setModeButtons();

function stageMsg(text) {
  $('stage-msg').textContent = text;
  $('stage-msg').hidden = !text;
  if (text) $('frame').hidden = true;
}

function screenConnect() {
  if (scWs) return;
  stageMsg('Ekran ulanmoqda…');
  const w = Math.max(screen.width, screen.height) * devicePixelRatio;
  const h = Math.min(screen.width, screen.height) * devicePixelRatio;
  scWs = new WebSocket(`${wsBase}/ws/screen?mode=${mode}&w=${Math.round(w)}&h=${Math.round(h)}`);
  scWs.binaryType = 'blob';
  scWs.onopen = () => sendQuality();
  scWs.onmessage = (e) => {
    if (typeof e.data === 'string') {
      const msg = JSON.parse(e.data);
      if (msg.type === 'blocked') stageMsg("Kompyuter qulflangan yoki ekran o'chiq. Qulfni ochsangiz, ekran shu yerda paydo bo'ladi.");
      else if (msg.type === 'unblocked') stageMsg('');
      else if (msg.type === 'meta' && !msg.monitor) {
        stageMsg(msg.mode === 'extend'
          ? "Qo'shimcha monitor topilmadi. Kompyuterda virtual monitorni o'rnating (README)."
          : 'Monitor topilmadi.');
      }
      return;
    }
    const url = URL.createObjectURL(e.data);
    const img = $('frame');
    img.onload = () => { if (lastUrl && lastUrl !== url) URL.revokeObjectURL(lastUrl); lastUrl = url; };
    img.onerror = () => URL.revokeObjectURL(url);
    img.src = url;
    img.hidden = false;
    $('stage-msg').hidden = true;
  };
  scWs.onclose = () => {
    scWs = null;
    if (visible('screen')) setTimeout(screenConnect, 1500);
  };
}

function screenClose() {
  if (scWs) { const w = scWs; scWs = null; w.onclose = null; w.close(); }
}

function send(obj) { if (scWs && scWs.readyState === 1) scWs.send(JSON.stringify(obj)); }

$$('.seg button').forEach((b) => b.addEventListener('click', () => {
  mode = b.dataset.mode;
  localStorage.setItem('pg-mode', mode);
  setModeButtons();
  send({ t: 'mode', mode });
}));

function sendQuality() {
  const [width, quality, fps] = $('q').value.split(',').map(Number);
  send({ t: 'quality', width, quality, fps });
}
$('q').value = localStorage.getItem('pg-q') || $('q').value;
$('q').addEventListener('change', () => { localStorage.setItem('pg-q', $('q').value); sendQuality(); });

$('hide').addEventListener('click', () => { $('tools').hidden = true; $('show').hidden = false; });
$('show').addEventListener('click', () => { $('tools').hidden = false; $('show').hidden = true; });
$('rclick').addEventListener('click', () => { rightNext = !rightNext; $('rclick').classList.toggle('armed', rightNext); });

// --- teginishlar: bosish, sudrash, uzoq bosish (o'ng tugma), ikki barmoq (aylantirish)
function pos(pt) {
  const r = $('frame').getBoundingClientRect();
  if (!r.width || !r.height) return null;
  return { x: (pt.clientX - r.left) / r.width, y: (pt.clientY - r.top) / r.height };
}

const g = { start: null, last: null, dragging: false, longTimer: null, twoY: null };
const stage = $('stage');

stage.addEventListener('touchstart', (e) => {
  e.preventDefault();
  if (e.touches.length === 2) {
    clearTimeout(g.longTimer);
    g.start = null;
    g.twoY = (e.touches[0].clientY + e.touches[1].clientY) / 2;
    return;
  }
  const p = pos(e.touches[0]);
  if (!p) return;
  g.start = { ...p, cx: e.touches[0].clientX, cy: e.touches[0].clientY };
  g.last = p;
  g.dragging = false;
  clearTimeout(g.longTimer);
  g.longTimer = setTimeout(() => {
    if (g.start && !g.dragging) {
      send({ t: 'click', x: p.x, y: p.y, b: 'right' });
      if (navigator.vibrate) navigator.vibrate(30);
      g.start = null;
    }
  }, 550);
}, { passive: false });

stage.addEventListener('touchmove', (e) => {
  e.preventDefault();
  if (e.touches.length === 2 && g.twoY !== null) {
    const y = (e.touches[0].clientY + e.touches[1].clientY) / 2;
    const dy = y - g.twoY;
    const p = pos(e.touches[0]);
    if (Math.abs(dy) > 12 && p) {
      send({ t: 'scroll', x: p.x, y: p.y, d: Math.round(dy / 12) * 40 });
      g.twoY = y;
    }
    return;
  }
  if (!g.start) return;
  const t = e.touches[0];
  const p = pos(t);
  if (!p) return;
  if (!g.dragging && Math.hypot(t.clientX - g.start.cx, t.clientY - g.start.cy) > 10) {
    g.dragging = true;
    clearTimeout(g.longTimer);
    send({ t: 'down', x: g.start.x, y: g.start.y });
  }
  if (g.dragging) send({ t: 'move', x: p.x, y: p.y });
  g.last = p;
}, { passive: false });

stage.addEventListener('touchend', (e) => {
  e.preventDefault();
  clearTimeout(g.longTimer);
  if (e.touches.length === 0) g.twoY = null;
  if (!g.start) return;
  if (g.dragging) {
    send({ t: 'up', x: g.last.x, y: g.last.y });
  } else {
    send({ t: 'click', x: g.start.x, y: g.start.y, b: rightNext ? 'right' : 'left' });
    if (rightNext) { rightNext = false; $('rclick').classList.remove('armed'); }
  }
  g.start = null;
}, { passive: false });

// sichqoncha bilan sinash uchun (kompyuter brauzerida)
stage.addEventListener('mousedown', (e) => { const p = pos(e); if (p) send({ t: 'down', x: p.x, y: p.y, b: e.button === 2 ? 'right' : 'left' }); });
stage.addEventListener('mouseup', (e) => { const p = pos(e); if (p) send({ t: 'up', x: p.x, y: p.y, b: e.button === 2 ? 'right' : 'left' }); });
stage.addEventListener('contextmenu', (e) => e.preventDefault());

// --- klaviatura. Android klaviaturalari Backspace'ni alohida tugma sifatida yubormaydi, shuning
// uchun maydonda doim bitta "qo'riqchi" bo'sh joy turadi: u o'chsa, demak Backspace bosilgan.
const typer = $('typer');
const SENTINEL = ' ';
function resetTyper() { typer.value = SENTINEL; typer.setSelectionRange(1, 1); }
$('kbd').addEventListener('click', () => { resetTyper(); typer.focus(); });
typer.addEventListener('input', () => {
  const v = typer.value;
  if (v.length < SENTINEL.length) send({ t: 'key', v: 'backspace' });
  else if (v.length > SENTINEL.length) send({ t: 'text', v: v.slice(SENTINEL.length) });
  resetTyper();
});
typer.addEventListener('keydown', (e) => {
  const map = { Enter: 'enter', Tab: 'tab', Escape: 'esc',
    ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down', Delete: 'delete' };
  if (map[e.key]) { e.preventDefault(); send({ t: 'key', v: map[e.key] }); }
});

// boshlang'ich sahifa
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
window.addEventListener('load', () => setTimeout(() => goTo(+(localStorage.getItem('pg-page') || 0)), 50));
