#!/usr/bin/env python3
"""Builds an HTML report of the aim test runs (damage, accuracy, ... over time).

Reads etserver/homepath/legacy/aimtest/aimtest.sqlite on the server over ssh (host `et`, as
deploy.sh), and writes a self-contained aimtest-report.html next to this script, then opens it.

Usage: ./aimtest_report.py [--no-open] [--out FILE]
"""
import argparse
import json
import re
import subprocess
import sys
import webbrowser
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REMOTE_DB = "etserver/homepath/legacy/aimtest/aimtest.sqlite"
QUERY = ("SELECT id, guid, name, mode, weapon, damage, shots, hits, headshots, kills, played_at "
         "FROM runs ORDER BY played_at, id")

# aim_test.lua: MODES and WEAPONS
MODE_MINUTES = {"3": 3, "1": 1, "1 pistol": 1}
PISTOLS = {"colt", "luger"}


def fetch_runs():
    # -readonly: never take a write lock on the database the servers use
    cmd = ["ssh", "et", f"sqlite3 -readonly -json {REMOTE_DB} '{QUERY}'"]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    return json.loads(out) if out.strip() else []


def strip_colors(name):
    """ET color codes: ^ followed by any character."""
    return re.sub(r"\^.", "", name).strip() or name


def build(runs):
    players = {}  # guid -> latest name, run count
    rows = []
    for r in runs:
        mode = r["mode"]
        weapon = r["weapon"] or ("colt" if "pistol" in mode else "thompson")
        players.setdefault(r["guid"], {"guid": r["guid"], "runs": 0})
        players[r["guid"]]["name"] = strip_colors(r["name"])  # rows are oldest first
        players[r["guid"]]["runs"] += 1
        rows.append({
            "id": r["id"], "guid": r["guid"], "mode": mode, "weapon": weapon,
            "cls": "pistol" if weapon in PISTOLS else "smg",
            "minutes": MODE_MINUTES.get(mode, int(mode.split()[0]) if mode[:1].isdigit() else 1),
            "damage": r["damage"], "shots": r["shots"], "hits": r["hits"],
            "headshots": r["headshots"], "kills": r["kills"], "t": r["played_at"],
        })
    player_list = sorted(players.values(), key=lambda p: -p["runs"])
    return {"runs": rows, "players": player_list}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=SCRIPT_DIR / "aimtest-report.html")
    ap.add_argument("--no-open", action="store_true", help="don't open the report in the browser")
    args = ap.parse_args()

    try:
        runs = fetch_runs()
    except subprocess.CalledProcessError as e:
        sys.exit(f"Can't read the aim test database over ssh:\n{e.stderr}")

    data = json.dumps(build(runs), separators=(",", ":")).replace("</", "<\\/")
    args.out.write_text(TEMPLATE.replace("__DATA__", data), encoding="utf-8")
    print(f"{len(runs)} runs -> {args.out}")
    if not args.no_open:
        webbrowser.open(args.out.resolve().as_uri())


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Aim test progress</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root {
  color-scheme: light;
  --surface: #fcfcfb; --surface-2: #f3f2ef; --border: #dedcd6;
  --text: #0b0b0b; --text-2: #52514e; --muted: #8a8984; --grid: #ebe9e4;
  --good: #006300; --bad: #b42323;
  --s1: #2a78d6; --s2: #eb6834; --s3: #1baf7a; --s4: #eda100;
  --s5: #e87ba4; --s6: #008300; --s7: #6250d6; --s8: #e34948;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --surface: #1a1a19; --surface-2: #242423; --border: #3a3a37;
    --text: #f0efec; --text-2: #c3c2b7; --muted: #8f8e88; --grid: #2e2e2c;
    --good: #4cc34c; --bad: #f07777;
    --s1: #3987e5; --s2: #d95926; --s3: #199e70; --s4: #c98500;
    --s5: #d55181; --s6: #0ca30c; --s7: #9085e9; --s8: #e66767;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--surface); color: var(--text);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1200px; margin: 0 auto; padding: 24px 16px 48px; }
h1 { font-size: 22px; margin: 0 0 4px; }
.sub { color: var(--text-2); margin: 0 0 20px; }
.filters { display: flex; flex-wrap: wrap; gap: 12px 20px; align-items: end;
  padding: 12px 14px; background: var(--surface-2); border: 1px solid var(--border); border-radius: 10px; }
.filters label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--text-2); }
select, input { font: inherit; color: var(--text); background: var(--surface);
  border: 1px solid var(--border); border-radius: 6px; padding: 5px 8px; }
