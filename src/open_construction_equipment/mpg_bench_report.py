# SPDX-License-Identifier: Apache-2.0
"""Offline reading-by-reading inspection of AN-MPG-004A analyzer results."""

from __future__ import annotations

import base64
import hashlib
from html import escape
from typing import Any

_GATE_TITLES = {
    "pawlLockBeforeGravityDrop": "Pawl engagement timing",
    "latchArrestLoadAndYieldMargin": "Arrest load and permanent set",
    "cbvZeroCreepHolding": "Counterbalance valve holding",
    "hoseBurstBoundedDescent": "Hose burst and descent",
    "slackChainFaultLatchLatency": "Slack chain detection",
    "chainPitchElongationGauge": "Chain wear gauge",
    "zeroUncommandedRestart": "Restart prevention",
}

_FIELDS = {
    "pawlEngagedSwitchConfirmed": "Engagement confirmed",
    "pawlFullLockTime_ms": "Full lock time",
    "peakPawlArrestLoad_N": "Peak arrest load",
    "residualPermanentSet_mm": "Permanent set",
    "cbvCreep_mm_per_h": "Valve creep",
    "cbvReliefPressure_MPa": "Relief pressure",
    "hoseBurstPeakDescent_mps": "Peak descent speed",
    "arrestDrop_mm": "Arrest drop",
    "spilledOil_mL": "Oil spilled",
    "slackSwitchTrip_ms": "Switch trip time",
    "safetyRelayLatched": "Relay latched",
    "measuredTenPitch_mm": "Ten-pitch length",
    "retireFlagged": "Retirement flagged",
    "autoRestartBlocked": "Automatic restart blocked",
    "nonZeroResetBlocked": "Nonzero reset blocked",
}


def format_limit(check: dict[str, Any]) -> str:
    """Keep full precision so close failures remain distinguishable."""
    limit = check["limit"]
    if check["operator"] == "betweenInclusive":
        return f"{limit[0]} to {limit[1]} {check['unit']} inclusive"
    return f"{check['operator']} {limit} {check['unit'] or ''}".rstrip()


def _chain_sketch(gauge: dict[str, Any]) -> str:
    """Ten links with eleven pin centers, dimensioned from the model."""
    count = gauge["gaugePitchCount"]
    length = count * 34
    links = "".join(
        f'<rect x="{34*i-12}" y="10" width="58" height="24" rx="12" '
        f'fill="{"#ff672f" if i % 2 == 0 else "#e3e6de"}" stroke="currentColor" stroke-width="2"/>'
        for i in range(count)
    )
    pins = "".join(
        f'<circle cx="{34*i}" cy="22" r="5" fill="#fff" stroke="currentColor" stroke-width="2"/>'
        for i in range(count + 1)
    )
    return f"""<svg class="chain" viewBox="-15 0 {length+30} 84" aria-hidden="true">
    {links}{pins}
    <path stroke="currentColor" fill="none" d="M0 40v22 M{length} 40v22 M0 54h{length}
    M6 51l-6 3 6 3 M{length-6} 51l6 3 -6 3"/>
    <text x="{length//2}" y="79" text-anchor="middle" font-family="monospace" font-size="13">
    {count} PITCHES / {gauge['nominalTenPitchLength_mm']:.2f} mm NOMINAL</text></svg>"""


