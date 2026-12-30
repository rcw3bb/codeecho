"""
HTML reporter: renders an inline self-contained report from session database results.

The HTML is generated via a Jinja2 template embedded as a module-level string — no
external files required.  The report includes a summary panel, per-clone-type stats,
and expandable code-snippet cards for every clone group.

:author: Ron Webb
:since: 1.0.0
"""

from datetime import datetime, timezone
from pathlib import Path

from jinja2 import BaseLoader, Environment
from logenrich import setup_logger

from ..models import CLONE_TYPES, ReportGroup, ScanResult

_logger = setup_logger("codeecho.reporter.html")

# ── Jinja2 template ───────────────────────────────────────────────────────────

_TEMPLATE: str = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>CodeEcho — Clone Detection Report</title>
<style>
  :root{--bg:#0f1117;--surface:#1a1d27;--border:#2e3248;--accent:#7c6af7;
        --t1:#ef4444;--t2:#f59e0b;--t3:#22c55e;--text:#e2e8f0;--muted:#94a3b8}
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--bg);color:var(--text);font-family:system-ui,sans-serif;
       font-size:14px;line-height:1.6;padding:2rem}
  h1{font-size:1.6rem;font-weight:700;margin-bottom:.25rem}
  .subtitle{color:var(--muted);margin-bottom:1rem}
  .toolbar{display:flex;align-items:center;gap:.5rem;margin-bottom:1.5rem}
  .btn{background:var(--surface);border:1px solid var(--border);border-radius:6px;
       color:var(--text);cursor:pointer;font-size:.8rem;padding:.35rem .9rem;
       font-family:inherit}
  .btn:hover{border-color:var(--accent);color:var(--accent)}
  #show-all-btn{display:none;margin-left:auto}
  .stats{display:flex;gap:1rem;flex-wrap:wrap;margin-bottom:1.5rem}
  .stat{background:var(--surface);border:1px solid var(--border);border-radius:8px;
        padding:1rem 1.5rem;min-width:130px}
  .stat.clickable{cursor:pointer;transition:border-color .15s}
  .stat.clickable:hover{border-color:var(--accent)}
  .stat.active{border-color:var(--accent)}
  .stat-val{font-size:2rem;font-weight:700}
  .stat-lbl{color:var(--muted);font-size:.8rem;text-transform:uppercase;letter-spacing:.05em}
  .type-badge{display:inline-block;border-radius:4px;padding:2px 8px;font-size:.75rem;
              font-weight:600;color:#fff}
  .t1{background:var(--t1)}.t2{background:var(--t2)}.t3{background:var(--t3)}
  .basis-badge{display:inline-block;border-radius:4px;padding:2px 8px;font-size:.75rem;
               font-weight:600;color:#fff;background:#a855f7}
  .basis-chip{display:inline-block;border-radius:4px;padding:1px 6px;font-size:.7rem;
              font-weight:600;color:#a855f7;border:1px solid #a855f7;margin-left:.4rem}
  .basis-count{font-size:1.1rem;font-weight:600;color:#a855f7;margin-left:.15rem}
  .type-section{margin-bottom:.5rem}
  .type-section>summary{display:flex;align-items:center;gap:.5rem;list-style:none;
                         font-size:1.1rem;font-weight:600;padding:.6rem .5rem .4rem;
                         border-bottom:1px solid var(--border);cursor:pointer;
                         user-select:none;margin:1.5rem 0 .75rem}
  .type-section>summary::-webkit-details-marker{display:none}
  .section-chevron{color:var(--muted);transition:transform .2s;margin-left:auto;font-style:normal}
  details.type-section[open]>summary .section-chevron{transform:rotate(90deg)}
  .group{background:var(--surface);border:1px solid var(--border);border-radius:8px;
         margin-bottom:1rem;overflow:hidden}
  .group-header{display:flex;align-items:center;gap:.75rem;padding:.75rem 1rem;
                cursor:pointer;user-select:none}
  .group-title{flex:1;font-weight:600}
  .group-meta{color:var(--muted);font-size:.8rem}
  .chevron{color:var(--muted);transition:transform .2s;font-style:normal}
  details.group[open]>summary .chevron{transform:rotate(90deg)}
  .member{border-top:1px solid var(--border);padding:.75rem 1rem}
  .member-meta{color:var(--muted);font-size:.8rem;margin-bottom:.5rem}
  .member-meta strong{color:var(--text)}
  pre{background:#0a0c12;border-radius:6px;padding:.75rem;overflow-x:auto;
      font-size:.8rem;line-height:1.5;max-height:320px}
  .empty{color:var(--muted);font-style:italic;padding:.5rem 0}
  footer{margin-top:2rem;color:var(--muted);font-size:.8rem}
  .baseline-banner{border:2px solid var(--accent);background:var(--surface);border-radius:8px;
                   padding:.9rem 1.25rem;margin-bottom:1rem;font-size:1rem}
  .settings-warning{border:2px solid var(--t2);color:var(--t2);border-radius:8px;
                    padding:.9rem 1.25rem;margin-bottom:1rem}
</style>
</head>
<body>
<h1>CodeEcho <span style="color:var(--muted);font-size:1rem;font-weight:400">v{{ result.version }}</span></h1>
<div class="subtitle">Clone Detection Report &mdash; {{ generated_at }}</div>
{% if result.baseline %}
<div class="baseline-banner">
  <strong>Baseline applied</strong> &mdash; {{ result.baseline.path }}<br/>
  {{ result.baseline.hidden_count }} clone groups hidden; only findings above the baseline are shown.
</div>
{% if result.baseline.setting_differences %}
<div class="settings-warning">
  <strong>Settings differ from the baseline</strong>
  {% for difference in result.baseline.setting_differences %}
  <div>{{ difference.describe() }}</div>
  {% endfor %}
</div>
{% endif %}
{% endif %}

<div class="toolbar">
  <button class="btn" onclick="toggleAll(true)">Expand All</button>
  <button class="btn" onclick="toggleAll(false)">Collapse All</button>
  <button id="show-all-btn" class="btn" onclick="filterType(null)">&#8592; Show All Types</button>
</div>

<div class="stats">
  <div class="stat">
    <div class="stat-val">{{ result.files_scanned }}</div>
    <div class="stat-lbl">Files Scanned</div>
  </div>
  <div class="stat">
    <div class="stat-val">{{ result.fragments_extracted }}</div>
    <div class="stat-lbl">Fragments</div>
  </div>
  <div class="stat clickable" data-type="1" onclick="filterType(1)">
    <div class="stat-val" style="color:var(--t1)">{{ result.type1_groups }}{% if basis_files is not none %}<span class="basis-count">({{ result.basis_type1_groups }})</span>{% endif %}</div>
    <div class="stat-lbl">Type-1 Groups</div>
  </div>
  <div class="stat clickable" data-type="2" onclick="filterType(2)">
    <div class="stat-val" style="color:var(--t2)">{{ result.type2_groups }}{% if basis_files is not none %}<span class="basis-count">({{ result.basis_type2_groups }})</span>{% endif %}</div>
    <div class="stat-lbl">Type-2 Groups</div>
  </div>
  <div class="stat clickable" data-type="3" onclick="filterType(3)">
    <div class="stat-val" style="color:var(--t3)">{{ result.type3_groups }}{% if basis_files is not none %}<span class="basis-count">({{ result.basis_type3_groups }})</span>{% endif %}</div>
    <div class="stat-lbl">Type-3 Groups</div>
  </div>
</div>

{% for type_num, type_label, css_class in [(1,'Type-1 — Exact Clones','t1'),
                                            (2,'Type-2 — Structural Clones','t2'),
                                            (3,'Type-3 — Near Duplicates','t3')] %}
{% set type_groups = groups_by_type[type_num] %}
<details class="type-section" data-type="{{ type_num }}" open>
  <summary>
    <span class="type-badge {{ css_class }}">Type-{{ type_num }}</span>
    {{ type_label }}
    <i class="section-chevron">&#9658;</i>
  </summary>
  {% if type_groups %}
  {% for entry in type_groups %}
  <details class="group">
    <summary class="group-header">
      <i class="chevron">&#9658;</i>
      <span class="group-title">Group {{ loop.index }} &mdash; {{ entry.members | length }} members</span>
      {% if entry.basis_internal %}
      <span class="basis-badge">Basis-to-Basis</span>
      {% endif %}
      {% if entry.group.similarity_score is not none %}
      <span class="group-meta">similarity {{ "%.0f"|format(entry.group.similarity_score * 100) }}%</span>
      {% endif %}
    </summary>
    {% for frag in entry.members %}
    <div class="member">
      <div class="member-meta">
        <strong>{{ frag.language }}</strong> {{ frag.fragment_type }} &bull;
        <strong>{{ frag.file_path }}</strong>
        lines {{ frag.start_line }}–{{ frag.end_line }}
        {% if basis_files and frag.file_path in basis_files %}
        <span class="basis-chip">BASIS</span>
        {% endif %}
      </div>
      <pre>{{ frag.source_text }}</pre>
    </div>
    {% endfor %}
  </details>
  {% endfor %}
  {% else %}
  <div class="empty">No {{ type_label }} found.</div>
  {% endif %}
</details>
{% endfor %}

<footer>Scan path{{ 's' if result.scan_path | length > 1 else '' }}: {{ result.scan_path | join(', ') }} &bull; Session: {{ result.session_id }}{% if result.basis_paths %} &bull; Basis: {{ result.basis_paths | join(', ') }}{% endif %}{% if not result.baseline %} &bull; Baseline: not applied{% endif %}</footer>

<script>
function toggleAll(open) {
  document.querySelectorAll('details').forEach(function(d) { d.open = open; });
}

function filterType(type) {
  var sections = document.querySelectorAll('.type-section');
  var showAllBtn = document.getElementById('show-all-btn');
  var statCards = document.querySelectorAll('.stat.clickable');
  if (type === null) {
    sections.forEach(function(s) { s.style.display = ''; });
    showAllBtn.style.display = 'none';
    statCards.forEach(function(c) { c.classList.remove('active'); });
  } else {
    sections.forEach(function(s) {
      s.style.display = (parseInt(s.dataset.type) === type) ? '' : 'none';
    });
    showAllBtn.style.display = 'inline-block';
    statCards.forEach(function(c) {
      c.classList.toggle('active', parseInt(c.dataset.type) === type);
    });
  }
}
</script>
</body>
</html>"""


def write(
    result: ScanResult,
    findings: list[ReportGroup],
    output_path: Path,
    basis_files: frozenset[str] | None = None,
) -> Path:
    """Render *findings* to an HTML file at *output_path*.

    When *basis_files* is given, groups duplicated purely among basis files get a
    distinct badge and each Type-N stat tile shows the basis-touching count in
    parentheses.

    :param result: Summary statistics from the scan.
    :param findings: Clone groups to report, already selected by the caller.
    :param output_path: Destination HTML file path.
    :param basis_files: Resolved ``--basis`` file paths, or ``None`` when unused.
    :returns: The resolved path of the written file.
    :since: 1.0.0
    """
    groups_by_type: dict[int, list[ReportGroup]] = {
        clone_type: [] for clone_type in CLONE_TYPES
    }
    for finding in findings:
        groups_by_type[finding.group.clone_type].append(finding)

    env = Environment(loader=BaseLoader(), autoescape=True)  # type: ignore[call-arg]
    tmpl = env.from_string(_TEMPLATE)
    html = tmpl.render(
        result=result,
        groups_by_type=groups_by_type,
        basis_files=basis_files,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    _logger.debug("HTML report written to %s", output_path)
    return output_path.resolve()