input[type=number] { width: 80px; }
.seg { display: inline-flex; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; }
.seg button { font: inherit; border: 0; background: var(--surface); color: var(--text-2); padding: 5px 10px; cursor: pointer; }
.seg button + button { border-left: 1px solid var(--border); }
.seg button.on { background: var(--text); color: var(--surface); }
.players { margin-top: 12px; display: flex; flex-wrap: wrap; gap: 6px; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px;
  border: 1px solid var(--border); background: var(--surface); cursor: pointer; user-select: none; color: var(--text-2); }
.chip.on { color: var(--text); border-color: var(--text-2); }
.chip .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--border); }
.chip .n { color: var(--muted); font-size: 12px; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; margin: 18px 0; }
.tile { border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; }
.tile h3 { margin: 0 0 8px; font-size: 14px; display: flex; align-items: center; gap: 8px; }
.tile .dot { width: 10px; height: 10px; border-radius: 50%; }
.verdict { font-size: 20px; font-weight: 600; margin-bottom: 6px; }
.up { color: var(--good); } .down { color: var(--bad); } .flat { color: var(--text-2); }
.kv { display: grid; grid-template-columns: auto auto; gap: 2px 12px; font-size: 13px; color: var(--text-2); }
.kv b { color: var(--text); font-weight: 500; text-align: right; font-variant-numeric: tabular-nums; }
.card { border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin-bottom: 16px; }
.card h2 { font-size: 15px; margin: 0 0 2px; }
.card .note { color: var(--muted); font-size: 12px; margin: 0 0 10px; }
.chart { position: relative; height: 380px; }
.chart.small { height: 260px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 800px) { .grid2 { grid-template-columns: 1fr; } .chart { height: 300px; } }
.tablewrap { overflow-x: auto; max-height: 480px; overflow-y: auto; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; font-size: 13px; }
th, td { padding: 5px 8px; text-align: right; border-bottom: 1px solid var(--grid); white-space: nowrap; }
th { position: sticky; top: 0; background: var(--surface); color: var(--text-2); font-weight: 500; cursor: pointer; }
th:first-child, td:first-child, th:nth-child(2), td:nth-child(2) { text-align: left; }
.empty { color: var(--muted); padding: 40px; text-align: center; }
</style>
</head>
<body>
<main>
  <h1>Aim test progress</h1>
  <p class="sub" id="sub"></p>

  <div class="filters">
    <label>Mode <select id="mode"></select></label>
    <label>Weapon <span class="seg" id="cls">
      <button data-v="all">All</button><button data-v="smg">SMG</button><button data-v="pistol">Pistol</button></span></label>
    <label>Gun <select id="weapon"></select></label>
    <label>Metric <select id="metric">
      <option value="damage">Damage</option>
      <option value="dpm">Damage per minute</option>
      <option value="acc">Accuracy %</option>
      <option value="hs">Headshots % of hits</option>
      <option value="kills">Kills</option>
    </select></label>
    <label>X axis <span class="seg" id="xaxis">
      <button data-v="date">Date</button><button data-v="run">Run #</button></span></label>
    <label>Rolling avg (runs) <input type="number" id="win" min="1" max="50" value="10"></label>
    <label>Hide runs under (damage) <input type="number" id="mindmg" min="0" step="100" value="0"
      title="Runs ended early with /aimtest stop are saved too; this hides them"></label>
  </div>
  <div class="players" id="players"></div>

  <div class="tiles" id="tiles"></div>

  <div class="card">
    <h2 id="mainTitle"></h2>
    <p class="note">Dots: single runs. Solid line: rolling average. Dashed: linear trend.</p>
    <div class="chart"><canvas id="main"></canvas></div>
  </div>

  <div class="grid2">
    <div class="card">
      <h2>Daily average</h2>
      <p class="note">Mean of the metric per day played.</p>
      <div class="chart small"><canvas id="daily"></canvas></div>
    </div>
    <div class="card">
      <h2>Daily best</h2>
      <p class="note">Best run of each day played.</p>
      <div class="chart small"><canvas id="best"></canvas></div>
    </div>
  </div>

  <div class="card">
    <h2>Runs</h2>
    <p class="note">Newest first. Click a header to sort.</p>
    <div class="tablewrap"><table id="table"></table></div>
  </div>