def _gate(index: int, name: str, status: str, info: dict[str, Any]) -> str:
    by_id: dict[str, list[dict[str, Any]]] = {rid: [] for rid in info["missingRunIds"]}
    for check in info["checks"]:
        by_id.setdefault(check["runId"], []).append(check)

    rows = []
    exceptions = []
    strip = []
    # Keep the phase order of the matrix even if records arrived out of order.
    phase = {"DL": 1, "HYD": 2, "CHN": 3}
    for rid in sorted(by_id, key=lambda r: (phase[r.split("-")[0]], r)):
        checks = by_id[rid]
        state = "MISSING" if not checks else "FAIL" if rid in info["failedRunIds"] else "PASS"
        strip.append(f'<i class="{state}" title="{escape(rid)} {state}"></i>')
        if not checks:
            exceptions.append(
                f'<tr data-run="{escape(rid)}" class="MISSING"><th scope="row">{escape(rid)}</th>'
                '<td colspan="3">Required run missing</td><td>MISSING</td></tr>'
            )
        for c in checks:
            outcome = "PASS" if c["passed"] else "FAIL"
            reading = f"{c['observed']} {c['unit'] or ''}".strip()
            destination = rows if c["passed"] else exceptions
            destination.append(
                f'<tr data-run="{escape(rid)}" class="{outcome}"><th scope="row">{escape(rid)}</th>'
                f'<td>{_FIELDS[c["field"]]}</td><td>{escape(reading)}</td>'
                f'<td>{escape(format_limit(c))}</td><td>{outcome}</td></tr>'
            )

    failed = len(info["failedRunIds"])
    missing = len(info["missingRunIds"])
    issues = f'<small>{failed} failed / {missing} missing</small>' if failed or missing else ""
    return f"""<details class="gate">
    <summary><span class="number">{index:02}</span><strong>{_GATE_TITLES[name]}{issues}</strong>
    <span class="strip" aria-hidden="true">{''.join(strip)}</span>
    <span class="coverage">{info['runsSupplied']}/{info['runsRequired']}</span>
    <span class="state {status}">{status}</span></summary>
    <table><caption>{escape(name)}</caption>
    <thead><tr><th>Run ID</th><th>Reading</th><th>Observed</th><th>Expected</th><th>Result</th></tr></thead>
    <tbody>{''.join(exceptions + rows)}</tbody></table></details>"""


_SCRIPT = """const search = document.querySelector('#find');
const issues = document.querySelector('#issues');
const gates = Array.from(document.querySelectorAll('.gate'));
function filterRows() {
  const query = search.value.trim().toUpperCase();
  let visible = 0;
  gates.forEach(gate => {
    let matches = 0;
    gate.querySelectorAll('tr[data-run]').forEach(row => {
      row.hidden = !row.dataset.run.includes(query) || (issues.checked && row.classList.contains('PASS'));
      if (!row.hidden) matches++;
    });
    gate.hidden = matches === 0;
    gate.open = Boolean(query || issues.checked) && matches > 0;
    visible += matches;
  });
  document.querySelector('#matches').textContent = visible
    ? visible + (visible === 1 ? ' row' : ' rows')
    : 'No matching readings or missing runs';
}
document.querySelector('#filters').hidden = false;
search.addEventListener('input', filterRows);
issues.addEventListener('change', filterRows);
document.querySelector('#clear').addEventListener('click', () => {
  search.value = '';
  issues.checked = false;
  filterRows();
  search.focus();
});
filterRows();"""

