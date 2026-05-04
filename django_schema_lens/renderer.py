"""Markdown rendering — convert structured data from any module to readable markdown."""

from __future__ import annotations

import json
from typing import Any

from .exceptions import RenderError


# ---------------------------------------------------------------------------
# ERD HTML template
# ---------------------------------------------------------------------------

_ERD_HTML_TEMPLATE: str = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>django-schema-lens ERD</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,monospace;background:#0f1117;color:#e2e8f0;height:100vh;overflow:hidden;display:flex;flex-direction:column}
#topbar{height:44px;background:#1a1d2e;border-bottom:1px solid #2d3150;display:flex;align-items:center;padding:0 16px;gap:16px;flex-shrink:0;z-index:100}
#topbar h1{font-size:14px;font-weight:600;color:#7c83ff;white-space:nowrap}
.stat{font-size:12px;color:#94a3b8;white-space:nowrap}
.stat span{color:#e2e8f0;font-weight:600}
#reset-btn{margin-left:auto;font-size:12px;background:#2d3150;border:1px solid #3d4280;color:#94a3b8;padding:4px 12px;border-radius:4px;cursor:pointer;flex-shrink:0}
#reset-btn:hover{background:#3d4280;color:#e2e8f0}
#canvas-wrap{flex:1;overflow:hidden;position:relative;cursor:grab;user-select:none}
#canvas-wrap.panning{cursor:grabbing}
#world{position:absolute;top:0;left:0;width:5000px;height:4000px;transform-origin:0 0}
svg#svg-layer{position:absolute;top:0;left:0;width:100%;height:100%;pointer-events:none;overflow:visible}
svg#svg-layer path.rel-line{stroke:#3d4a70;stroke-width:1.5;fill:none;pointer-events:stroke;cursor:pointer;transition:stroke .15s}
svg#svg-layer path.rel-line:hover,svg#svg-layer path.rel-line.highlighted{stroke:#7c83ff;stroke-width:2.5}
svg#svg-layer path.rel-line.o2o{stroke:#38bdf8}
svg#svg-layer path.rel-line.o2o:hover,svg#svg-layer path.rel-line.o2o.highlighted{stroke:#7dd3fc;stroke-width:2.5}
svg#svg-layer path.rel-line.m2m{stroke-dasharray:6 3}
.card{position:absolute;background:#1a1d2e;border:1px solid #2d3150;border-radius:8px;width:230px;cursor:move;transition:border-color .15s,box-shadow .15s}
.card:hover{border-color:#3d4280}
.card.highlighted{border-color:#7c83ff;box-shadow:0 0 0 2px #7c83ff30}
.card-header{padding:10px 14px 8px;border-bottom:1px solid #2d3150}
.card-title{font-size:13px;font-weight:700;color:#7c83ff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.card-title.proxy{color:#fb923c}
.card-app{font-size:10px;color:#475569;margin-top:2px}
.card-fields{padding:4px 0 6px}
.field-row{display:flex;align-items:center;gap:5px;padding:3px 14px;font-size:11px}
.field-row:hover{background:#232640}
.field-name{color:#cbd5e1;flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.field-type{color:#475569;font-size:10px;white-space:nowrap}
.badge{font-size:9px;font-weight:700;padding:1px 4px;border-radius:3px;flex-shrink:0}
.badge-pk{background:#78350f;color:#fde68a}
.badge-fk{background:#1e3a5f;color:#7dd3fc}
.badge-uk{background:#134e4a;color:#6ee7b7}
#bottombar{height:30px;background:#1a1d2e;border-top:1px solid #2d3150;display:flex;align-items:center;padding:0 16px;flex-shrink:0}
#bottombar p{font-size:10px;color:#475569}
#tooltip{position:fixed;background:#1e2235;border:1px solid #3d4280;color:#e2e8f0;font-size:11px;padding:5px 9px;border-radius:5px;pointer-events:none;z-index:300;display:none;white-space:nowrap;box-shadow:0 4px 12px #00000060}
#empty-msg{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);color:#475569;text-align:center;pointer-events:none}
#empty-msg p:first-child{font-size:16px;margin-bottom:8px}
#empty-msg p{font-size:12px}
</style>
</head>
<body>
<div id="topbar">
  <h1>django-schema-lens ERD</h1>
  <div class="stat">App: <span id="stat-app">—</span></div>
  <div class="stat">Models: <span id="stat-models">0</span></div>
  <div class="stat">Relationships: <span id="stat-rels">0</span></div>
  <button id="reset-btn" onclick="resetLayout()">Reset Layout</button>
</div>
<div id="canvas-wrap">
  <div id="world">
    <svg id="svg-layer"></svg>
  </div>
</div>
<div id="bottombar">
  <p>Drag cards to rearrange &nbsp;·&nbsp; Drag background to pan &nbsp;·&nbsp; Scroll to zoom &nbsp;·&nbsp; Click a card to highlight its relationships</p>
</div>
<div id="tooltip"></div>
<script>
const ERD_DATA = __ERD_DATA_PLACEHOLDER__;

const CARD_W = 230;
const GRID_COLS = 4;
const PAD_X = 70;
const PAD_Y = 50;
const START_X = 60;
const START_Y = 60;
const HEADER_H = 52;
const FIELD_H = 26;
const FOOTER_PAD = 8;

let positions = {};
let cardSizes = {};
let scale = 1;
let panX = 0, panY = 0;
let draggingCard = null;
let isPanning = false;
let panStart = {};
let highlighted = null;

function estimateCardHeight(model) {
  return HEADER_H + model.fields.length * FIELD_H + FOOTER_PAD;
}

function computeDefaultPositions() {
  positions = {};
  const n = ERD_DATA.models.length;
  if (!n) return;
  const cols = Math.min(GRID_COLS, Math.max(1, Math.ceil(Math.sqrt(n))));
  const numRows = Math.ceil(n / cols);
  const rowH = [];
  for (let r = 0; r < numRows; r++) {
    let maxH = 0;
    for (let c = 0; c < cols; c++) {
      const idx = r * cols + c;
      if (idx < n) maxH = Math.max(maxH, estimateCardHeight(ERD_DATA.models[idx]));
    }
    rowH.push(maxH);
  }
  ERD_DATA.models.forEach((model, i) => {
    const col = i % cols;
    const row = Math.floor(i / cols);
    let y = START_Y;
    for (let r = 0; r < row; r++) y += rowH[r] + PAD_Y;
    positions[model.name] = { x: START_X + col * (CARD_W + PAD_X), y };
  });
}

function getConnectPoint(name, side) {
  const p = positions[name];
  const s = cardSizes[name] || { w: CARD_W, h: 100 };
  if (side === 'right')  return { x: p.x + s.w,     y: p.y + s.h / 2 };
  if (side === 'left')   return { x: p.x,            y: p.y + s.h / 2 };
  if (side === 'top')    return { x: p.x + s.w / 2,  y: p.y };
  if (side === 'bottom') return { x: p.x + s.w / 2,  y: p.y + s.h };
  return { x: p.x, y: p.y };
}

function getBestSides(fromName, toName) {
  if (!positions[fromName] || !positions[toName]) return ['right', 'left'];
  const fS = cardSizes[fromName] || { w: CARD_W, h: 100 };
  const tS = cardSizes[toName]   || { w: CARD_W, h: 100 };
  const fCX = positions[fromName].x + fS.w / 2;
  const tCX = positions[toName].x   + tS.w / 2;
  return tCX >= fCX ? ['right', 'left'] : ['left', 'right'];
}

function makeBezierPath(fromName, toName) {
  const [fs, ts] = getBestSides(fromName, toName);
  const fp = getConnectPoint(fromName, fs);
  const tp = getConnectPoint(toName, ts);
  const dx = Math.max(40, Math.abs(tp.x - fp.x) * 0.5);
  const cp1x = fp.x + (fs === 'right' ? dx : -dx);
  const cp2x = tp.x + (ts === 'left'  ? -dx : dx);
  return `M ${fp.x} ${fp.y} C ${cp1x} ${fp.y} ${cp2x} ${tp.y} ${tp.x} ${tp.y}`;
}

function initSvgDefs() {
  const svg = document.getElementById('svg-layer');
  const defs = document.createElementNS('http://www.w3.org/2000/svg', 'defs');
  [
    ['arr-def', '#3d4a70'],
    ['arr-hl',  '#7c83ff'],
    ['arr-o2o', '#38bdf8'],
    ['arr-hlO2o', '#7dd3fc'],
  ].forEach(([id, color]) => {
    const m = document.createElementNS('http://www.w3.org/2000/svg', 'marker');
    m.setAttribute('id', id);
    m.setAttribute('markerWidth', '9');
    m.setAttribute('markerHeight', '6');
    m.setAttribute('refX', '8');
    m.setAttribute('refY', '3');
    m.setAttribute('orient', 'auto');
    const poly = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
    poly.setAttribute('points', '0 0, 9 3, 0 6');
    poly.setAttribute('fill', color);
    m.appendChild(poly);
    defs.appendChild(m);
  });
  svg.insertBefore(defs, svg.firstChild);
}

function drawAllLines() {
  const svg = document.getElementById('svg-layer');
  svg.querySelectorAll('path').forEach(p => p.remove());
  ERD_DATA.relationships.forEach(rel => {
    if (!positions[rel.from_model] || !positions[rel.to_model]) return;
    const isHL = highlighted && (rel.from_model === highlighted || rel.to_model === highlighted);
    const isO2O = rel.relation_type === 'OneToOne';
    const isM2M = rel.relation_type === 'ManyToMany';
    const markerId = isHL ? (isO2O ? 'arr-hlO2o' : 'arr-hl') : (isO2O ? 'arr-o2o' : 'arr-def');
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', makeBezierPath(rel.from_model, rel.to_model));
    path.setAttribute('data-from', rel.from_model);
    path.setAttribute('data-to', rel.to_model);
    let cls = 'rel-line';
    if (isM2M) cls += ' m2m';
    if (isO2O) cls += ' o2o';
    if (isHL)  cls += ' highlighted';
    path.setAttribute('class', cls);
    path.setAttribute('marker-end', 'url(#' + markerId + ')');
    if (isM2M) path.setAttribute('marker-start', 'url(#' + markerId + ')');
    path.addEventListener('mouseenter', e => {
      const tt = document.getElementById('tooltip');
      tt.textContent = rel.relation_type + ': ' + rel.from_model + '.' + rel.field_name + ' → ' + rel.to_model;
      tt.style.display = 'block';
      tt.style.left = (e.clientX + 14) + 'px';
      tt.style.top  = (e.clientY - 10) + 'px';
    });
    path.addEventListener('mousemove', e => {
      const tt = document.getElementById('tooltip');
      tt.style.left = (e.clientX + 14) + 'px';
      tt.style.top  = (e.clientY - 10) + 'px';
    });
    path.addEventListener('mouseleave', () => {
      document.getElementById('tooltip').style.display = 'none';
    });
    svg.appendChild(path);
  });
}

function createCard(model) {
  const card = document.createElement('div');
  card.className = 'card' + (highlighted === model.name ? ' highlighted' : '');
  card.id = 'card-' + model.name;
  const pos = positions[model.name] || { x: 0, y: 0 };
  card.style.left = pos.x + 'px';
  card.style.top  = pos.y + 'px';

  const hdr = document.createElement('div');
  hdr.className = 'card-header';
  const title = document.createElement('div');
  title.className = 'card-title' + (model.proxy ? ' proxy' : '');
  title.textContent = model.name + (model.proxy ? ' · proxy' : '');
  hdr.appendChild(title);
  const appLbl = document.createElement('div');
  appLbl.className = 'card-app';
  appLbl.textContent = model.app;
  hdr.appendChild(appLbl);
  card.appendChild(hdr);

  const fieldsDiv = document.createElement('div');
  fieldsDiv.className = 'card-fields';
  model.fields.forEach(f => {
    const row = document.createElement('div');
    row.className = 'field-row';
    const nm = document.createElement('span');
    nm.className = 'field-name';
    nm.textContent = f.name;
    row.appendChild(nm);
    const tp = document.createElement('span');
    tp.className = 'field-type';
    tp.textContent = f.type;
    row.appendChild(tp);
    if (f.primary_key) {
      const b = document.createElement('span');
      b.className = 'badge badge-pk'; b.textContent = 'PK'; row.appendChild(b);
    } else if (f.type === 'ForeignKey' || f.type === 'OneToOneField') {
      const b = document.createElement('span');
      b.className = 'badge badge-fk'; b.textContent = 'FK'; row.appendChild(b);
    } else if (f.unique) {
      const b = document.createElement('span');
      b.className = 'badge badge-uk'; b.textContent = 'UK'; row.appendChild(b);
    }
    fieldsDiv.appendChild(row);
  });
  card.appendChild(fieldsDiv);

  card.addEventListener('mousedown', e => {
    if (e.button !== 0) return;
    e.stopPropagation();
    const p = positions[model.name];
    draggingCard = { name: model.name, startX: e.clientX, startY: e.clientY, origX: p.x, origY: p.y };
    card.style.zIndex = 20;
    e.preventDefault();
  });
  card.addEventListener('click', e => {
    e.stopPropagation();
    highlighted = (highlighted === model.name) ? null : model.name;
    renderAll();
  });
  return card;
}

function renderAll() {
  const world = document.getElementById('world');
  world.querySelectorAll('.card').forEach(c => c.remove());
  ERD_DATA.models.forEach(model => world.appendChild(createCard(model)));
  ERD_DATA.models.forEach(model => {
    const el = document.getElementById('card-' + model.name);
    if (el) cardSizes[model.name] = { w: el.offsetWidth, h: el.offsetHeight };
  });
  drawAllLines();
}

function applyTransform() {
  document.getElementById('world').style.transform =
    'translate(' + panX + 'px,' + panY + 'px) scale(' + scale + ')';
}

function resetLayout() {
  highlighted = null;
  scale = 1; panX = 0; panY = 0;
  computeDefaultPositions();
  applyTransform();
  renderAll();
}

window.addEventListener('DOMContentLoaded', () => {
  const models = ERD_DATA.models;
  const rels   = ERD_DATA.relationships;

  document.getElementById('stat-models').textContent = models.length;
  document.getElementById('stat-rels').textContent   = rels.length;
  document.getElementById('stat-app').textContent    = ERD_DATA.app_filter || 'All';

  if (!models.length) {
    const wrap = document.getElementById('canvas-wrap');
    const msg  = document.createElement('div');
    msg.id = 'empty-msg';
    msg.innerHTML = '<p>No models found.</p><p>Add models to your Django app and re-run the command.</p>';
    wrap.appendChild(msg);
    return;
  }

  initSvgDefs();
  computeDefaultPositions();

  const world = document.getElementById('world');
  models.forEach(model => world.appendChild(createCard(model)));
  models.forEach(model => {
    const el = document.getElementById('card-' + model.name);
    if (el) cardSizes[model.name] = { w: el.offsetWidth, h: el.offsetHeight };
  });
  drawAllLines();

  document.addEventListener('mousemove', e => {
    if (draggingCard) {
      const dx = (e.clientX - draggingCard.startX) / scale;
      const dy = (e.clientY - draggingCard.startY) / scale;
      positions[draggingCard.name].x = draggingCard.origX + dx;
      positions[draggingCard.name].y = draggingCard.origY + dy;
      const card = document.getElementById('card-' + draggingCard.name);
      if (card) { card.style.left = positions[draggingCard.name].x + 'px'; card.style.top = positions[draggingCard.name].y + 'px'; }
      drawAllLines();
    }
    if (isPanning) {
      panX = panStart.panX + (e.clientX - panStart.mouseX);
      panY = panStart.panY + (e.clientY - panStart.mouseY);
      applyTransform();
    }
  });

  document.addEventListener('mouseup', () => {
    if (draggingCard) {
      const card = document.getElementById('card-' + draggingCard.name);
      if (card) card.style.zIndex = '';
      draggingCard = null;
    }
    if (isPanning) {
      isPanning = false;
      document.getElementById('canvas-wrap').classList.remove('panning');
    }
  });

  const wrap = document.getElementById('canvas-wrap');
  wrap.addEventListener('mousedown', e => {
    if (e.button !== 0 || e.target.closest('.card')) return;
    isPanning = true;
    panStart = { mouseX: e.clientX, mouseY: e.clientY, panX, panY };
    wrap.classList.add('panning');
    e.preventDefault();
  });
  wrap.addEventListener('click', e => {
    if (e.target.closest('.card')) return;
    if (highlighted) { highlighted = null; renderAll(); }
  });
  wrap.addEventListener('wheel', e => {
    e.preventDefault();
    scale = Math.min(3, Math.max(0.15, scale + (e.deltaY < 0 ? 0.1 : -0.1)));
    applyTransform();
  }, { passive: false });
});
</script>
</body>
</html>
"""


def _table(headers: list[str], rows: list[list[str]]) -> str:
    """Render a markdown pipe table.

    Args:
        headers: Column header labels.
        rows: List of rows, each a list of string cell values.
    """
    if not headers:
        raise RenderError("Cannot render a table with no headers.")
    col_widths = [max(len(h), *(len(r[i]) for r in rows), 3) for i, h in enumerate(headers)] if rows else [max(len(h), 3) for h in headers]
    sep = "| " + " | ".join("-" * w for w in col_widths) + " |"
    header_row = "| " + " | ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers)) + " |"
    data_rows = [
        "| " + " | ".join(str(cell).ljust(col_widths[i]) for i, cell in enumerate(row)) + " |"
        for row in rows
    ]
    return "\n".join([header_row, sep] + data_rows)


def _bool_icon(value: bool) -> str:
    return "Yes" if value else "No"


def render_snapshot(snapshot_data: list[dict[str, Any]]) -> str:
    """Render a full schema snapshot to markdown.

    Args:
        snapshot_data: Output of snapshot.get_snapshot().

    Returns:
        Markdown string with one section per app and one table per model.
    """
    if not snapshot_data:
        return "# Schema Snapshot\n\n_No models found._\n"

    lines: list[str] = ["# Schema Snapshot\n"]
    total_models = sum(len(app["models"]) for app in snapshot_data)
    lines.append(f"**Apps:** {len(snapshot_data)}  |  **Models:** {total_models}\n")

    for app in snapshot_data:
        lines.append(f"\n## App: `{app['label']}`\n")
        lines.append(f"Python module: `{app['name']}`  |  Models: {len(app['models'])}\n")

        for model in app["models"]:
            lines.append(f"\n### {model['name']}\n")
            lines.append(f"DB table: `{model['db_table']}`\n")

            if model["fields"]:
                headers = ["Field", "Type", "PK", "Null", "Blank", "Unique", "Default", "DB Column"]
                rows = [
                    [
                        f["name"],
                        f["type"],
                        _bool_icon(f["primary_key"]),
                        _bool_icon(f["null"]),
                        _bool_icon(f["blank"]),
                        _bool_icon(f["unique"]),
                        f["default"] or "—",
                        f["db_column"],
                    ]
                    for f in model["fields"]
                ]
                lines.append(_table(headers, rows))
                lines.append("")

            if model["unique_together"]:
                lines.append(
                    f"**Unique together:** {', '.join(str(g) for g in model['unique_together'])}\n"
                )
            if model["constraints"]:
                lines.append(f"**Constraints:** {len(model['constraints'])}\n")
            if model["indexes"]:
                lines.append(f"**Indexes:** {len(model['indexes'])}\n")

    return "\n".join(lines)


def render_diff(diff_results: list[dict[str, Any]]) -> str:
    """Render migration diff results to markdown.

    Args:
        diff_results: Output of differ.get_diff_all_apps() or a list containing
                      a single differ.get_diff() result.

    Returns:
        Markdown string with one section per app diff.
    """
    if not diff_results:
        return "# Migration Diff\n\n_No diffs found._\n"

    lines: list[str] = ["# Migration Diff\n"]

    for diff in diff_results:
        lines.append(f"\n## App: `{diff['app']}`\n")
        lines.append(
            f"**From:** `{diff['from_migration']}`  →  **To:** `{diff['to_migration']}`\n"
        )

        all_ops = diff.get("all_operations", [])
        if not all_ops:
            lines.append("_No tracked changes in this migration._\n")
            continue

        lines.append(f"**Operations:** {len(all_ops)}\n")

        headers = ["Operation", "Model", "Field / Detail"]
        rows: list[list[str]] = []

        for op in all_ops:
            op_type = op["operation"]
            model = op.get("model") or op.get("model_name") or "—"
            detail: str

            if op_type == "CreateModel":
                fields = op.get("fields", [])
                detail = f"fields: {', '.join(fields)}" if fields else "—"
            elif op_type == "AddField":
                detail = op.get("field") or "—"
            elif op_type == "RemoveField":
                detail = op.get("field") or "—"
            elif op_type == "AlterField":
                field = op.get("field") or "—"
                ftype = op.get("field_type") or "unknown"
                null = "null" if op.get("null") else "not null"
                detail = f"{field} → {ftype} ({null})"
            elif op_type in ("RenameField", "RenameModel"):
                detail = f"{op.get('old_name', '?')} → {op.get('new_name', '?')}"
            elif op_type in ("AddIndex", "RemoveIndex"):
                detail = op.get("index_name") or "—"
            elif op_type in ("AddConstraint", "RemoveConstraint"):
                detail = op.get("constraint_name") or "—"
            elif op_type in ("AlterUniqueTogether", "AlterIndexTogether"):
                ut = op.get("unique_together") or op.get("index_together") or []
                detail = str(ut) if ut else "cleared"
            else:
                detail = "—"

            rows.append([op_type, str(model), detail])

        lines.append(_table(headers, rows))
        lines.append("")

    return "\n".join(lines)


def render_models(snapshot_data: list[dict[str, Any]]) -> str:
    """Render a compact model summary table for all apps.

    Args:
        snapshot_data: Output of snapshot.get_snapshot().

    Returns:
        Markdown string with one combined table of models and their fields.
    """
    if not snapshot_data:
        return "# Model Summary\n\n_No models found._\n"

    lines: list[str] = ["# Model Summary\n"]
    total_models = sum(len(app["models"]) for app in snapshot_data)
    lines.append(f"**Apps:** {len(snapshot_data)}  |  **Models:** {total_models}\n")

    headers = ["App", "Model", "DB Table", "Fields", "Field Names"]
    rows: list[list[str]] = []

    for app in snapshot_data:
        for model in app["models"]:
            field_names = ", ".join(f["name"] for f in model["fields"])
            rows.append(
                [
                    app["label"],
                    model["name"],
                    model["db_table"],
                    str(len(model["fields"])),
                    field_names or "—",
                ]
            )

    lines.append(_table(headers, rows))
    lines.append("")
    return "\n".join(lines)


def render_audit(audit_result: dict[str, Any]) -> str:
    """Render breaking-change audit results to markdown.

    Args:
        audit_result: Output of auditor.get_audit().

    Returns:
        Markdown string with a summary table of flagged issues.
    """
    issues = audit_result.get("issues", [])
    error_count = audit_result.get("error_count", 0)
    warn_count = audit_result.get("warn_count", 0)

    lines: list[str] = ["# Breaking Change Audit\n"]
    lines.append(f"**Errors:** {error_count}  |  **Warnings:** {warn_count}  |  **Total:** {len(issues)}\n")

    if not issues:
        lines.append("_No breaking changes detected._\n")
        return "\n".join(lines)

    if error_count:
        lines.append(f"\n> **{error_count} ERROR(s) found** — these changes may cause data loss or migration failures.\n")

    headers = ["Severity", "App", "Migration", "Operation", "Model", "Field / Detail", "Message"]
    rows: list[list[str]] = [
        [
            issue["severity"],
            issue["app"],
            issue["migration"],
            issue["operation"],
            str(issue.get("model") or "—"),
            str(issue.get("field") or "—"),
            issue["message"],
        ]
        for issue in issues
    ]

    lines.append(_table(headers, rows))
    lines.append("")
    return "\n".join(lines)


def render_history(history_data: list[dict[str, Any]]) -> str:
    """Render migration history to a markdown table.

    Args:
        history_data: Output of history.get_history().

    Returns:
        Markdown string with one row per migration.
    """
    if not history_data:
        return "# Migration History\n\n_No migrations found._\n"

    lines: list[str] = ["# Migration History\n"]
    lines.append(f"**Total migrations:** {len(history_data)}\n")

    headers = ["#", "App", "Migration", "Operations", "Operation Types", "Dependencies"]
    rows: list[list[str]] = [
        [
            entry["number"],
            entry["app"],
            entry["name"],
            str(entry["operation_count"]),
            ", ".join(entry["operation_types"]) or "—",
            ", ".join(entry["dependencies"]) or "—",
        ]
        for entry in history_data
    ]

    lines.append(_table(headers, rows))
    lines.append("")
    return "\n".join(lines)


def render_erd_mermaid(erd_data: dict[str, Any]) -> str:
    """Render ERD data as a Mermaid erDiagram markdown block.

    The output is a valid Mermaid ``erDiagram`` fenced code block that renders
    automatically on GitHub and other Mermaid-aware viewers.

    Relationship notation used:

    - ForeignKey (many-to-one): ``}o--||``
    - OneToOneField (one-to-one): ``||--||``
    - ManyToManyField (many-to-many): ``}o--o{``

    Args:
        erd_data: Output of :func:`~django_schema_lens.erd.get_erd_data`.

    Returns:
        Markdown string containing the Mermaid ERD block.
    """
    models_list: list[dict[str, Any]] = erd_data.get("models", [])
    relationships: list[dict[str, Any]] = erd_data.get("relationships", [])
    app_filter: str | None = erd_data.get("app_filter")

    if not models_list:
        title = f"# ERD — {app_filter}" if app_filter else "# ERD — All Apps"
        return f"{title}\n\n_No models found._\n"

    title = f"# ERD — {app_filter}" if app_filter else "# ERD — All Apps"
    lines: list[str] = [title, "", "```mermaid", "erDiagram"]

    _REL_NOTATION: dict[str, str] = {
        "ForeignKey": "}o--||",
        "OneToOne": "||--||",
        "ManyToMany": "}o--o{",
    }

    for model in models_list:
        lines.append(f"    {model['name']} {{")
        for field in model.get("fields", []):
            name: str = field["name"].replace(" ", "_")
            ftype: str = field["type"]
            if field.get("primary_key"):
                suffix = " PK"
            elif ftype in ("ForeignKey", "OneToOneField"):
                suffix = " FK"
            elif field.get("unique"):
                suffix = " UK"
            else:
                suffix = ""
            lines.append(f"        {ftype} {name}{suffix}")
        lines.append("    }")

    for rel in relationships:
        notation = _REL_NOTATION.get(rel["relation_type"], "}o--||")
        from_m: str = rel["from_model"]
        to_m: str = rel["to_model"]
        field_name: str = rel["field_name"]
        lines.append(f"    {from_m} {notation} {to_m} : {field_name}")

    lines.extend(["```", ""])
    return "\n".join(lines)


def render_erd_html(erd_data: dict[str, Any]) -> str:
    """Render ERD data as a standalone interactive HTML file.

    The returned string is a self-contained HTML document with all CSS and
    JavaScript inlined.  It has zero external dependencies and works when
    opened directly from the filesystem (``file://`` protocol).

    Features:

    - Dark-themed canvas with model cards showing fields and type badges
    - Bezier relationship lines (solid FK/O2O, dashed M2M) with arrowheads
    - Drag cards to reposition; drag background to pan; scroll to zoom
    - Click a model card to highlight its relationships
    - Hover a relationship line for a tooltip with field details
    - Reset Layout button restores the default grid arrangement

    Args:
        erd_data: Output of :func:`~django_schema_lens.erd.get_erd_data`.

    Returns:
        Complete HTML document string.
    """
    safe_data: dict[str, Any] = {
        "models": erd_data.get("models", []),
        "relationships": erd_data.get("relationships", []),
        "app_filter": erd_data.get("app_filter"),
    }
    js_data = json.dumps(safe_data, ensure_ascii=False)
    return _ERD_HTML_TEMPLATE.replace("__ERD_DATA_PLACEHOLDER__", js_data, 1)