</main>

<script>
const DATA = __DATA__;
const SLOTS = 8;
const METRICS = {
  damage: { label: "Damage", f: r => r.damage, fmt: v => Math.round(v).toLocaleString() },
  dpm:    { label: "Damage per minute", f: r => r.damage / r.minutes, fmt: v => Math.round(v).toLocaleString() },
  acc:    { label: "Accuracy %", f: r => r.shots ? 100 * r.hits / r.shots : null, fmt: v => v.toFixed(1) + "%" },
  hs:     { label: "Headshots % of hits", f: r => r.hits ? 100 * r.headshots / r.hits : null, fmt: v => v.toFixed(1) + "%" },
  kills:  { label: "Kills", f: r => r.kills, fmt: v => v.toFixed(v % 1 ? 1 : 0) },
};
const GUNS = { thompson: "Thompson", mp40: "MP40", colt: "Colt", luger: "Luger" };
// a player's color follows them (their place by run count), never the selection
const colorSlot = Object.fromEntries(DATA.players.map((p, i) => [p.guid, i % SLOTS]));
const nameOf = Object.fromEntries(DATA.players.map(p => [p.guid, p.name]));

const state = {
  mode: null, cls: "all", weapon: "all", metric: "damage", x: "date", win: 10, minDmg: 0,
  players: new Set(DATA.players.length ? [DATA.players[0].guid] : []), sort: { k: "t", d: -1 },
};
try { Object.assign(state, JSON.parse(localStorage.getItem("aimtest-report") || "{}"),
  { players: new Set(JSON.parse(localStorage.getItem("aimtest-report-players") || "null") || state.players) }); } catch (e) {}
function save() {
  try {
    const { players, ...rest } = state;
    localStorage.setItem("aimtest-report", JSON.stringify(rest));
    localStorage.setItem("aimtest-report-players", JSON.stringify([...players]));
  } catch (e) {}
}