_STYLE = """
:root{--ink:#172622;--paper:#f7f7f1;--slate:#4b5d57;--line:#c7cec6;--orange:#ff672f;
  --green:#116043;--red:#aa251c;--amber:#825201;--mono:"Liberation Mono",Consolas,monospace}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.45 "Helvetica Neue","Liberation Sans",sans-serif}
main,.mast{max-width:1190px;margin:auto;padding-inline:clamp(16px,4vw,52px)}
header{background:var(--ink);color:white}
.mast,.hero,.toolbar,#filters,.stats,footer{display:flex;align-items:center;justify-content:space-between;gap:16px}
.mast{font:600 13px var(--mono);letter-spacing:.06em;min-height:54px}
.mast b:before{content:"";display:inline-block;width:23px;height:13px;background:repeating-linear-gradient(90deg,
  var(--orange) 0 5px,transparent 5px 8px);transform:skew(-24deg);margin-right:12px;vertical-align:middle}
.hero{padding:32px 0 26px}
.chain{width:34%;max-width:360px;flex:none}
h1,h2,p{margin:0}
h1{font-size:clamp(40px,5vw,70px);line-height:1.1;letter-spacing:-.065em;margin:6px 0 12px}
h2{font-size:24px;letter-spacing:-.035em}
.meta,.coverage,.number,.state,small,footer,output,th,td,caption{font:13px/1.5 var(--mono)}
.meta{font-weight:bold;letter-spacing:.06em;overflow-wrap:anywhere}
p,small,output,.number,.meta,caption,footer{color:var(--slate)}
.stats{border-top:2px solid var(--ink);border-bottom:1px solid var(--line);padding-block:16px;gap:0}
.stats span{flex:1;padding-left:4%;border-left:1px solid var(--line);font-size:14px;color:var(--slate)}
.stats span:first-child{padding:0;border:0}
.stats b{font:600 28px var(--mono);letter-spacing:-.06em;display:block;color:var(--ink)}
.toolbar{margin:28px 0 12px;flex-wrap:wrap}
#filters{gap:12px;flex-wrap:wrap;font-size:14px}
input,button{font:inherit;color:inherit}
[type=search],button{border:1px solid #87958e;background:white;padding:8px 10px;border-radius:3px}
[type=search]{width:175px}
[type=checkbox]{vertical-align:middle;accent-color:var(--ink);width:16px;height:16px}
summary,button,label{cursor:pointer}
:focus-visible{outline:3px solid #0964ab;outline-offset:2px}
details{border-top:1px solid var(--line)}
summary{list-style:none;display:grid;grid-template-columns:32px minmax(260px,1.15fr) minmax(80px,1fr) 60px 115px 22px;
  gap:14px;align-items:center;padding:17px 12px}
summary::-webkit-details-marker{display:none}
summary:hover,button:hover{background:#e3e8df}
summary:after{content:"+";font:22px var(--mono);text-align:center}
details[open]>summary{box-shadow:inset 4px 0 var(--orange);background:#e3e8df}
details[open]>summary:after{content:"-"}
small{display:block}
.strip{display:flex;gap:2px}
i{height:16px;flex:1;max-width:14px;background:#16825b;border-radius:1px}
i.FAIL{background:var(--red);box-shadow:0 3px var(--red)}
i.MISSING{background:repeating-linear-gradient(-45deg,#ffe2a9 0 3px,#925b01 3px 5px)}
.coverage{text-align:right}
.state{padding:3px 6px;font-weight:bold;text-align:center;font-size:12px;border-radius:2px}
.state.PASS{background:#d6ede0;color:var(--green)}
.state.FAIL,tr.FAIL{background:#ffe3db;color:var(--red)}
.state.INSUFFICIENT,tr.MISSING{background:#ffebbf;color:var(--amber)}
table{border-collapse:collapse;width:100%;background:#fff;margin-bottom:18px}
caption,.legend{padding:8px 0;text-align:left;font-size:13px;overflow-wrap:anywhere}
td,th{text-align:left;border-bottom:1px solid #e4e6de;padding:7px 12px}
thead th{background:var(--ink);color:white}
tbody td:nth-child(2){font-family:"Helvetica Neue","Liberation Sans",sans-serif}
tbody tr:hover{outline:1px solid var(--ink);outline-offset:-1px}
tbody th,td:last-child{font-weight:bold}
tbody tr.PASS td:last-child{color:var(--green)}
.legend{border-top:1px solid var(--line);margin-bottom:24px}
.drawing summary{grid-template-columns:1fr 22px}
.drawing svg{width:100%;height:auto}
footer{border-top:2px solid var(--ink);margin:22px 0 30px;align-items:start;flex-wrap:wrap;overflow-wrap:anywhere}
footer div{max-width:100%;margin-top:10px}
@media(max-width:880px){
  .chain{width:30%}
  summary{grid-template-columns:24px 1fr 48px 106px 20px;gap:8px}
  .strip{grid-column:2/-1;grid-row:2}
  i{height:8px}
  #filters{justify-content:flex-start}
}
@media(max-width:660px){
  .mast{font-size:11px}
  .mast span{flex:none}
  .hero{padding-block:21px}
  .meta{font-size:11px}
  details[open]>summary{padding-left:12px}
  .chain,.number{display:none}
  .stats{display:grid;grid-template-columns:1fr 1fr;gap:12px}
  .stats span{border:0;padding:0}
  .stats b{font-size:23px}
  summary{grid-template-columns:1fr auto 18px;padding:14px 6px;font-size:15px}
  .strip{grid-column:1/3;min-width:0}
  .coverage{grid-column:3;grid-row:2;justify-self:end}
  .strip{margin-right:26px}
  .state{font-size:11px}
  summary:after{grid-column:3;grid-row:1}
  [type=search]{width:145px}
  table,tbody{display:block}
  caption{display:block}
  thead{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
  tbody tr{display:grid;grid-template-columns:1fr auto;gap:2px 8px;padding:10px;border-bottom:1px solid var(--line)}
  tbody td,tbody th{padding:0;border:none;overflow-wrap:anywhere}
  tbody td:last-child{grid-column:2;grid-row:1}
  tbody td:not(:last-child){grid-column:1/-1}
  tbody tr:not(.MISSING) td:nth-child(3):before{content:"Observed  ";color:var(--slate)}
  tbody td:nth-child(4):before{content:"Expected  ";color:var(--slate)}
}
@media print{#filters,.chain{display:none}tr,summary{break-inside:avoid}}
"""


