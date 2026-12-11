const state = { experiments: [], selected: null };
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (v, digits = 2) => `${(v * 100).toFixed(digits)}%`;
const signed = (v, digits = 2) => `${v >= 0 ? "+" : ""}${(v * 100).toFixed(digits)}%`;
const pText = (p) => (p < 0.0001 ? "< 0.0001" : p.toFixed(4));
const DECISION_CLASS = { ship: "ship", hold: "hold", stop: "stop", "keep running": "keep" };

function renderPicker() {
  $("#picker").innerHTML = state.experiments
    .map((e) => `<button class="exp" data-id="${esc(e.id)}" aria-selected="${e.id === state.selected}">${esc(e.name)}</button>`)
    .join("");
}

function current() {
  return state.experiments.find((e) => e.id === state.selected);
}

function renderVerdict() {
  const e = current();
  $("#verdict").innerHTML = `
    <span class="decision ${DECISION_CLASS[e.decision]}">${esc(e.decision)}</span>
    <div>
      <h2>${esc(e.name)}</h2>
      <p class="note" style="margin-bottom:8px">${esc(e.hypothesis)} · ${e.days} days from ${esc(e.started)}</p>
      <ul>${e.rationale.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
    </div>`;
}

function renderKpis() {
  const e = current();
  const cards = [
    { label: "Control", value: pct(e.control_rate), sub: `${e.control.users.toLocaleString()} users` },
    { label: "Treatment", value: pct(e.treatment_rate), sub: `${e.treatment.users.toLocaleString()} users` },
    { label: "Relative lift", value: signed(e.lift), sub: `95% CI ${signed(e.lift_low, 1)} to ${signed(e.lift_high, 1)}` },
    { label: "p-value", value: pText(e.p), sub: `z = ${e.z.toFixed(2)}` },
  ];
  $("#kpis").innerHTML = cards
    .map((c) => `<div class="kpi"><div class="label">${c.label}</div><div class="value">${c.value}</div><div class="sub">${c.sub}</div></div>`)
    .join("");
}

function chart(e) {
  const days = e.peeking.days;
  const width = 620, height = 240, pad = { l: 46, r: 14, t: 14, b: 26 };
  const lifts = days.map((d) => d.lift);
  const maxAbs = Math.max(0.02, Math.max(...lifts.map(Math.abs)) * 1.15);
  const x = (i) => pad.l + (i / Math.max(days.length - 1, 1)) * (width - pad.l - pad.r);
  const y = (v) => pad.t + (1 - (v + maxAbs) / (2 * maxAbs)) * (height - pad.t - pad.b);
  const line = days.map((d, i) => `${x(i).toFixed(1)},${y(d.lift).toFixed(1)}`).join(" ");
  const ticks = [-maxAbs, -maxAbs / 2, 0, maxAbs / 2, maxAbs]
    .map((v) => `<line x1="${pad.l}" x2="${width - pad.r}" y1="${y(v)}" y2="${y(v)}" stroke="#1f242e" stroke-width="1" />
      <text x="${pad.l - 8}" y="${y(v) + 3}" fill="#8792a3" font-size="9.5" text-anchor="end">${(v * 100).toFixed(1)}%</text>`)
    .join("");
  const marker = e.peeking.first_crossing
    ? `<line x1="${x(e.peeking.first_crossing - 1)}" x2="${x(e.peeking.first_crossing - 1)}" y1="${pad.t}" y2="${height - pad.b}"
        stroke="#f4b740" stroke-width="1" stroke-dasharray="3 3" />
       <text x="${x(e.peeking.first_crossing - 1) + 4}" y="${pad.t + 10}" fill="#f4b740" font-size="9.5">first p &lt; 0.05</text>`
    : "";
  return `<svg viewBox="0 0 ${width} ${height}" width="100%" height="${height}" role="img" aria-label="Cumulative relative lift by day">
    ${ticks}
    <polyline points="${line}" fill="none" stroke="#6aa6ff" stroke-width="2" stroke-linejoin="round" />
    <line x1="${pad.l}" x2="${width - pad.r}" y1="${y(0)}" y2="${y(0)}" stroke="#3a4352" stroke-width="1" />
    ${marker}
    <text x="${pad.l}" y="${height - 8}" fill="#8792a3" font-size="9.5">day 1</text>
    <text x="${width - pad.r}" y="${height - 8}" fill="#8792a3" font-size="9.5" text-anchor="end">day ${days.length}</text>
  </svg>`;
}

function renderChart() {
  $("#chart").innerHTML = chart(current());
}

function renderGuardrails() {
  const e = current();
  $("#guardrails").innerHTML = `<thead><tr><th>Metric</th><th>Control</th><th>Treatment</th><th>Change</th><th>Status</th></tr></thead>
    <tbody>${e.guardrails
      .map((g) => {
        const fmt = (v) => (Math.abs(v) < 10 ? v.toFixed(2) : v.toFixed(0));
        return `<tr><td class="name">${esc(g.name)}<br /><span class="dim" style="font-size:11px">${esc(g.note)}</span></td>
          <td>${fmt(g.control)}</td><td>${fmt(g.treatment)}</td>
          <td class="${g.breached ? "bad" : "ok"}">${signed(g.change, 1)}</td>
          <td class="${g.breached ? "bad" : "ok"}">${g.breached ? "breach" : "ok"} <span class="dim">(±${(g.tolerance * 100).toFixed(0)}%)</span></td></tr>`;
      })
      .join("")}</tbody>`;
}

function renderSegments() {
  const e = current();
  $("#segments").innerHTML = `<thead><tr><th>Segment</th><th>Control</th><th>Treatment</th><th>Lift</th><th>p</th></tr></thead>
    <tbody>${e.segments
      .map((s) => `<tr><td class="name">${esc(s.name)}</td><td>${pct(s.control_rate)}</td><td>${pct(s.treatment_rate)}</td>
        <td class="${s.lift >= 0 ? "ok" : "bad"}">${signed(s.lift, 1)}</td>
        <td class="${s.significant ? "" : "dim"}">${pText(s.p)}${s.significant ? "" : " ns"}</td></tr>`)
      .join("")}</tbody>`;
}

function render() {
  renderPicker();
  renderVerdict();
  renderKpis();
  renderChart();
  renderGuardrails();
  renderSegments();
}

async function boot() {
  state.experiments = await fetch("data/readout.json", { cache: "no-cache" }).then((r) => r.json());
  state.selected = state.experiments[0].id;
  $("#meta").innerHTML = `${state.experiments.length} experiments · fixed-horizon readout<br />stats computed in stats/engine.py`;
  $("#picker").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-id]");
    if (!btn) return;
    state.selected = btn.dataset.id;
    render();
  });
  render();
}

boot();