const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const color = guid => css("--s" + (colorSlot[guid] + 1));
const alpha = (hex, a) => hex + Math.round(a * 255).toString(16).padStart(2, "0");
const day = t => { const d = new Date(t * 1000); d.setHours(0, 0, 0, 0); return d.getTime() / 1000; };
const fmtDate = t => new Date(t * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short" });
const fmtDateTime = t => new Date(t * 1000).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const mean = a => a.reduce((s, v) => s + v, 0) / a.length;

// ---- filters ----
const modes = [...new Set(DATA.runs.map(r => r.mode))];
const modeCount = m => DATA.runs.filter(r => r.mode === m).length;
modes.sort((a, b) => modeCount(b) - modeCount(a));
if (!modes.includes(state.mode)) state.mode = modes[0];
const $ = id => document.getElementById(id);
$("mode").innerHTML = modes.map(m => `<option value="${m}">${m} (${modeCount(m)} runs)</option>`).join("");

function bindSeg(id, key) {
  const el = $(id);
  el.querySelectorAll("button").forEach(b => b.onclick = () => { state[key] = b.dataset.v; if (key === "cls") state.weapon = "all"; render(); });
}
bindSeg("cls", "cls"); bindSeg("xaxis", "x");
$("mode").onchange = e => { state.mode = e.target.value; state.weapon = "all"; render(); };
$("weapon").onchange = e => { state.weapon = e.target.value; render(); };
$("metric").onchange = e => { state.metric = e.target.value; render(); };
$("win").onchange = e => { state.win = Math.max(1, +e.target.value || 1); render(); };
$("mindmg").onchange = e => { state.minDmg = Math.max(0, +e.target.value || 0); render(); };

function baseRuns() {  // everything but the player filter
  return DATA.runs.filter(r => r.mode === state.mode
    && (state.cls === "all" || r.cls === state.cls)
    && (state.weapon === "all" || r.weapon === state.weapon)
    && r.damage >= state.minDmg);
}

function renderFilters(base) {
  $("mode").value = state.mode;
  $("metric").value = state.metric;
  $("win").value = state.win;
  $("mindmg").value = state.minDmg;
  for (const [id, key] of [["cls", "cls"], ["xaxis", "x"]])
    $(id).querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.v === state[key]));
  const guns = [...new Set(DATA.runs.filter(r => r.mode === state.mode && (state.cls === "all" || r.cls === state.cls)).map(r => r.weapon))];
  if (state.weapon !== "all" && !guns.includes(state.weapon)) state.weapon = "all";
  $("weapon").innerHTML = `<option value="all">Any</option>` + guns.map(g => `<option value="${g}">${GUNS[g] || g}</option>`).join("");
  $("weapon").value = state.weapon;

  const counts = {};
  base.forEach(r => counts[r.guid] = (counts[r.guid] || 0) + 1);
  $("players").innerHTML = DATA.players.filter(p => counts[p.guid] || state.players.has(p.guid)).map(p =>
    `<span class="chip ${state.players.has(p.guid) ? "on" : ""}" data-g="${p.guid}">
      <span class="dot" style="${state.players.has(p.guid) ? "background:" + color(p.guid) : ""}"></span>
      ${esc(p.name)} <span class="n">${counts[p.guid] || 0}</span></span>`).join("");
  $("players").querySelectorAll(".chip").forEach(c => c.onclick = () => {
    const g = c.dataset.g;
    state.players.has(g) ? state.players.delete(g) : state.players.add(g);
    render();
  });
}
const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// ---- stats ----
function series(runs) {  // runs of one player, oldest first, with x and y
  const m = METRICS[state.metric];
  return runs.map((r, i) => ({ r, x: state.x === "date" ? r.t : i + 1, y: m.f(r) })).filter(p => p.y != null);
}
function rolling(pts, w) {
  return pts.map((p, i) => ({ x: p.x, y: mean(pts.slice(Math.max(0, i - w + 1), i + 1).map(q => q.y)) }));
}
function regress(xs, ys) {
  const n = xs.length; if (n < 2) return null;
  const mx = mean(xs), my = mean(ys);
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) ** 2; syy += (ys[i] - my) ** 2; }
  if (!sxx) return null;
  const b = sxy / sxx;
  return { b, a: my - b * mx, r2: syy ? (sxy * sxy) / (sxx * syy) : 0 };
}