def _csp_hash(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("ascii")).digest()).decode("ascii")


def render_bench_report(result: dict[str, Any], drawing: str) -> str:
    """All comparisons come from the analyzer. Browser code only filters rows."""
    analysis = result["recordAnalysis"]
    statuses = analysis["gateStatus"]
    sections = "".join(
        _gate(idx, name, status, analysis["gateDiagnostics"][name])
        for idx, (name, status) in enumerate(statuses.items(), 1)
    )
    passed = list(statuses.values()).count("PASS")
    failed_runs = {rid for info in analysis["gateDiagnostics"].values() for rid in info["failedRunIds"]}
    gauge = result["chainFatigueAndWear"]["wearGaugeAndSlackSwitch"]
    source = escape(analysis["dataProvenance"]).replace("_", " ")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
style-src 'sha256-{_csp_hash(_STYLE)}'; script-src 'sha256-{_csp_hash(_SCRIPT)}'">
<title>Proof bench | OCE-MPG-01</title><style>{_STYLE}</style></head>
<body><header><div class="mast"><b>OPEN CONSTRUCTION EQUIPMENT</b><span>OCE-MPG-01</span></div></header>
<main><div class="hero"><div><div class="meta">AN-MPG-004A &nbsp;/&nbsp; {source}</div>
<h1>Proof bench</h1><p>AI-assisted concept study. Unreviewed, with no physical validation or release.</p></div>
{_chain_sketch(gauge)}</div>
<div class="stats"><span><b>{analysis['runsSupplied']} / {analysis['runsRequired']}</b>Runs supplied</span>
<span><b>{passed} / {len(statuses)}</b>Gates passed</span>
<span><b>{len(failed_runs)}</b>Failed runs</span>
<span><b>{len(analysis['missingRunIds'])}</b>Missing runs</span></div>
<div class="toolbar"><h2>Gate results</h2><div id="filters" hidden>
<output id="matches" aria-live="polite"></output>
<input id="find" type="search" aria-label="Filter by run ID" placeholder="Find run ID">
<label><input id="issues" type="checkbox"> Issues only</label>
<button type="button" id="clear">Clear</button></div></div>
{sections}
<p class="legend">Each mark represents one required run. Select a gate to inspect the readings.
Filters leave the totals unchanged. A failed reading takes priority over missing runs.</p>
<details class="drawing"><summary><strong>DWG-MPG-04 &nbsp; / &nbsp; Bench and chain gauge</strong></summary>
{drawing}</details>
<footer><div>MECHANICS SHA-256<br>{escape(result['mechanicsInputSha256'])}</div>
<div>RECORDS SHA-256<br>{escape(analysis['recordsSha256'])}</div></footer>
</main><script>{_SCRIPT}</script></body></html>
"""