function renderTiles(byPlayer) {
  const m = METRICS[state.metric];
  const html = [...byPlayer].map(([g, runs]) => {
    const pts = series(runs);
    if (!pts.length) return "";
    const ys = pts.map(p => p.y);
    const k = Math.min(state.win, Math.floor(ys.length / 2)) || 1;
    const first = mean(ys.slice(0, k)), last = mean(ys.slice(-k));
    const reg = regress(pts.map((p, i) => i), ys);  // per run, so gaps between days don't matter
    const regDays = regress(pts.map(p => p.r.t / 86400), ys);
    const change = first ? (last - first) / first * 100 : 0;
    let verdict = "Not enough runs", cls = "flat";
    if (ys.length >= 4 && reg) {
      if (Math.abs(change) < 3) { verdict = "≈ Holding steady"; cls = "flat"; }
      else if (change > 0) { verdict = `▲ Improving +${change.toFixed(1)}%`; cls = "up"; }
      else { verdict = `▼ Dropping ${change.toFixed(1)}%`; cls = "down"; }
    }
    const best = Math.max(...ys);
    const days = new Set(runs.map(r => day(r.t))).size;
    return `<div class="tile">
      <h3><span class="dot" style="background:${color(g)}"></span>${esc(nameOf[g])}</h3>
      <div class="verdict ${cls}">${verdict}</div>
      <div class="kv">
        <span>First ${k} runs avg</span><b>${m.fmt(first)}</b>
        <span>Last ${k} runs avg</span><b>${m.fmt(last)}</b>
        <span>Trend per 10 runs</span><b>${reg ? (reg.b >= 0 ? "+" : "") + m.fmt(reg.b * 10) : "–"}</b>
        <span>Trend per week</span><b>${regDays ? (regDays.b >= 0 ? "+" : "") + m.fmt(regDays.b * 7) : "–"}</b>
        <span>Best / overall avg</span><b>${m.fmt(best)} / ${m.fmt(mean(ys))}</b>
        <span>Runs / days played</span><b>${ys.length} / ${days}</b>
      </div></div>`;
  }).join("");
  $("tiles").innerHTML = html;
}

// ---- charts ----
Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
const charts = {};
function axisOpts(isDate) {
  return {
    type: "linear", grid: { color: css("--grid") }, border: { color: css("--border") },
    ticks: { color: css("--text-2"), maxTicksLimit: 10, callback: v => isDate ? fmtDate(v) : v },
  };
}
function makeChart(id, datasets, isDate, tooltipTitle) {
  charts[id]?.destroy();
  const m = METRICS[state.metric];
  charts[id] = new Chart($(id), {
    type: "scatter",
    data: { datasets },
    options: {
      animation: false, maintainAspectRatio: false, parsing: false,
      interaction: { mode: "nearest", intersect: false },
      scales: {
        x: axisOpts(isDate),
        y: { grid: { color: css("--grid") }, border: { display: false },
             ticks: { color: css("--text-2"), callback: v => m.fmt(v) } },
      },
      plugins: {
        legend: { display: state.players.size > 1, labels: { color: css("--text-2"), usePointStyle: true, boxHeight: 8,
          filter: it => !it.text.includes("·") } },
        tooltip: { filter: it => !it.dataset.label.includes("trend"),
          callbacks: { title: tooltipTitle, label: it => `${it.dataset.label}: ${m.fmt(it.parsed.y)}` } },
      },
    },
  });
}

function renderCharts(byPlayer) {
  const m = METRICS[state.metric];
  const isDate = state.x === "date";
  $("mainTitle").textContent = `${m.label} per run, ${isDate ? "over time" : "by run number"}`;
  const ds = [];
  for (const [g, runs] of byPlayer) {
    const pts = series(runs), c = color(g), name = nameOf[g];
    if (!pts.length) continue;
    ds.push({ label: name, data: pts.map(p => ({ x: p.x, y: p.y, r: p.r })), backgroundColor: alpha(c, .35),
      borderColor: alpha(c, .35), pointRadius: 3, pointHoverRadius: 6, order: 2 });
    ds.push({ label: name + " · rolling avg", data: rolling(pts, state.win), type: "line", borderColor: c,
      borderWidth: 2, pointRadius: 0, pointHitRadius: 0, tension: 0, order: 1 });
    const reg = regress(pts.map(p => p.x), pts.map(p => p.y));
    if (reg) {
      const x0 = pts[0].x, x1 = pts.at(-1).x;
      ds.push({ label: name + " · trend", data: [{ x: x0, y: reg.a + reg.b * x0 }, { x: x1, y: reg.a + reg.b * x1 }],
        type: "line", borderColor: c, borderDash: [6, 4], borderWidth: 1.5, pointRadius: 0, order: 0 });
    }
  }
  makeChart("main", ds, isDate, items => {
    const r = items[0]?.raw?.r;
    return r ? `${fmtDateTime(r.t)} · ${GUNS[r.weapon] || r.weapon} · ${r.damage} dmg, ${(100 * r.hits / (r.shots || 1)).toFixed(1)}% acc, ${r.kills} kills`
             : (isDate ? fmtDate(items[0].parsed.x) : "run " + items[0].parsed.x);
  });

  for (const [id, agg] of [["daily", mean], ["best", a => Math.max(...a)]]) {
    const dds = [];
    for (const [g, runs] of byPlayer) {
      const per = new Map();
      for (const p of series(runs)) { const d = day(p.r.t); (per.get(d) || per.set(d, []).get(d)).push(p.y); }
      const pts = [...per].map(([d, ys], i) => ({ x: isDate ? d : i + 1, y: agg(ys), n: ys.length, d }));
      if (!pts.length) continue;
      dds.push({ label: nameOf[g], data: pts, type: "line", borderColor: color(g), backgroundColor: color(g),
        borderWidth: 2, pointRadius: 4, pointHoverRadius: 6, tension: 0 });
    }
    makeChart(id, dds, isDate, items => { const p = items[0]?.raw; return p ? `${fmtDate(p.d)} · ${p.n} run${p.n > 1 ? "s" : ""}` : ""; });
  }
}

function renderTable(runs) {
  const cols = [
    ["t", "Date", r => fmtDateTime(r.t)], ["name", "Player", r => esc(nameOf[r.guid])],
    ["weapon", "Gun", r => GUNS[r.weapon] || r.weapon], ["damage", "Damage", r => r.damage],
    ["acc", "Acc", r => r.shots ? (100 * r.hits / r.shots).toFixed(1) + "%" : "–"],
    ["shots", "Shots", r => r.shots], ["hits", "Hits", r => r.hits], ["headshots", "HS", r => r.headshots],
    ["kills", "Kills", r => r.kills],
  ];
  const key = { acc: r => r.shots ? r.hits / r.shots : 0, name: r => nameOf[r.guid].toLowerCase() };
  const { k, d } = state.sort, kf = key[k] || (r => r[k]);
  const sorted = [...runs].sort((a, b) => (kf(a) > kf(b) ? 1 : kf(a) < kf(b) ? -1 : 0) * d);
  $("table").innerHTML = `<thead><tr>${cols.map(([k2, h]) => `<th data-k="${k2}">${h}${k2 === k ? (d > 0 ? " ▲" : " ▼") : ""}</th>`).join("")}</tr></thead>` +
    `<tbody>${sorted.map(r => `<tr>${cols.map(c => `<td>${c[2](r)}</td>`).join("")}</tr>`).join("")}</tbody>`;
  $("table").querySelectorAll("th").forEach(th => th.onclick = () => {
    state.sort = { k: th.dataset.k, d: state.sort.k === th.dataset.k ? -state.sort.d : -1 }; renderTable(runs); save();
  });
}

function render() {
  const base = baseRuns();
  renderFilters(base);
  const runs = base.filter(r => state.players.has(r.guid));
  const byPlayer = new Map();
  for (const p of DATA.players) {
    const rs = runs.filter(r => r.guid === p.guid);
    if (rs.length) byPlayer.set(p.guid, rs);
  }
  if (!byPlayer.size) {
    $("tiles").innerHTML = `<div class="empty">No runs for this selection. Pick a player above.</div>`;
  } else renderTiles(byPlayer);
  renderCharts(byPlayer);
  renderTable(runs);
  save();
}

const last = DATA.runs.length ? fmtDateTime(DATA.runs.at(-1).t) : "–";
$("sub").textContent = `${DATA.runs.length} runs by ${DATA.players.length} players · last run ${last} · ` +
  `click a player to toggle them (colors stay with the player)`;
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", render);
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
