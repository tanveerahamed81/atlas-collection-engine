"""Generate a self-contained, offline collection evidence inspector.

The report is data, never HTML. All dynamic content is inserted with textContent.
The sole embedded JSON block escapes HTML-sensitive characters before insertion.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .explain import compact_derivations, compact_topology

MAX_REPORT_BYTES = 32 * 1024 * 1024


def _browser_numbers(value):
    """Preserve counters beyond JavaScript's exact integer range as decimals.

    This changes only the embedded display copy. The complete report and raw
    captures retain their original values and types.
    """
    if type(value) is int and abs(value) > 2 ** 53 - 1:
        return str(value)
    if isinstance(value, dict):
        return {key: _browser_numbers(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_browser_numbers(item) for item in value]
    return value


def compact_report(report: dict) -> dict:
    """Copy and bound the HTML preview without changing the complete report.

    Retain at most 512 device records, 5,000 events, 100 rows per fact table
    and 100 candidate entries per planning list.
    If necessary, remove inline raw/text payloads from the largest attempts.
    Every removal is declared in ``ui_limits`` and on the affected record.
    Original ``report.json`` and the artifact files are outside this function.
    String payloads are shared until removed; no full JSON copy is made.
    """
    if not isinstance(report, dict):
        raise TypeError("report must be a dictionary")
    result = dict(report)
    devices = report.get("devices", [])
    events = report.get("events", [])
    devices = devices if isinstance(devices, list) else []
    events = events if isinstance(events, list) else []
    limits = {
        "version": 1, "devices_total": len(devices), "devices_shown": min(len(devices), 512),
        "events_total": len(events), "events_shown": min(len(events), 5000),
        "fact_tables_trimmed": 0, "fact_rows_omitted": 0,
        "planning_lists_trimmed": 0, "planning_entries_omitted": 0,
        "derived_lists_trimmed": 0, "derived_rows_omitted": 0, "derived_features_omitted": 0,
        "topology_entries_omitted": 0,
        "inline_attempts_omitted": 0, "inline_payload_bytes_omitted": 0,
        "full_evidence": "The complete report.json and artifact files retain the original evidence.",
    }
    result["ui_limits"] = limits
    result["events"] = list(events[:5000])
    result["devices"] = []
    if 'topology' in report:
        result['topology'] = compact_topology(report['topology'])
        limits['topology_entries_omitted'] = sum(
            result['topology'].get('preview_' + key + '_omitted', 0)
            for key in ('rows', 'links', 'dependencies', 'diagnostics', 'devices'))
    candidates = []

    def compact_plan(value):
        if not isinstance(value, dict) or not isinstance(value.get("candidate_outcomes"), list):
            return value
        entries = value["candidate_outcomes"]
        if len(entries) <= 100:
            return value
        plan = dict(value)
        plan["candidate_outcomes"] = entries[:100]
        plan["ui_candidates_total"] = len(entries)
        plan["ui_candidates_omitted"] = len(entries) - 100
        plan["ui_notice"] = "Planning list limited to 100 entries in this HTML preview; full report.json retains every recorded decision."
        limits["planning_lists_trimmed"] += 1
        limits["planning_entries_omitted"] += len(entries) - 100
        return plan

    for original in devices[:512]:
        if not isinstance(original, dict):
            result["devices"].append(original)
            continue
        device = dict(original)
        result["devices"].append(device)
        if "derivations" in original:
            derived = compact_derivations(original["derivations"])
            device["derivations"] = derived
            limits["derived_features_omitted"] += derived.get("preview_features_omitted", 0)
            for feature in derived["features"]:
                for key in ("rows", "candidates", "addresses"):
                    omitted = feature.get("preview_" + key + "_omitted", 0)
                    if omitted:
                        limits["derived_lists_trimmed"] += 1
                        limits["derived_rows_omitted"] += omitted
        facts = original.get("facts")
        if isinstance(facts, dict):
            device["facts"] = dict(facts)
            for name, value in facts.items():
                if name == "vrf_route_plan":
                    device["facts"][name] = compact_plan(value)
                if isinstance(value, dict) and isinstance(value.get("rows"), list) and len(value["rows"]) > 100:
                    table = dict(value)
                    omitted = len(value["rows"]) - 100
                    table["rows"] = value["rows"][:100]
                    table["ui_rows_total"] = len(value["rows"])
                    table["ui_rows_omitted"] = omitted
                    table["ui_notice"] = "Fact rows limited to 100 in this HTML preview; full report.json retains every row."
                    device["facts"][name] = table
                    limits["fact_tables_trimmed"] += 1
                    limits["fact_rows_omitted"] += omitted
        commands = original.get("commands", [])
        if isinstance(commands, list):
            device["commands"] = []
            for original_command in commands:
                if not isinstance(original_command, dict):
                    device["commands"].append(original_command)
                    continue
                command = dict(original_command)
                if command.get("phase") == "planning" and "planning" in command:
                    command["planning"] = compact_plan(command["planning"])
                device["commands"].append(command)
                original_attempts = original_command.get("attempts", [])
                if not isinstance(original_attempts, list):
                    continue
                command["attempts"] = []
                for original_attempt in original_attempts:
                    if not isinstance(original_attempt, dict):
                        command["attempts"].append(original_attempt)
                        continue
                    attempt = dict(original_attempt)
                    command["attempts"].append(attempt)
                    raw = attempt.get("raw_b64", "")
                    text = attempt.get("text", "")
                    weight = sum(len(value.encode("utf-8")) for value in (raw, text) if isinstance(value, str))
                    if weight:
                        candidates.append((weight, attempt))
    # A single serialization measures the already-trimmed preview. Subsequent
    # removals use exact per-attempt deltas, then one final size verification.
    def serialized_bytes(value):
        return len(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8"))
    total = serialized_bytes(result)
    budget = max(0, MAX_REPORT_BYTES - 4096)
    if total > budget:
        for weight, attempt in sorted(candidates, key=lambda item: item[0], reverse=True):
            old_size = serialized_bytes(attempt)
            replacement = dict(attempt)
            replacement["raw_b64"] = ""
            replacement["text"] = "[Inline output omitted from this HTML preview. Read raw_path or the complete report.json.]"
            replacement["inline_omitted"] = True
            replacement["ui_payload_omitted"] = True
            new_size = serialized_bytes(replacement)
            if new_size >= old_size:
                continue
            attempt.update(replacement)
            total += new_size - old_size
            limits["inline_attempts_omitted"] += 1
            limits["inline_payload_bytes_omitted"] += weight
            if total <= budget:
                break
    limits["active"] = bool(len(devices) > 512 or len(events) > 5000 or limits["fact_tables_trimmed"] or limits["planning_lists_trimmed"] or limits["derived_lists_trimmed"] or limits["derived_features_omitted"] or limits["inline_attempts_omitted"] or limits["topology_entries_omitted"])
    if serialized_bytes(result) > MAX_REPORT_BYTES:
        raise ValueError("report exceeds inspector limit after preview compaction; full report remains available")
    return result


def build_html(report: dict) -> str:
    """Return a self-contained inspection page for a JSON-compatible report.

    Reject an oversized report instead of silently dropping evidence. This limit
    bounds the complete serialized input, including base64 channel byte records.
    The UI independently limits individual text previews, with raw downloads
    retaining the complete channel record.
    """
    if not isinstance(report, dict):
        raise TypeError("report must be a dictionary")
    encoded = json.dumps(_browser_numbers(report), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > MAX_REPORT_BYTES:
        raise ValueError(f"report exceeds {MAX_REPORT_BYTES} byte inspector limit")
    safe_json = (encoded.replace("&", "\\u0026").replace("<", "\\u003c")
                 .replace(">", "\\u003e").replace("\u2028", "\\u2028")
                 .replace("\u2029", "\\u2029"))
    return _PAGE.replace("__ATLAS_REPORT_JSON__", safe_json)


def write_inspector(output: Path, report: dict) -> Path:
    """Atomically write ``output/index.html`` and return its absolute path."""
    html = build_html(compact_report(report))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    destination = output / "index.html"
    fd, temporary = tempfile.mkstemp(prefix=".inspector-", suffix=".tmp", dir=output)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(html)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return destination.resolve()


_PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<title>Atlas Collection Engine · Evidence Inspector</title>
<style>
:root{--ink:#142b35;--muted:#63747b;--paper:#f4f3ee;--card:#fffefa;--line:#dce1dc;--nav:#102d36;--nav2:#193e46;--teal:#147668;--teal-soft:#e5f2e9;--amber:#97620b;--amber-soft:#fff0d1;--red:#a33b38;--red-soft:#fbe7e2;--blue:#3e648c;--blue-soft:#e6eef7;--code:#10262f;--white:#f5f5ee;--radius:14px;--shadow:0 6px 24px #183c4810}
*{box-sizing:border-box}html{font-family:Inter,Segoe UI,system-ui,-apple-system,BlinkMacSystemFont,sans-serif;background:var(--paper);color:var(--ink);font-size:14px}body{margin:0}button,input,select{font:inherit}button{cursor:pointer}a{color:inherit}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #e7ae45;outline-offset:3px}button:disabled{opacity:.5;cursor:not-allowed}.skip{position:fixed;top:-70px;left:12px;padding:12px;background:#fff;z-index:50}.skip:focus{top:12px}.app{display:grid;grid-template-columns:216px minmax(0,1fr);min-height:100vh}.sidebar{background:var(--nav);color:#d5e3df;padding:26px 20px;display:flex;flex-direction:column;gap:30px;position:sticky;top:0;height:100vh}.brand{display:flex;align-items:center;gap:12px;color:#fff}.brandmark{display:grid;place-items:center;background:#e4bd6a;color:var(--nav);width:35px;height:35px;border-radius:10px;font-weight:850;font-size:21px}.brandname{font-weight:760;letter-spacing:.05em;font-size:17px}.brandsub{font-size:10px;color:#a9c2bc;margin-top:3px;letter-spacing:.1em;text-transform:uppercase}.eyebrow{font-size:10px;text-transform:uppercase;letter-spacing:.15em;font-weight:750;color:var(--muted)}.sidebar .eyebrow{color:#7fa39c}.nav{display:grid;gap:6px}.nav button{border:0;border-radius:9px;padding:12px 13px;background:transparent;color:#bbd1cb;text-align:left;display:flex;align-items:center;gap:11px;font-size:13px;font-weight:600}.nav button[aria-pressed=true]{color:#fff;background:var(--nav2);box-shadow:inset 3px 0 #e4bd6a}.nav button:hover{background:#21434a}.nav svg{width:17px;height:17px;flex:none}.nav-note{border-top:1px solid #345159;padding-top:20px;font-size:12px;line-height:1.6;color:#93b1aa;margin-top:auto}.offline{display:flex;align-items:center;gap:8px;font-weight:650;color:#cce8d8;margin-bottom:8px}.dot{width:6px;height:6px;background:#84c6a3;border-radius:50%;display:inline-block}.nav-foot{font-size:10px;letter-spacing:.04em;color:#789a92;margin-top:14px}.workspace{min-width:0}.topbar{min-height:74px;border-bottom:1px solid var(--line);padding:18px 34px;background:var(--card);display:flex;align-items:center;justify-content:space-between;gap:15px}.breadcrumb{font-size:12px;color:var(--muted)}.breadcrumb b{font-weight:650;color:var(--ink)}.slash{padding:0 9px;color:#a0ada8}.mode{font-size:11px;background:var(--nav);color:#d9e9e3;border-radius:20px;padding:8px 12px;letter-spacing:.02em}.content{padding:29px 34px 40px;max-width:1800px;margin:auto}.page-title{display:flex;align-items:flex-start;justify-content:space-between;gap:25px;margin-bottom:20px}h1{font-size:29px;letter-spacing:-.035em;line-height:1.15;margin:8px 0 9px}h2,h3,p{margin:0}h2{font-size:17px;letter-spacing:-.02em}h3{font-size:13px}.subtitle{font-size:12px;color:var(--muted);line-height:1.65;max-width:750px}.snapshot-info{text-align:right;flex:none;max-width:40%;padding-top:5px}.snapshot-id{font-family:Consolas,ui-monospace,monospace;font-size:11px;color:var(--muted);margin-top:9px;overflow-wrap:anywhere}.badge{display:inline-flex;align-items:center;gap:6px;padding:5px 8px;border-radius:6px;font-size:10px;font-weight:750;line-height:1.1;white-space:nowrap}.badge::before{content:'';width:5px;height:5px;display:inline-block;border-radius:50%;background:currentColor}.good{color:var(--teal);background:var(--teal-soft)}.warn{color:var(--amber);background:var(--amber-soft)}.bad{color:var(--red);background:var(--red-soft)}.info{color:var(--blue);background:var(--blue-soft)}.neutral{color:#66737b;background:#edf0ec}.provenance{padding:12px 15px;border:1px solid #d5e2db;border-radius:9px;background:#eaf1e9;display:flex;gap:10px;font-size:12px;color:#415f54;line-height:1.5;margin-bottom:22px}.provenance strong{color:#2b5142;white-space:nowrap}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px;margin-bottom:24px}.metric{border:1px solid var(--line);background:var(--card);border-radius:var(--radius);padding:17px 19px;box-shadow:var(--shadow)}.metric-label{font-size:11px;font-weight:600;color:var(--muted);display:flex;justify-content:space-between;gap:8px}.metric-value{font-size:31px;font-weight:730;letter-spacing:-.04em;margin:9px 0 4px;line-height:1.1}.metric-foot{font-size:10px;color:var(--muted)}.metric.attention .metric-value{color:var(--amber)}.metric.complete .metric-value{color:var(--teal)}.panel{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);min-width:0}.panel-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:19px 20px;border-bottom:1px solid var(--line)}.panel-caption{font-size:11px;color:var(--muted);margin-top:5px;line-height:1.5}.collection-layout{display:grid;grid-template-columns:255px minmax(0,1fr);gap:18px;align-items:start}.fleet-panel{overflow:hidden}.fleet-heading{padding:18px 17px 13px;display:flex;align-items:center;justify-content:space-between}.count-pill{font-size:11px;background:#e9ede7;border-radius:12px;padding:4px 8px;min-width:24px;text-align:center}.search-wrap{padding:0 13px 12px}.search{border:1px solid #d2dcd5;border-radius:8px;width:100%;padding:10px 11px;background:#fffefa;color:var(--ink);font-size:12px}.filters{display:flex;gap:5px;padding:0 13px 12px;flex-wrap:wrap}.filter{background:transparent;border:1px solid var(--line);border-radius:6px;padding:5px 7px;font-size:10px;color:var(--muted)}.filter[aria-pressed=true]{background:var(--nav);border-color:var(--nav);color:#fff}.device-list{border-top:1px solid var(--line);max-height:700px;overflow-y:auto;padding:5px}.device-row{border:0;border-bottom:1px solid #e8ece5;width:100%;background:transparent;border-radius:8px;text-align:left;padding:13px 11px;color:var(--ink);display:block}.device-row:last-child{border-bottom:0}.device-row:hover{background:#f0f3ed}.device-row[aria-pressed=true]{background:#e9f0e8;box-shadow:inset 3px 0 var(--teal)}.device-first{display:flex;align-items:center;justify-content:space-between;gap:5px}.device-address{font-family:Consolas,ui-monospace,monospace;font-size:12px;font-weight:750;overflow-wrap:anywhere}.device-row .badge{font-size:9px;padding:4px 5px}.device-sub{font-size:10px;color:var(--muted);margin-top:7px;line-height:1.5}.empty{padding:30px 20px;color:var(--muted);font-size:12px;line-height:1.65;text-align:center}.detail{display:grid;gap:18px;min-width:0}.identity{padding:21px}.identity-head{display:flex;justify-content:space-between;gap:15px;align-items:flex-start}.identity h2{font-size:21px;font-family:Consolas,ui-monospace,monospace;overflow-wrap:anywhere}.identity-sub{color:var(--muted);font-size:11px;margin-top:7px}.identity-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:15px;border-top:1px solid var(--line);margin-top:20px;padding-top:16px}.field-label{font-size:9px;font-weight:700;color:var(--muted);letter-spacing:.08em;text-transform:uppercase}.field-value{font-size:12px;font-weight:600;margin-top:6px;overflow-wrap:anywhere;line-height:1.5}.small-note{margin-top:16px;font-size:11px;line-height:1.65;color:var(--muted)}.attention-box{margin-top:15px;padding:12px 13px;background:var(--amber-soft);border:1px solid #ead6aa;border-radius:8px;font-size:11px;color:#745118;line-height:1.65}.attention-box.bad{background:var(--red-soft);border-color:#ecc5bc;color:#8f3931}.command-panel{overflow:hidden}.command-layout{display:grid;grid-template-columns:206px minmax(0,1fr);min-height:350px}.command-list{padding:9px;border-right:1px solid var(--line);background:#f8f8f3;max-height:570px;overflow-y:auto}.command-item{display:block;width:100%;padding:10px;border:1px solid transparent;border-radius:8px;background:transparent;text-align:left;color:var(--ink);margin-bottom:4px}.command-item:hover{background:#edf1e9}.command-item[aria-pressed=true]{background:#fffefa;border-color:#cddbd0;box-shadow:0 2px 7px #163a4710}.command-key{font-size:11px;font-weight:700;line-height:1.5;overflow-wrap:anywhere}.command-count{font-size:9px;color:var(--muted);margin-top:5px;display:flex;align-items:center;gap:7px}.command-count .badge{font-size:9px;padding:3px 5px}.command-detail{padding:18px;min-width:0}.command-top{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:12px}.command-title{font-family:Consolas,ui-monospace,monospace;font-size:12px;font-weight:650;overflow-wrap:anywhere;line-height:1.6}.attempt-select{padding:7px 9px;border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:6px;font-size:10px;max-width:100%}.evidence-meta{display:flex;flex-wrap:wrap;gap:10px;font-size:10px;color:var(--muted);margin-bottom:12px}.evidence-meta span+span{padding-left:10px;border-left:1px solid var(--line)}.code-toolbar{display:flex;align-items:center;justify-content:space-between;gap:8px;background:#193741;color:#e4eee8;border-radius:9px 9px 0 0;padding:9px}.view-tabs{display:flex;gap:4px}.view-tab{border:0;background:transparent;color:#8fb0a8;font-size:10px;border-radius:5px;padding:6px 9px}.view-tab[aria-pressed=true]{background:#31545a;color:#fff}.download{background:transparent;color:#d7e7df;border:1px solid #52716e;padding:6px 8px;font-size:10px;border-radius:5px}.code-output{margin:0;background:var(--code);color:#cfe6d6;border-radius:0 0 9px 9px;padding:17px;min-height:210px;max-height:370px;overflow:auto;font-family:Consolas,ui-monospace,monospace;font-size:11px;line-height:1.75;white-space:pre-wrap;overflow-wrap:anywhere;tab-size:4}.hash{font-family:Consolas,ui-monospace,monospace;font-size:9px;color:var(--muted);overflow-wrap:anywhere;margin-top:11px;line-height:1.6}.preview-note{font-size:10px;color:var(--amber);margin-top:8px;line-height:1.5}.facts-panel{overflow:hidden}.facts-grid{display:grid;grid-template-columns:1fr 1fr;gap:0}.facts-column{padding:17px 20px;min-width:0}.facts-column+.facts-column{border-left:1px solid var(--line)}.json-output{font-family:Consolas,ui-monospace,monospace;font-size:10px;line-height:1.65;white-space:pre-wrap;word-break:break-word;margin:12px 0 0;max-height:240px;overflow:auto;color:#45635a}.event-panel{overflow:hidden}.event-controls{display:flex;align-items:center;gap:10px}.event-controls .search{max-width:240px}.timeline{padding:9px 20px 15px;max-height:520px;overflow:auto}.event{display:grid;grid-template-columns:28px minmax(0,1fr) 140px;gap:10px;padding:12px 0;border-bottom:1px solid #e6ebe3;font-size:11px}.event:last-child{border-bottom:0}.event-seq{font-family:Consolas,ui-monospace,monospace;font-size:9px;background:#edf0e9;border-radius:5px;align-self:start;text-align:center;padding:5px 2px;color:var(--muted)}.event-kind{font-size:11px;font-weight:700}.event-detail{font-size:10px;color:var(--muted);line-height:1.6;margin-top:5px;overflow-wrap:anywhere;white-space:pre-wrap}.event-address{font-family:Consolas,ui-monospace,monospace;font-size:10px;color:var(--teal);margin-left:8px}.event-time{text-align:right;color:var(--muted);font-size:9px;line-height:1.5;overflow-wrap:anywhere}.page-foot{color:#849087;font-size:10px;margin-top:25px;display:flex;justify-content:space-between;gap:15px;line-height:1.6}.notice{background:var(--amber-soft);border:1px solid #e6d2a7;color:#714e13;border-radius:8px;padding:13px;margin-bottom:20px;font-size:12px;line-height:1.6}.hidden{display:none!important}.screen-reader{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(min-width:1500px){.collection-layout{grid-template-columns:290px minmax(0,1fr)}.command-layout{grid-template-columns:230px minmax(0,1fr)}.content{padding:34px 42px}.topbar{padding-left:42px;padding-right:42px}}
@media(max-width:1150px){.app{grid-template-columns:175px minmax(0,1fr)}.sidebar{padding:24px 13px}.topbar{padding:18px 22px}.content{padding:25px 22px}.collection-layout{grid-template-columns:222px minmax(0,1fr)}.command-layout{grid-template-columns:1fr}.command-list{border-right:0;border-bottom:1px solid var(--line);display:flex;gap:6px;overflow-x:auto;max-height:140px}.command-item{min-width:135px;width:auto;margin:0}.identity-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.metric{padding:14px}.metric-value{font-size:28px}.facts-grid{grid-template-columns:1fr}.facts-column+.facts-column{border-left:0;border-top:1px solid var(--line)}}
@media(max-width:850px){.app{grid-template-columns:1fr}.sidebar{height:auto;position:static;display:grid;grid-template-columns:1fr auto;align-items:center;padding:14px 20px;gap:15px}.nav{display:flex;gap:6px}.nav button{padding:9px}.nav button span{display:none}.nav-note,.sidebar>.eyebrow{display:none}.brandsub{font-size:9px}.topbar{min-height:55px;padding:13px 20px}.content{padding:23px 20px}.collection-layout{grid-template-columns:210px minmax(0,1fr)}.metrics{gap:9px}.metric-label{font-size:10px}.metric-foot{font-size:9px}.metric-value{font-size:25px}.metric{padding:13px}.identity{padding:17px}.identity h2{font-size:17px}.panel-head{padding:16px}.command-detail{padding:13px}.snapshot-info{max-width:40%}h1{font-size:25px}}
@media(max-width:620px){.content{padding:21px 13px}.topbar{padding:12px 14px}.mode{font-size:9px;padding:6px 9px}.breadcrumb{font-size:10px}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.metric-value{font-size:28px}.page-title{gap:12px}.snapshot-info{max-width:35%}.snapshot-id{font-size:9px}.page-title .subtitle{font-size:11px}h1{font-size:24px}.provenance{display:block;padding:11px 13px;font-size:11px}.provenance strong{display:block;margin-bottom:3px}.collection-layout{grid-template-columns:1fr}.fleet-heading{padding-bottom:10px}.device-list{display:flex;max-height:150px;overflow:auto;gap:6px}.device-row{min-width:210px;max-width:240px;border:1px solid var(--line);flex:0 0 auto}.filters{padding-bottom:9px}.search-wrap{padding-bottom:9px}.identity-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.command-list{max-height:110px}.event{grid-template-columns:25px minmax(0,1fr)}.event-time{grid-column:2;text-align:left}.event-controls .search{width:140px}.page-foot{display:block}.page-foot span{display:block}.code-output{font-size:10px}.identity-head{gap:8px}}
@media(prefers-reduced-motion:no-preference){.device-row,.command-item,.nav button{transition:background .15s ease,box-shadow .15s ease}.panel{animation:appear .25s ease-out}@keyframes appear{from{opacity:.55;transform:translateY(3px)}to{opacity:1;transform:translateY(0)}}}
@media print{.sidebar,.topbar,.search-wrap,.filters,.download,.nav{display:none}.app{display:block}.content{padding:0}.collection-layout{grid-template-columns:220px 1fr}.panel{box-shadow:none}.device-list,.code-output,.timeline{max-height:none}.code-output{background:#f0f1ed;color:#142b35}.page-foot{margin-top:15px}}
.observation-scroll{overflow-x:auto;padding:0 20px 16px}.observation-table{width:100%;border-collapse:collapse;text-align:left;font-size:12px;line-height:1.55}.observation-table th{color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.06em;white-space:nowrap}.observation-table th,.observation-table td{padding:10px 14px 10px 0;border-bottom:1px solid var(--line);vertical-align:top}.observation-table td{min-width:85px;max-width:250px;overflow-wrap:anywhere}.observation-table td:first-child{font-weight:700;white-space:nowrap}.observation-note{padding:0 20px 14px;color:var(--muted);font-size:11px;line-height:1.6}.observation-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
</style>
</head>
<body>
<a class="skip" href="#main">Skip to collection evidence</a>
<div class="app">
<aside class="sidebar" aria-label="Application navigation">
 <div class="brand"><div class="brandmark" aria-hidden="true">A</div><div><div class="brandname">ATLAS</div><div class="brandsub">Collection engine</div></div></div>
 <div class="eyebrow">Inspection workspace</div>
 <nav class="nav" aria-label="Views">
  <button type="button" data-route="collection" aria-pressed="true" aria-label="Collection overview"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg><span>Collection</span></button>
  <button type="button" data-route="evidence" aria-pressed="false" aria-label="Command evidence"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M8 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V9l-6-6H8Z"/><path d="M14 3v7h7M7 14h10M7 17h7"/></svg><span>Evidence</span></button>
  <button type="button" data-route="topology" aria-pressed="false" aria-label="Neighbor relationships"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="5" cy="6" r="3"/><circle cx="19" cy="6" r="3"/><circle cx="12" cy="19" r="3"/><path d="M8 6h8M6.5 8.5l4 8M17.5 8.5l-4 8"/></svg><span>Relationships</span></button>
  <button type="button" data-route="events" aria-pressed="false" aria-label="Event trace"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M5 3v18M10 6h10M10 12h7M10 18h10"/><circle cx="5" cy="6" r="2" fill="currentColor"/><circle cx="5" cy="12" r="2" fill="currentColor"/><circle cx="5" cy="18" r="2" fill="currentColor"/></svg><span>Event trace</span></button>
 </nav>
 <div class="nav-note"><div class="offline"><span class="dot" aria-hidden="true"></span>Offline inspector</div>One saved snapshot.<br>Every command has a trace.<br>No external requests.<div class="nav-foot">EVIDENCE BEFORE ASSUMPTIONS</div></div>
</aside>
<div class="workspace">
 <header class="topbar"><div class="breadcrumb">Workspace<span class="slash">/</span><b id="breadcrumb-view">Collection</b></div><span class="mode" id="mode-badge">Saved evidence</span></header>
 <main id="main" class="content" tabindex="-1">
  <div class="page-title"><div><div class="eyebrow">Snapshot inspection</div><h1 id="page-heading">Collection, in focus.</h1><p class="subtitle" id="page-subtitle">Follow a device from identification to command output. Inspect every recorded attempt and its evidence.</p></div><div class="snapshot-info"><span id="snapshot-status"></span><div class="snapshot-id" id="snapshot-id"></div><div class="snapshot-id" id="snapshot-date"></div></div></div>
  <div class="provenance" id="provenance"><strong id="provenance-title"></strong><span id="provenance-text"></span></div>
  <div id="preview-limits" class="notice hidden" role="note"></div>
  <noscript><div class="notice">Enable JavaScript to inspect this saved report. This page works offline and makes no network requests.</div></noscript>
  <div id="status-message" class="screen-reader" aria-live="polite" role="status"></div>
  <section class="metrics" aria-label="Snapshot totals">
   <div class="metric"><div class="metric-label">Devices in snapshot<span aria-hidden="true">◈</span></div><div class="metric-value" id="metric-devices">—</div><div class="metric-foot" id="metric-devices-note"></div></div>
   <div class="metric complete"><div class="metric-label">Complete<span aria-hidden="true">✓</span></div><div class="metric-value" id="metric-complete">—</div><div class="metric-foot" id="metric-complete-note"></div></div>
   <div class="metric attention"><div class="metric-label">Needs attention<span aria-hidden="true">!</span></div><div class="metric-value" id="metric-attention">—</div><div class="metric-foot" id="metric-attention-note"></div></div>
   <div class="metric"><div class="metric-label">Captured channel bytes<span aria-hidden="true">↳</span></div><div class="metric-value" id="metric-bytes">—</div><div class="metric-foot" id="metric-bytes-note"></div></div>
  </section>
  <section id="collection-view" class="collection-layout" aria-label="Devices and command evidence">
   <div class="panel fleet-panel"><div class="fleet-heading"><h2>Devices</h2><span class="count-pill" id="device-count"></span></div><div class="search-wrap"><label for="device-search" class="screen-reader">Search devices by address, vendor, operating system, or model</label><input type="search" class="search" id="device-search" placeholder="Search devices…" autocomplete="off"></div><div class="filters" aria-label="Filter devices"><button type="button" class="filter" data-filter="all" aria-pressed="true">All</button><button type="button" class="filter" data-filter="attention" aria-pressed="false">Needs attention</button><button type="button" class="filter" data-filter="complete" aria-pressed="false">Complete</button></div><div class="device-list" id="device-list" aria-label="Choose a device"></div></div>
   <div class="detail" id="device-detail"></div>
  </section>
  <section id="topology-view" class="detail hidden" aria-label="Recorded neighbor relationships"></section>
  <section id="events-view" class="panel event-panel hidden" aria-label="Snapshot event trace"><div class="panel-head"><div><h2>Event trace</h2><p class="panel-caption">Recorded order, preserved from the collection engine.</p></div><div class="event-controls"><label for="event-search" class="screen-reader">Filter events by kind, address, or detail</label><input type="search" class="search" id="event-search" placeholder="Filter events…" autocomplete="off"><span class="count-pill" id="event-count"></span></div></div><div class="timeline" id="event-list"></div></section>
  <footer class="page-foot"><span>Atlas Collection Engine · Independent implementation · Offline evidence viewer</span><span>Channel bytes preserve the SSH application stream, not a packet capture.</span></footer>
 </main>
</div>
</div>
<script id="atlas-report" type="application/json">__ATLAS_REPORT_JSON__</script>
<script>
'use strict';
(() => {
 const report = JSON.parse(document.getElementById('atlas-report').textContent);
 const asArray = value => Array.isArray(value) ? value : [];
 const object = value => value && typeof value === 'object' && !Array.isArray(value) ? value : {};
 const str = value => value === null || value === undefined ? '' : String(value);
 const data = object(report), snapshot = object(data.snapshot), devices = asArray(data.devices), events = asArray(data.events);
 const $ = id => document.getElementById(id);
 const el = (tag, cls, text) => { const n=document.createElement(tag); if(cls)n.className=cls; if(text!==undefined)n.textContent=str(text); return n; };
 const button = (cls,text,handler) => { const b=el('button',cls,text); b.type='button'; b.addEventListener('click',handler); return b; };
 const number = value => typeof value==='number' && Number.isFinite(value) ? value : 0;
 const pretty = value => { try { return JSON.stringify(value === undefined ? null : value,null,2); } catch (_) { return 'Unavailable'; } };
 const good = new Set(['complete','completed','success','ok']);
 const warn = new Set(['partial','partial_parse','parse_unknown','preparation_unexpected_output','unsupported','skipped','expired','timeout','cancelled','canceled','retry','rejected','blocked']);
 const bad = new Set(['failed','error','denied','authentication_failed','host_key_rejected','command_context_mismatch']);
 const statusClass = value => good.has(str(value).toLowerCase())?'good':warn.has(str(value).toLowerCase())?'warn':bad.has(str(value).toLowerCase())?'bad':['queued','leased','running'].includes(str(value).toLowerCase())?'info':'neutral';
 const badge = value => el('span','badge '+statusClass(value),str(value||'unknown').replaceAll('_',' '));
 const stateOf = device => str(object(device).state || object(device).outcome || 'unknown').toLowerCase();
 const attention = device => !good.has(stateOf(device)) && !['queued','leased','running'].includes(stateOf(device));
 const shortDate = value => { if(value===null||value===undefined||value==='')return 'Time not recorded';const d = new Date(typeof value==='number'?value*1000:value); return Number.isNaN(d.getTime()) ? str(value||'Time not recorded') : d.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'medium'}); };
 const size = value => { const n=number(value); return n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KB':(n/1048576).toFixed(1)+' MB'; };
 const previewLimit = 180000;
 let selected=devices.length?0:-1,commandSelected=0,attemptSelected=-1,displayMode='decoded',filter='all',route='collection';
 let currentRaw=null,currentCommand='',sourceFocus=null;
 const announce = text => {$('status-message').textContent=text;};
 $('snapshot-status').append(badge(snapshot.status));
 $('snapshot-id').textContent=str(snapshot.id||'Snapshot identifier not recorded');
 $('snapshot-date').textContent=shortDate(snapshot.started_at);
 const mode=str(data.mode||'saved').toLowerCase();
 const isReplay=mode.includes('replay')||mode.includes('synthetic')||mode.includes('demo');
 const isLive=mode==='live'||mode==='ssh';
 $('mode-badge').textContent=isReplay?'Synthetic replay · offline':isLive?'Saved SSH collection':'Saved collection evidence';
 $('provenance-title').textContent=isReplay?'Synthetic replay evidence.':isLive?'Recorded SSH collection.':'Saved evidence.';
 $('provenance-text').textContent=isReplay?'This snapshot uses controlled fixtures. Device identities and outputs are examples, not observations from your production network.':isLive?'This inspector reads the recorded snapshot only. It does not connect to devices or start another collection.':'Provenance depends on the report producer. This inspector does not infer live collection from saved data.';
 const limits=object(data.ui_limits),limitMessages=[];
 if(number(limits.devices_total)>number(limits.devices_shown))limitMessages.push('Showing '+limits.devices_shown+' of '+limits.devices_total+' device records.');
 if(number(limits.events_total)>number(limits.events_shown))limitMessages.push('Showing '+limits.events_shown+' of '+limits.events_total+' events.');
 if(number(limits.fact_rows_omitted))limitMessages.push(limits.fact_rows_omitted+' fact rows omitted from '+limits.fact_tables_trimmed+' tables (100 rows per table).');
 if(number(limits.planning_entries_omitted))limitMessages.push(limits.planning_entries_omitted+' candidate entries omitted across '+limits.planning_lists_trimmed+' planning-list copies (100 entries per list).');
 if(number(limits.derived_rows_omitted))limitMessages.push(limits.derived_rows_omitted+' derived rows or candidates omitted across '+limits.derived_lists_trimmed+' lists (100 entries per list).');
 if(number(limits.derived_features_omitted))limitMessages.push(limits.derived_features_omitted+' derived features omitted (8 features per device).');
 if(number(limits.topology_entries_omitted))limitMessages.push(limits.topology_entries_omitted+' relationship entries omitted (100 entries per list).');
 if(number(limits.inline_attempts_omitted))limitMessages.push('Inline output omitted from '+limits.inline_attempts_omitted+' attempts to keep this page within its size limit.');
 if(number(data.omitted_inline_bytes))limitMessages.push('Some raw/text payloads were omitted by the report export budget.');
 if(limitMessages.length){$('preview-limits').classList.remove('hidden');$('preview-limits').textContent='Bounded preview. '+limitMessages.join(' ')+' Metrics describe the displayed device subset. The complete report.json and artifact files retain the original evidence.';}
 const complete=devices.filter(d=>good.has(stateOf(d))).length,needs=devices.filter(attention).length;
 let bytes=0,attempts=0,commands=0;
 for(const d of devices) for(const c of asArray(object(d).commands)) { commands++; for(const a of asArray(object(c).attempts)){ attempts++; bytes+=number(object(a).bytes); } }
 const counts=object(snapshot.counts);
 $('metric-devices').textContent=devices.length.toLocaleString();
 $('metric-devices-note').textContent=number(counts.queued)+' queued · '+number(counts.leased)+' leased';
 $('metric-complete').textContent=complete.toLocaleString();
 $('metric-complete-note').textContent=devices.length?Math.round(complete/devices.length*100)+'% of saved device records':'No device records';
 $('metric-attention').textContent=needs.toLocaleString();
 const partial=devices.filter(d=>stateOf(d)==='partial').length,unsupported=devices.filter(d=>stateOf(d)==='unsupported').length;
 $('metric-attention-note').textContent=partial+' partial · '+unsupported+' unsupported';
 $('metric-bytes').textContent=size(bytes);
 $('metric-bytes-note').textContent=commands+' commands · '+attempts+' recorded attempts';
 function listDevices(){
  const list=$('device-list'); list.replaceChildren();
  const q=$('device-search').value.toLowerCase().trim(); let shown=0;
  devices.forEach((value,i)=>{const d=object(value),f=object(d.fingerprint); const hay=[d.address,f.vendor,f.os,f.version,f.model,d.state].map(str).join(' ').toLowerCase();
   if(q&&!hay.includes(q))return; if(filter==='attention'&&!attention(d))return;if(filter==='complete'&&!good.has(stateOf(d)))return;
   shown++;const b=button('device-row','',()=>{selected=i;commandSelected=0;attemptSelected=-1;sourceFocus=null;listDevices();showDevice();announce('Selected device '+str(d.address));});b.setAttribute('aria-pressed',String(selected===i));b.setAttribute('aria-label',str(d.address)+' — '+stateOf(d));
   const first=el('div','device-first');first.append(el('span','device-address',d.address||'Address unavailable'),badge(stateOf(d)));b.append(first,el('div','device-sub',[f.vendor,f.os].filter(Boolean).join(' · ')||'Identity not established'));list.append(b);
  });
  $('device-count').textContent=shown+' / '+devices.length;
  if(!shown)list.append(el('div','empty',devices.length?'No devices match these filters.':'This snapshot contains no device records.'));
 }
 function field(label,value){const n=el('div');n.append(el('div','field-label',label),el('div','field-value',value||'Not established'));return n;}
 // Observation display helpers keep missing and incomplete values explicit.
 function observedVlan(value,raw){return Number.isInteger(value)&&value>=1&&value<=4094?str(value):str(raw).trim()?str(raw)+' (no VLAN ID)':'Not observed';}
 function observedLines(value){const span=object(value);return Number.isInteger(span.start_line)&&Number.isInteger(span.end_line)?str(span.start_line)+'–'+str(span.end_line):'Not recorded';}
 function allowedVlans(value){const v=object(value);if(v.state==='unobserved')return 'Not observed';if(v.complete!==true)return 'Unknown / incomplete';if(v.state==='all')return 'All VLANs (1–4094)';if(!Array.isArray(v.ids))return 'Unknown / incomplete';if(v.state==='none'&&v.ids.length===0)return 'None (explicit)';if(v.state==='explicit'&&v.ids.length){const preview=v.ids.slice(0,24).map(str).join(', ');return preview+(v.ids.length>24?' … ('+v.ids.length+' VLANs)':'');}return 'Unknown / incomplete';}
 function switchportCells(value){const r=object(value),raw=str(r.operational_mode_raw),mode=str(r.operational_mode);return [r.interface||'Not recorded',mode?(raw&&raw!==mode?mode+' · '+raw:mode):'Not observed',r.encapsulation?str(r.encapsulation)+' ('+str(r.encapsulation_source||'source unknown')+')':'Not observed',observedVlan(r.access_vlan,r.access_vlan_raw),observedVlan(r.native_vlan,r.native_vlan_raw),observedVlan(r.voice_vlan,r.voice_vlan_raw),allowedVlans(r.trunk_allowed_vlans),asArray(r.conflicting_fields).length?'Conflict: '+r.conflicting_fields.map(str).join(', '):'No recorded conflict',observedLines(r.source_span)];}
 function vlanCells(value){const r=object(value);return [observedVlan(r.vlan_id),r.name===null||r.name===undefined?'Not observed':str(r.name),r.status||'Not observed',r.status_normalized||'Unknown',observedLines(r.source_span)];}
 function observedScalar(value){return value===null||value===undefined||value===''?'Not observed':str(value);}
 function interfaceCounters(value){const r=object(value),c=object(r.counters),entries=Object.entries(c),parts=entries.slice(0,16).map(([key,v])=>key.replaceAll('_',' ')+': '+observedScalar(v));if(entries.length>16)parts.push(str(entries.length-16)+' additional counters in the full report');for(const key of ['input_drops','output_drops']){const drop=object(r[key]);if(Object.keys(drop).length)parts.push(key.replaceAll('_',' ')+': '+observedScalar(drop.value)+' · unit: '+str(drop.unit||'unknown'));}return parts.length?parts.join('\n'):'Not observed';}
 function interfaceQuality(value){const r=object(value),parts=[];if(asArray(r.conflicting_fields).length)parts.push('Field conflict: '+r.conflicting_fields.map(str).join(', '));if(asArray(r.conflicting_counters).length)parts.push('Counter conflict: '+r.conflicting_counters.map(str).join(', '));if(r.duplicate_interface===true)parts.push('Duplicate interface record');if(r.complete===false)parts.push('Incomplete supported row');return parts.length?parts.join(' · '):'No recorded conflict';}
 function interfaceCells(value){const r=object(value),lines=object(r.source_lines),span=r.source_span||{start_line:lines.start,end_line:lines.end};return [observedScalar(r.interface),'Operational: '+observedScalar(r.oper_state)+' · Protocol: '+observedScalar(r.protocol_state)+' · Admin: '+observedScalar(r.admin_state),observedScalar(r.description),observedScalar(r.mac),observedScalar(r.mtu_bytes),observedScalar(r.bandwidth_kbps),interfaceCounters(r),interfaceQuality(r),observedLines(span)];}
 function hardwareCells(value){const r=object(value);return [observedScalar(r.name),observedScalar(r.description),observedScalar(r.product_id),observedScalar(r.version_id),observedScalar(r.serial_number),observedLines(r.source_span)];}
 function vrfPlanExplanation(value){return object(value).platform_supported===false?'Named-VRF routes are outside this platform profile. No route commands are generated for this device.':'This plan covers only the accepted inventory response. Planned commands can still fail or be skipped; inspect their recorded outcomes.';}
 function namedRouteContext(value){const r=object(value);return r.routing_table==='vrf'&&r.address_family==='ipv4'&&typeof r.vrf==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/.test(r.vrf)&&r.vrf.toLowerCase()!=='all'&&r.command==='show ip route vrf '+r.vrf;}
 function sameRouteContext(left,right){return ['address_family','routing_table','vrf','command'].every(key=>object(left)[key]===object(right)[key]);}
 function routeContext(value){const r=object(value);if(r.routing_table==='default'&&r.address_family==='ipv4'&&r.vrf===null)return 'Default · IPv4';if(namedRouteContext(r)&&object(r.context_provenance).basis==='planned_command')return 'VRF '+r.vrf+' · IPv4 · issued command';return 'Unqualified context · '+[r.routing_table,r.address_family,r.vrf].filter(v=>v!==null&&v!==undefined&&v!=='').map(str).join(' / ');}
 function routePaths(value){const hops=asArray(value);if(!hops.length)return 'No accepted path observation';const shown=hops.slice(0,8).map((value,i)=>{const h=object(value),parts=[str(i+1)+'. '+observedScalar(h.kind),'Next hop: '+observedScalar(h.address),'Interface: '+observedScalar(h.interface),'AD: '+observedScalar(h.administrative_distance)+' · Metric: '+observedScalar(h.metric)];if(h.age_raw!==null&&h.age_raw!==undefined)parts.push('Age: '+str(h.age_raw));if(h.next_hop_vrf!==null&&h.next_hop_vrf!==undefined)parts.push('Next-hop VRF: '+str(h.next_hop_vrf));if(h.duplicate_path===true)parts.push('Duplicate next-hop identity');if(h.conflicting_observation===true)parts.push('Conflicting distance / metric');return parts.join(' · ');});if(hops.length>8)shown.push(str(hops.length-8)+' additional paths in the full report');return shown.join('\n');}
 function routeQuality(value){const r=object(value),parts=[r.complete===true?'Supported row parsed':'Incomplete / unknown'];if(r.duplicate_prefix===true)parts.push('Duplicate prefix');if(r.conflicting_observation===true)parts.push('Conflicting prefix observations');if(asArray(r.next_hops).some(p=>object(p).conflicting_observation===true))parts.push('Conflicting next-hop group');return parts.join(' · ');}
 function routeCells(value){const r=object(value);return [routeContext(r),observedScalar(r.prefix),[observedScalar(r.protocol_code),r.protocol_detail,r.candidate_default===true?'candidate default':null].filter(Boolean).map(str).join(' · '),routePaths(r.next_hops),routeQuality(r),observedLines(r.source_span)];}
 function observedCollection(value){const v=object(value);if(v.state==='unobserved')return 'Not observed';if(v.complete!==true)return 'Unknown / incomplete'+(Number.isInteger(v.observed_count)?' ('+str(v.observed_count)+' token observations)':'');if(v.state==='explicit_none'&&Array.isArray(v.values)&&!v.values.length)return 'None (explicit)';if(v.state!=='observed'||!Array.isArray(v.values)||!v.values.length)return 'Unknown / incomplete';return v.values.slice(0,12).map(str).join(', ')+(v.values.length>12?' … ('+str(v.values.length)+' values; see full report)':'');}
 function vrfFamilies(value){const families=asArray(value);if(!families.length)return 'No address-family section observed';const shown=families.slice(0,8).map(value=>{const af=object(value),label=af.family==='ipv4'?'IPv4':af.family==='ipv6'?'IPv6':af.family==='unspecified'?'AF not specified':'Unknown AF';return label+' · Import: '+observedCollection(af.import_targets)+' · Export: '+observedCollection(af.export_targets);});if(families.length>8)shown.push(str(families.length-8)+' additional AF sections in the full report');return shown.join('\n');}
 function vrfCells(value){const r=object(value);return [observedScalar(r.name),observedScalar(r.vrf_id),observedScalar(r.route_distinguisher),observedCollection(r.interfaces),vrfFamilies(r.address_families),asArray(r.conflicting_fields).length?'Conflict: '+r.conflicting_fields.map(str).join(', '):'No recorded conflict',observedLines(r.source_span)];}
 function filterObservationRows(rows,cells,query){const needle=str(query).trim().toLowerCase();return asArray(rows).map(row=>cells(row)).filter(values=>!needle||values.map(str).join(' ').toLowerCase().includes(needle));}
 function commandLabel(value){const c=object(value);if(c.key==='vrf_route_plan')return 'VRF route plan';if(/^routes_vrf_[0-9]{4}$/.test(str(c.key))&&namedRouteContext(c.context))return 'Routes · VRF '+c.context.vrf;return c.key||'Unnamed command';}
 function namedRouteTables(value){const d=object(value),facts=object(d.facts),seen=new Set();return asArray(d.commands).filter(value=>{const c=object(value);if(!/^routes_vrf_[0-9]{4}$/.test(str(c.key))||seen.has(c.key)||!namedRouteContext(c.context)||!Object.prototype.hasOwnProperty.call(facts,c.key))return false;seen.add(c.key);const fact=object(facts[c.key]);return sameRouteContext(fact.context,c.context)&&object(fact.context_provenance).basis==='planned_command';});}
 function boundRouteCells(value,context){const cells=routeCells(value);if(!sameRouteContext(value,context))cells[0]='Context does not match this command';return cells;}
 function inventoryAttempt(value,source){const d=object(value),s=object(source);if(s.command_key!=='vrfs'||!Number.isInteger(s.attempt_index)||s.attempt_index<0)return null;const commands=asArray(d.commands),commandIndex=commands.findIndex(c=>object(c).key===s.command_key);if(commandIndex<0)return null;const a=object(asArray(object(commands[commandIndex]).attempts)[s.attempt_index]);if(a.key!=='vrfs'||a.ordinal!==s.attempt_index||a.command!==s.command||a.raw_path!==s.raw_path||a.sha256!==s.sha256||a.snapshot_id!==s.snapshot_id||a.address!==s.address||a.attempt!==s.device_attempt)return null;return {commandIndex,attemptIndex:s.attempt_index};}
 function planningCells(value){const r=object(value);return [observedScalar(r.name),observedScalar(r.status),observedScalar(r.reason),observedScalar(object(r.context).command),observedLines(r.source_span)];}
 function derivedAttempt(value,source){
  const d=object(value),s=object(source),commands=asArray(d.commands);
  if(typeof s.command_key!=='string'||!/^[a-z][a-z0-9_-]{0,40}$/.test(s.command_key)||!Number.isInteger(s.attempt_index)||s.attempt_index<0||s.attempt_index>7||!Number.isInteger(s.device_attempt)||s.device_attempt<1||s.device_attempt>5||!Number.isInteger(s.bytes)||s.bytes<0||typeof s.sha256!=='string'||!/^[0-9a-f]{64}$/.test(s.sha256)||typeof s.snapshot_id!=='string'||!/^[0-9a-f]{32}$/.test(s.snapshot_id)||typeof s.raw_path!=='string'||!s.raw_path||typeof s.command!=='string'||!s.command)return null;
  if(d.snapshot_id!==s.snapshot_id||d.address!==s.address||d.attempt!==s.device_attempt)return null;
  const matches=commands.map((c,i)=>[object(c),i]).filter(([c])=>c.key===s.command_key);if(matches.length!==1)return null;
  const [c,commandIndex]=matches[0],a=object(asArray(c.attempts)[s.attempt_index]);
  if(!['success','partial_parse'].includes(c.status)||a.status!=='success'||a.key!==s.command_key||a.ordinal!==s.attempt_index||a.command!==s.command||a.raw_path!==s.raw_path||a.sha256!==s.sha256||a.bytes!==s.bytes||a.snapshot_id!==s.snapshot_id||a.address!==s.address||a.attempt!==s.device_attempt||(a.requested_command!==undefined&&a.requested_command!==s.command))return null;
  return {commandIndex,attemptIndex:s.attempt_index};
 }
 function decodedSourceLines(text,rule){
  if(typeof text!=='string'||text.length>16000000||!['lf','splitlines'].includes(rule))return null;
  const lines=[],pattern=rule==='lf'?/\n/g:/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/g;let last=0,match;
  while((match=pattern.exec(text))!==null){lines.push(text.slice(last,match.index));last=pattern.lastIndex;if(lines.length>50000)return null;}
  if(rule==='lf'||last<text.length)lines.push(text.slice(last));return lines.length<=50000?lines:null;
 }
 function derivedExcerpt(attempt,source){
  const a=object(attempt),s=object(source),span=object(s.source_span);if(s.line_basis!=='decoded_command_body'||!Number.isInteger(span.start_line)||!Number.isInteger(span.end_line)||span.start_line<1||span.end_line<span.start_line||a.inline_omitted||a.ui_payload_omitted)return null;
  const lines=decodedSourceLines(a.text,s.line_rule);if(!lines||span.end_line>lines.length)return null;
  const shownEnd=Math.min(span.end_line,span.start_line+19),full=lines.slice(span.start_line-1,shownEnd).map((line,i)=>str(span.start_line+i)+'  '+line).join('\n');
  return {text:full.slice(0,20000),start:span.start_line,end:span.end_line,shownEnd,omittedLines:span.end_line-shownEnd,charactersOmitted:full.length>20000};
 }
 function derivedInterfaceCells(value){const r=object(value),base=object(r.interface_observation),enrichment=object(r.switchport),sw=object(enrichment.observation);return [observedScalar(r.interface),observedScalar(r.status),'Operational: '+observedScalar(base.oper_state)+' · Protocol: '+observedScalar(base.protocol_state)+' · Admin: '+observedScalar(base.admin_state),observedScalar(enrichment.state)+' · '+observedScalar(enrichment.reason),observedScalar(sw.operational_mode),'Access: '+observedVlan(sw.access_vlan)+' · Native: '+observedVlan(sw.native_vlan)+' · Voice: '+observedVlan(sw.voice_vlan),allowedVlans(sw.trunk_allowed_vlans),asArray(r.diagnostics).length?r.diagnostics.map(str).join(' · '):'No recorded row diagnostic'];}
 function dependencyCells(value){const d=object(value);return [observedScalar(d.requirement),observedScalar(d.key),observedScalar(d.state)+' · '+observedScalar(d.reason),'Command: '+observedScalar(d.command_status),observedScalar(d.row_count)+(d.recognized_empty===true?' · recognized empty':'')];}
 function topologyEndpoint(value){const e=object(value);return observedScalar(e.address)+' · '+observedScalar(e.interface);}
 function topologyRowCells(value){const r=object(value);return [observedScalar(r.protocol),topologyEndpoint(r.local),topologyEndpoint(r.remote),observedScalar(r.state),observedScalar(r.reason),asArray(r.advertised_addresses).slice(0,32).map(str).join(', ')||'Not observed'];}
 function topologyLinkCells(value){const r=object(value),ep=asArray(r.endpoints);return [topologyEndpoint(ep[0]),topologyEndpoint(ep[1]),observedScalar(r.evidence),observedScalar(r.direction_count),str(r.preview_observation_ids_total??asArray(r.observation_ids).length)];}
 function topologySourceTarget(values,source){const s=object(source),matches=asArray(values).map((d,i)=>[object(d),i]).filter(([d])=>d.address===s.address);if(matches.length!==1)return null;const [d,deviceIndex]=matches[0],target=derivedAttempt(d,s);return target?{deviceIndex,...target}:null;}
 function localContextText(value){const c=object(value);return c.state==='conflicting'?'Conflicting (withheld)':c.state==='observed'&&typeof c.name==='string'&&c.name?c.name:'Unknown (not default)';}
 function localAddressRecordCells(value){const r=object(value),u=object(r.unnumbered);return [observedScalar(r.interface),observedScalar(r.status),localContextText(r.routing_context),localContextText(r.tunnel_context),observedScalar(r.ip_processing),u.state==='conflicting'?'Conflicting reference (withheld)':u.state==='observed'?observedScalar(u.borrowed_address)+' · borrowed reference':'Not observed',asArray(r.diagnostics).length?r.diagnostics.map(str).join(' · '):'No recorded row diagnostic'];}
 function localAddressCells(value){const e=object(value),r=object(e.record),a=object(e.address);return [observedScalar(r.interface),localContextText(r.routing_context),observedScalar(a.address)+(Number.isInteger(a.prefix_length)?'/'+a.prefix_length:''),observedScalar(a.role),observedScalar(a.network),observedScalar(a.state)+(a.reason?' · '+str(a.reason):'')+' · record '+observedScalar(r.status),a.eligible_for_correlation===true?'Recorded as eligible':'Observation only'];}
 function localAddressPreview(value,limit=100){const rows=asArray(value),entries=[];let total=0;for(const item of rows){const record=object(item);for(const address of asArray(record.addresses)){total+=1;if(entries.length<limit)entries.push({record,address:object(address)});}}return {entries,total,omitted:Math.max(0,total-entries.length)};}
 // End observation display helpers.
 const observationFilters=new Map();
 function showSource(index,attempt,title,source=null){commandSelected=index;attemptSelected=attempt;sourceFocus=source;showDevice();$('command-evidence').scrollIntoView({block:'nearest'});announce(title);}
 function derivedSourceButton(host,d,source,label){const s=object(source),target=derivedAttempt(d,s);if(!target){host.append(el('span','small-note',label+': matching capture unavailable. '));return;}const span=object(s.source_span),suffix=Number.isInteger(span.start_line)?' · lines '+observedLines(span):'';host.append(button('filter',label+suffix,()=>showSource(target.commandIndex,target.attemptIndex,'Showing the exact '+label+' capture',s)));}
 function topologySourceButton(host,source,label){const s=object(source),target=topologySourceTarget(devices,s);if(!target){host.append(el('span','small-note',label+': capture unavailable in this preview. '));return;}host.append(button('filter',label+(s.line_basis==='not_recorded'?' · full command':''),()=>{selected=target.deviceIndex;filter='all';$('device-search').value='';for(const b of document.querySelectorAll('[data-filter]'))b.setAttribute('aria-pressed',String(b.dataset.filter==='all'));listDevices();navigate('evidence');showSource(target.commandIndex,target.attemptIndex,'Showing '+label+' relationship evidence',s);}));}
 function showTopology(){
  const host=$('topology-view'),t=object(data.topology),counts=object(t.counts);host.replaceChildren();
  const intro=el('section','panel identity');intro.append(el('h2','','Neighbor relationships'),el('p','small-note','These saved decisions match advertised addresses to collected devices and exact observed ports. Reciprocal evidence means both directions were recorded. It does not certify a physical cable, current link state or a forwarding path.'));
  if(!Object.keys(t).length||t.status==='not_recorded'){intro.append(el('div','empty','This snapshot has no saved relationship projection. No current model has been applied to its historical captures.'));host.append(intro);return;}
  const grid=el('div','identity-grid');grid.append(field('Projection status',t.status),field('Endpoint pairs',str(counts.links??0)),field('Reciprocal pairs',str(counts.reciprocal_links??0)),field('Unresolved / conflicting',str(counts.unresolved_rows??0)+' / '+str(counts.conflicting_rows??0)));intro.append(grid,el('p','small-note','Decision: '+str(t.reason||'Not recorded')+'. Totals refer to the complete saved projection. Collection outcome is recorded separately.'));host.append(intro);
  function panel(title,caption){const p=el('section','panel identity');p.append(el('h2','',title),el('p','small-note',caption));host.append(p);return p;}
  const links=asArray(t.links).slice(0,100),linkPanel=panel('Resolved endpoint pairs','Each pair groups exact endpoints. Repeated protocols from one side count as one direction.');
  if(links.length)derivedTable(linkPanel,['Endpoint A','Endpoint B','Observed evidence','Directions','Supporting observations'],links,topologyLinkCells);else linkPanel.append(el('div','empty','No endpoint pair met this projection policy. Review the observation decisions below.'));
  const rows=asArray(t.rows).slice(0,100),rowPanel=panel('Observation decisions','One row per retained protocol observation. Source buttons open the exact accepted command capture on the local or remote device.');
  if(rows.length)derivedTable(rowPanel,['Protocol','Local endpoint','Remote endpoint','Decision','Reason','Advertised addresses','Evidence'],rows,topologyRowCells,(cell,row)=>{const s=object(row.sources);for(const [key,label] of [['neighbor','Neighbor'],['local_interface','Local interface'],['remote_interface','Remote interface']])if(s[key])topologySourceButton(cell,s[key],label);});else rowPanel.append(el('div','empty','No attributed neighbor observations were available for this projection.'));
  const inputs=asArray(t.devices).slice(0,100),inputPanel=panel('Input coverage','A missing or partial dependency cannot establish an endpoint. Unsupported and duplicate device records remain visible.');
  if(inputs.length)derivedTable(inputPanel,['Collection address','Input state','Reason','Platform','Observed dependencies'],inputs,value=>{const d=object(value);return [observedScalar(d.address),observedScalar(d.state),observedScalar(d.reason),observedScalar(d.platform),asArray(d.dependencies).slice(0,8).map(v=>{const x=object(v);return str(x.key)+': '+str(x.state)+' ('+str(x.reason)+')';}).join('\n')||'Not available'];});
  const diagnostics=asArray(t.diagnostics).slice(0,100);if(diagnostics.length){const diagnosticPanel=panel('Decision details','Recorded reasons include interface or dependency problems that may not have a corresponding neighbor row. The diagnostic sample is bounded; totals remain in the complete saved projection.');derivedTable(diagnosticPanel,['Reason','Collection address','Input','Row index','Detail'],diagnostics,value=>{const d=object(value);return [observedScalar(d.code),observedScalar(d.address),observedScalar(d.dependency),observedScalar(d.row_index),observedScalar(d.detail)];});}
  for(const key of ['rows','links','devices','diagnostics'])if(t['preview_'+key+'_omitted'])intro.append(el('p','preview-note','Showing '+asArray(t[key]).length+' of '+str(t['preview_'+key+'_total'])+' '+key+'. The full report.json retains all saved entries.'));
 }
 function derivedTable(host,headers,rows,cells,sourceRenderer){const scroll=el('div','observation-scroll');scroll.tabIndex=0;scroll.setAttribute('aria-label',headers.join(', ')+'; scroll horizontally for more columns');const table=el('table','observation-table'),head=el('tr'),thead=el('thead'),body=el('tbody');for(const name of headers){const th=el('th','',name);th.scope='col';head.append(th);}thead.append(head);for(const value of rows){const row=el('tr');for(const valueCell of cells(value)){const td=el('td','',valueCell);td.style.whiteSpace='pre-line';row.append(td);}if(sourceRenderer){const td=el('td');sourceRenderer(td,object(value));row.append(td);}body.append(row);}table.append(thead,body);scroll.append(table);host.append(scroll);}
 function renderDerivations(host,d){
  const model=object(d.derivations),features=asArray(model.features).filter(f=>object(f).status!=='not_applicable');
  if(!features.length){if(!Object.keys(model).length)host.append(el('p','observation-note','Derived models were not recorded for this saved device result.'));return;}
  for(const value of features){const f=object(value),isInterface=f.key==='interface_model',isIdentity=f.key==='identity_refinement',isLocal=f.key==='local_addresses';if(!isInterface&&!isIdentity&&!isLocal)continue;const panel=el('section','panel'),head=el('div','panel-head'),title=el('div');const label=isLocal?'Local IPv4 address observations':isInterface?'Derived interface model':'XR identity refinement';panel.setAttribute('aria-label',label);title.append(el('h2','',label),el('p','panel-caption',isLocal?'Derived from the separately captured show ip interface command. Select an address source to inspect its exact output line.':'Derived from attributed observations after collection. No additional device commands.'));head.append(title,badge(f.status));panel.append(head);
   panel.append(el('p','observation-note',isLocal?'Interface VRF and tunnel VRF stay separate. Missing context stays unknown. Borrowed unnumbered addresses remain references. These observations do not add discovery targets or change relationship matching.':isInterface?'Names must match exactly and uniquely. Missing or failed optional input remains visible. No administrative-up, VLAN-membership, health or forwarding inference.':'The admitted banner identity stays unchanged. An effective model is an inventory-based observation; it does not establish hardware qualification.'));
   if(asArray(f.dependencies).length)derivedTable(panel,['Requirement','Input','Evidence state','Collection outcome','Rows','Source'],f.dependencies,dependencyCells,(cell,dep)=>{if(dep.capture)derivedSourceButton(cell,d,dep.capture,'View '+str(dep.key));else cell.append(el('span','','No accepted capture'));});
   if(isLocal){const rows=asArray(f.rows),preview=localAddressPreview(rows);if(preview.entries.length)derivedTable(panel,['Interface','Interface VRF','Address / prefix','Role','Network','Address decision','Use','Source'],preview.entries,localAddressCells,(cell,item)=>derivedSourceButton(cell,d,object(item.address).source,'Address line'));else panel.append(el('div','empty','No numbered local IPv4 address was accepted. Inspect interface records and dependency outcomes below.'));if(preview.omitted||f.preview_addresses_omitted)panel.append(el('p','preview-note','Showing '+preview.entries.length+' of '+str(f.preview_addresses_total??preview.total)+' saved addresses. The feature preview keeps at most 100 addresses across its displayed interface records. Read report.json for all saved observations.'));if(rows.length)derivedTable(panel,['Interface','Record state','Interface VRF','Tunnel VRF','IP processing','Unnumbered reference','Diagnostics','Source'],rows,localAddressRecordCells,(cell,row)=>derivedSourceButton(cell,d,object(row.sources).ip_interfaces,'IP interface record'));panel.append(el('p','observation-note','Model reason: '+observedScalar(f.reason)+'. Recorded diagnostics: '+str(f.diagnostic_count??0)+'.'));}
   else if(isInterface){const rows=asArray(f.rows);if(rows.length)derivedTable(panel,['Interface','Result','Observed states','Switchport evidence','Mode','VLAN observations','Allowed VLANs','Row diagnostics','Source captures'],rows,derivedInterfaceCells,(cell,row)=>{const sources=object(row.sources);derivedSourceButton(cell,d,sources.interfaces,'Interfaces');if(sources.switchport)derivedSourceButton(cell,d,sources.switchport,'Switchport');const candidates=asArray(object(row.switchport).candidate_sources);for(const source of candidates.slice(0,4))derivedSourceButton(cell,d,source,'Ambiguous candidate');if(candidates.length>4||object(row.switchport).candidate_sources_omitted)cell.append(el('p','small-note','Additional ambiguous source references remain in report.json.'));});else panel.append(el('div','empty','No attributed interface model rows. Review the dependency state.'));panel.append(el('p','observation-note','Model reason: '+observedScalar(f.reason)+'. Recorded diagnostics: '+str(f.diagnostic_count??0)+'.'));}
   else{const content=el('div','identity'),grid=el('div','identity-grid');grid.append(field('Banner model',observedScalar(f.base_model)),field('Effective model',observedScalar(f.effective_model)),field('Basis',observedScalar(f.basis)),field('Candidate count',str(f.candidate_count??0)));content.append(grid);if(asArray(f.reasons).length)content.append(el('p','small-note','Reasons: '+f.reasons.map(str).join(' · ')));panel.append(content);if(asArray(f.candidates).length)derivedTable(panel,['Inventory record','Observed PID','Source'],f.candidates,row=>[observedScalar(object(row).name),observedScalar(object(row).product_id)],(cell,row)=>derivedSourceButton(cell,d,row.source,'Inventory'));if(f.omitted_candidates)panel.append(el('p','observation-note',str(f.omitted_candidates)+' additional candidates were not retained in the model preview. The recorded policy checked all admitted input rows.'));}
   for(const key of ['rows','candidates'])if(f['preview_'+key+'_omitted'])panel.append(el('p','observation-note','Showing '+asArray(f[key]).length+' of '+str(f['preview_'+key+'_total'])+' derived '+key+'. Read report.json for the full saved model.'));
   host.append(panel);
  }
 }
 function appendInventorySource(host,d,source){const s=object(source);if(!Object.keys(s).length)return;const target=inventoryAttempt(d,s),note=el('div','small-note');note.append(el('span','','Inventory source: '+str(s.command)+' · attempt '+(Number.isInteger(s.attempt_index)?s.attempt_index+1:'unknown')+(s.start_line?' · lines '+s.start_line+'–'+s.end_line:'')+'. '));if(target)note.append(button('filter','View inventory source',()=>showSource(target.commandIndex,target.attemptIndex,'Showing the exact VRF inventory attempt')));else note.append(el('span','','Matching inventory attempt is unavailable in this preview.'));note.append(el('div','hash','Inventory SHA-256  '+str(s.sha256||'Not recorded')));host.append(note);}
 function renderVrfPlan(host,d,value){const p=object(value);host.append(el('h3','','Named-VRF collection plan'),el('p','small-note',vrfPlanExplanation(p)));const grid=el('div','identity-grid');grid.append(field('Policy',p.enabled===true?'Enabled':'Disabled'),field('Plan status',p.status),field('Inventory outcome',p.inventory_status),field('Command budget',p.max_vrf_routes));host.append(grid,el('p','small-note','Observed candidates: '+str(p.candidate_count??'unknown')+' · Planned: '+str(p.planned_count??'unknown')+' · Omitted: '+str(p.omitted_count??'unknown')+'. Reason: '+str(p.reason||'not recorded')+'.'));appendInventorySource(host,d,p.inventory_source);const rows=asArray(p.candidate_outcomes);if(rows.length){const scroll=el('div','observation-scroll');scroll.tabIndex=0;scroll.setAttribute('aria-label','VRF planning decisions');const table=el('table','observation-table'),thead=el('thead'),head=el('tr');for(const name of ['Inventory name','Decision','Reason','Requested command','Inventory lines','Outcome']){const cell=el('th','',name);cell.scope='col';head.append(cell);}thead.append(head);table.append(thead);const body=el('tbody');for(const value of rows){const r=object(value),tr=el('tr');for(const text of planningCells(r))tr.append(el('td','',text));const cell=el('td'),index=asArray(d.commands).findIndex(c=>object(c).key===r.command_key);if(index>=0)cell.append(button('filter','View '+str(object(d.commands[index]).status||'outcome'),()=>showSource(index,-1,'Showing planned VRF command outcome')));else cell.textContent=r.status==='planned'?'No execution record':'Not selected';tr.append(cell);body.append(tr);}table.append(body);scroll.append(table);host.append(scroll);}if(p.ui_candidates_omitted)host.append(el('p','preview-note','Showing '+rows.length+' of '+p.ui_candidates_total+' recorded planning decisions. Read report.json for the full list.'));if(p.unlisted_candidate_count)host.append(el('p','preview-note',str(p.unlisted_candidate_count)+' additional inventory candidates exceeded the planner record limit.'));}
 function observationTable(host,d,key,title,caption,headers,cells){
  const facts=object(d.facts);if(!Object.prototype.hasOwnProperty.call(facts,key))return;
  const fact=object(facts[key]),rows=asArray(fact.rows),total=Number.isInteger(fact.ui_rows_total)&&fact.ui_rows_total>=rows.length?fact.ui_rows_total:rows.length,cs=asArray(d.commands),index=cs.findIndex(c=>object(c).key===key),command=object(cs[index]);
  const panel=el('section','panel');panel.setAttribute('aria-label',title);const head=el('div','panel-head'),label=el('div');label.append(el('h2','',title),el('p','panel-caption',caption));const controls=el('div','observation-head'),count=el('span','count-pill',rows.length+' displayed rows');count.setAttribute('aria-live','polite');controls.append(badge(command.status||'unknown'),count);
  if(index>=0)controls.append(button('download','View source command',()=>{commandSelected=index;attemptSelected=-1;showDevice();$('command-evidence').scrollIntoView({block:'nearest'});announce('Showing source command for '+title);}));
  head.append(label,controls);panel.append(head);
  if(namedRouteContext(fact.context))appendInventorySource(panel,d,fact.inventory_source);
  if(!rows.length)panel.append(el('div','empty','No accepted observations. Check the command outcome and raw evidence.'));
  else{
   const filterKey=selected+':'+key,searchWrap=el('div','search-wrap'),searchLabel=el('label','field-label','Filter displayed values'),search=el('input','search');search.type='search';search.id='observations-filter-'+key;searchLabel.htmlFor=search.id;search.placeholder='Search these '+rows.length+' displayed rows';search.value=observationFilters.get(filterKey)||'';searchWrap.append(searchLabel,search);panel.append(searchWrap);
   const scroll=el('div','observation-scroll');scroll.tabIndex=0;scroll.setAttribute('aria-label',title+' table; scroll horizontally for more columns');const table=el('table','observation-table'),thead=el('thead'),tr=el('tr');for(const name of headers){const th=el('th','',name);th.scope='col';tr.append(th);}thead.append(tr);table.append(thead);const body=el('tbody');table.append(body);scroll.append(table);panel.append(scroll);
   const render=()=>{const matches=filterObservationRows(rows,cells,search.value);body.replaceChildren();for(const values of matches){const record=el('tr');for(const cell of values){const td=el('td','',cell);td.style.whiteSpace='pre-line';record.append(td);}body.append(record);}if(!matches.length){const record=el('tr'),td=el('td','','No displayed rows match this filter.');td.colSpan=headers.length;record.append(td);body.append(record);}count.textContent=matches.length+' of '+rows.length+' displayed rows';};search.addEventListener('input',()=>{observationFilters.set(filterKey,search.value);render();});render();
  }
  if(total>rows.length)panel.append(el('p','observation-note','This inspector includes '+rows.length+' of '+total+' collected rows. The filter searches displayed values only. Use report.json for all collected rows.'));
  panel.append(el('p','observation-note','Output lines refer to the decoded command body. Full evidence and parser diagnostics remain available with the source command.'));host.append(panel);
 }
 function showDevice(){
  const host=$('device-detail');host.replaceChildren();currentRaw=null;currentCommand='';
  if(selected<0){host.append(el('div','panel empty','No device evidence is available in this snapshot.'));return;}
  const d=object(devices[selected]),f=object(d.fingerprint),cs=asArray(d.commands);
  const identity=el('section','panel identity');identity.setAttribute('aria-label','Device identification');
  const ih=el('div','identity-head'),title=el('div');title.append(el('h2','',d.address||'Unknown address'),el('p','identity-sub','Attempt '+str(d.attempt??'—')+' · Discovery depth '+str(d.depth??'—')));ih.append(title,badge(stateOf(d)));identity.append(ih);
  const grid=el('div','identity-grid');grid.append(field('Vendor',f.vendor),field('Operating system',f.os),field('Software version',f.version),field('Platform / model',f.model));identity.append(grid);
  let confidence=typeof f.confidence==='number'?(f.confidence<=1?Math.round(f.confidence*100):f.confidence)+'%':str(f.confidence||'Not recorded');
  identity.append(el('div','small-note','Identification confidence: '+confidence+'. '+(f.evidence?'Evidence: '+(Array.isArray(f.evidence)?f.evidence.map(str).join(' · '):typeof f.evidence==='object'?pretty(f.evidence):str(f.evidence)):'No identification evidence reference was recorded.')));
  const reasons=asArray(d.reasons).map(r=>typeof r==='object'?pretty(r):str(r));
  if(attention(d)||reasons.length){let explanation=reasons.length?reasons.join('\n'):stateOf(d)==='unsupported'?'Collection stopped because no qualified device profile was selected.':stateOf(d)==='partial'?'Some collection stages did not complete. Inspect each command and the event trace.':'Inspect the recorded outcome and event trace for this device.';const box=el('div','attention-box '+(bad.has(stateOf(d))?'bad':''),explanation);identity.append(box);}
  host.append(identity);
  const cp=el('section','panel command-panel');cp.id='command-evidence';cp.setAttribute('aria-label','Command evidence');const ph=el('div','panel-head'),ht=el('div');ht.append(el('h2','','Command evidence'),el('p','panel-caption','Each fallback attempt keeps its own output and integrity hash.'));ph.append(ht,el('span','count-pill',cs.length+' stage records'));cp.append(ph);
  if(!cs.length){cp.append(el('div','empty','No command records. Review the device status and event trace.'));host.append(cp);}else{
   commandSelected=Math.min(commandSelected,cs.length-1);const cl=el('div','command-layout'),menu=el('div','command-list');menu.setAttribute('aria-label','Choose a command');
   cs.forEach((v,i)=>{const c=object(v);const b=button('command-item','',()=>{commandSelected=i;attemptSelected=-1;sourceFocus=null;showDevice();announce('Selected '+commandLabel(c));});b.setAttribute('aria-pressed',String(i===commandSelected));b.append(el('div','command-key',commandLabel(c)));const sub=el('div','command-count');sub.append(badge(c.status),el('span','',c.phase==='planning'?'Inventory decisions':asArray(c.attempts).length+' attempts'));b.append(sub);menu.append(b);});
   const detail=el('div','command-detail');cl.append(menu,detail);cp.append(cl);host.append(cp);showCommand(detail,object(cs[commandSelected]));
  }
  renderDerivations(host,d);
  observationTable(host,d,'interfaces','Interface observations','Observed state and cumulative counters. Missing values stay unobserved; counters do not establish rates or link health.',['Interface','Observed states','Description','Hardware MAC','MTU · bytes','Bandwidth · Kbit/s','Counter observations','Record status','Output lines'],interfaceCells);
  observationTable(host,d,'inventory','Hardware inventory observations','Component labels and serials as observed. A component record does not replace the device identity.',['Component','Description','Product ID','Version ID','Serial number','Output lines'],hardwareCells);
  observationTable(host,d,'switchport','Switchport observations','Operational state, VLAN values, and allowed-list evidence. Configured mode is not inferred.',['Interface','Operational mode','Encapsulation','Access VLAN','Native VLAN','Voice VLAN','Trunk allowed VLANs','Conflicts','Output lines'],switchportCells);
  observationTable(host,d,'vlans','VLAN observations','Observed VLAN IDs, names, and status. Port membership is not established by this table.',['VLAN ID','Name','Observed status','Normalized status','Output lines'],vlanCells);
  observationTable(host,d,'routes','Default IPv4 route observations','Each next hop keeps its own distance, metric, interface and VRF evidence. These are RIB observations; a working forwarding path is not established.',['Context','Prefix','Protocol','Next-hop observations','Row parsing','Output lines'],routeCells);
  observationTable(host,d,'vrfs','VRF inventory observations','Interfaces and route targets remain scoped to their observed VRF and address family. Missing sections remain unobserved.',['VRF name','VRF ID','Route distinguisher','Interfaces','Address-family route targets','Conflicts','Output lines'],vrfCells);
  if(Object.prototype.hasOwnProperty.call(object(d.facts),'vrf_route_plan')){const pp=el('section','panel identity');pp.setAttribute('aria-label','Named-VRF collection plan');renderVrfPlan(pp,d,d.facts.vrf_route_plan);host.append(pp);}
  for(const c of namedRouteTables(d))observationTable(host,d,c.key,'VRF '+c.context.vrf+' · IPv4 routes','The VRF name is bound to the issued command. A matching output heading is recorded separately. These RIB observations do not prove packet forwarding.',['Context','Prefix','Protocol','Next-hop observations','Row parsing','Output lines'],row=>boundRouteCells(row,c.context));
  const fp=el('section','panel facts-panel');fp.setAttribute('aria-label','Parsed collection facts');const fh=el('div','panel-head'),ft=el('div');ft.append(el('h2','','Facts & neighbor candidates'),el('p','panel-caption','Collector output. A candidate is not proof of a physical link.'));fh.append(ft);fp.append(fh);const fg=el('div','facts-grid');
  for(const [label,value] of [['Collected facts',d.facts??{}],['Neighbor candidates',d.neighbors??[]]]){const col=el('div','facts-column');col.append(el('div','field-label',label),el('pre','json-output',pretty(value).slice(0,previewLimit)));fg.append(col);}fp.append(fg);host.append(fp);
  const ownEvents=events.filter(e=>str(object(e).address)===str(d.address));const ep=el('section','panel event-panel');ep.setAttribute('aria-label','Device events');const eh=el('div','panel-head');eh.append(el('h2','','Device trace'),el('span','count-pill',ownEvents.length));ep.append(eh);const tl=el('div','timeline');renderEvents(tl,ownEvents);ep.append(tl);host.append(ep);
 }
 function rawBytes(attempt){if(object(attempt).inline_omitted)return null;const raw=object(attempt).raw_b64;if(typeof raw!=='string')return null;try{const s=atob(raw);const b=new Uint8Array(s.length);for(let i=0;i<s.length;i++)b[i]=s.charCodeAt(i);return b;}catch(_){return null;}}
 function parseDiagnosticsForAttempt(command,index){const value=object(command).parse_diagnostics,pd=object(value);return Number.isInteger(pd.attempt_index)&&pd.attempt_index===index?pd:null;}
 function hex(bytes){if(!bytes)return 'No valid raw byte record was supplied.';let lines=[];const limit=Math.min(bytes.length,65536);for(let i=0;i<limit;i+=16){const part=bytes.slice(i,i+16),h=Array.from(part,b=>b.toString(16).padStart(2,'0')).join(' ').padEnd(47,' '),a=Array.from(part,b=>b>=32&&b<127?String.fromCharCode(b):'.').join('');lines.push(i.toString(16).padStart(8,'0')+'  '+h+'  '+a);}if(bytes.length>limit)lines.push('\nHex preview is limited to 64 KiB. Download raw bytes for the full record.');return lines.join('\n');}
 function downloadRaw(){if(!currentRaw)return;const blob=new Blob([currentRaw],{type:'application/octet-stream'}),url=URL.createObjectURL(blob),link=el('a');const d=object(devices[selected]);link.href=url;link.download=(str(d.address)+'-'+currentCommand).replace(/[^a-zA-Z0-9_.-]/g,'_').slice(0,120)+'.bin';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);announce('Raw channel bytes downloaded.');}
 function showCommand(host,c){
  host.replaceChildren();currentRaw=null;currentCommand='';const d=object(devices[selected]);if(c.phase==='planning'){renderVrfPlan(host,d,c.planning);return;}
  if(namedRouteContext(c.context)){host.append(el('p','small-note','Requested namespace: VRF '+c.context.vrf+' · IPv4. Bound to '+c.context.command+'.'));appendInventorySource(host,d,c.inventory_source);const fact=object(object(d.facts)[c.key]),provenance=object(fact.context_provenance),observed=object(provenance.observed_context);if(provenance.basis==='planned_command')host.append(el('p','small-note',observed.vrf===c.context.vrf?'Matching output heading recorded at lines '+observedLines(observed.source_span)+'. The issued command remains the namespace binding.':'No matching output heading recorded. The issued command supplies the namespace binding.'));}
  const aa=asArray(c.attempts);if(!aa.length){host.append(el('div','empty','This command has no execution attempt. Its status is '+str(c.status||'unknown')+'.'));return;}
  if(attemptSelected<0||attemptSelected>=aa.length)attemptSelected=aa.length-1;
  const a=object(aa[attemptSelected]);currentRaw=rawBytes(a);currentCommand=str(a.command||c.key);
  const top=el('div','command-top');top.append(el('div','command-title',a.command||c.key||'Command not recorded'));
  const select=el('select','attempt-select');select.setAttribute('aria-label','Choose command attempt');aa.forEach((value,i)=>{const v=object(value),o=el('option','','Attempt '+(i+1)+' · '+str(v.status||'unknown'));o.value=String(i);o.selected=i===attemptSelected;select.append(o);});select.addEventListener('change',()=>{attemptSelected=Number(select.value);sourceFocus=null;showCommand(host,c);announce('Showing attempt '+(attemptSelected+1));});top.append(select);host.append(top);
  const meta=el('div','evidence-meta');meta.append(badge(a.status),el('span','',size(a.bytes)),el('span','',number(a.duration_ms).toFixed(1)+' ms'),el('span','',number(a.pages)+' paging continuations'));host.append(meta);
  if(a.requested_command&&a.requested_command!==a.command)host.append(el('div','attention-box bad','Requested command: '+str(a.requested_command)+'. Returned command metadata differs; these bytes were withheld from parsing.'));
  if(c.phase==='session_preparation'){const message=c.applied?'Paging setup was accepted. The bounded pager handler remains active.':c.continuation==='session_invalid'?'Paging setup could not complete. The session was stopped.':'Paging setup was not accepted. Collection continued with the bounded pager handler.';host.append(el('div','small-note','Session preparation: '+str(c.status||'unknown').replaceAll('_',' ')+'. '+message));}
  const pd=parseDiagnosticsForAttempt(c,attemptSelected);if(pd){const count=number(pd.unparsed_count);if(pd.recognized!==true||count){const box=el('div','attention-box');box.append(el('div','',pd.recognized===true?'Parser accepted observations with '+count+' diagnostic(s).':'Parser did not recognize an accepted result. '+count+' diagnostic(s) recorded.'));if(asArray(pd.unparsed_lines).length)box.append(el('pre','json-output',asArray(pd.unparsed_lines).map(str).join('\n')));host.append(box);}}
  if(sourceFocus){const target=derivedAttempt(d,sourceFocus);if(target&&target.commandIndex===commandSelected&&target.attemptIndex===attemptSelected){const excerpt=derivedExcerpt(a,sourceFocus),box=el('div','provenance');const content=el('div');content.append(el('strong','','Selected model source'));if(excerpt){content.append(el('p','','Decoded body lines '+excerpt.start+'–'+excerpt.end+'. These are text lines, not raw byte offsets.'),el('pre','json-output',excerpt.text));if(excerpt.omittedLines||excerpt.charactersOmitted)content.append(el('p','preview-note','Excerpt bounded to 20 lines and 20,000 characters. Full decoded output remains below.'));}else content.append(el('p','','This reference selects the exact recorded capture. A row excerpt is unavailable in this preview.'));box.append(content);host.append(box);}}
  const toolbar=el('div','code-toolbar'),tabs=el('div','view-tabs'),pre=el('pre','code-output');pre.tabIndex=0;pre.setAttribute('aria-label','Command output');
  const note=el('div','preview-note');
  function draw(){let output='';if(displayMode==='hex')output=hex(currentRaw);else if(displayMode==='raw')output=currentRaw?new TextDecoder('utf-8',{fatal:false}).decode(currentRaw):'No valid raw byte record was supplied.';else output=str(a.text??'No decoded output was supplied.');const truncated=output.length>previewLimit;pre.textContent=output.slice(0,previewLimit);note.textContent=truncated?'Text preview limited to '+previewLimit.toLocaleString()+' characters. Download raw bytes for the full record.':displayMode==='raw'?'Raw channel bytes are displayed as UTF-8 with replacement for invalid sequences. Hex and download preserve byte values.':displayMode==='decoded'?'Decoded output is supplied by the collector. Raw bytes remain available separately.':'';for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.dataset.mode===displayMode));}
  for(const [key,label] of [['decoded','Decoded'],['raw','Raw stream'],['hex','Hex']]){const b=button('view-tab',label,()=>{displayMode=key;draw();announce(label+' output view');});b.dataset.mode=key;b.setAttribute('aria-pressed',String(key===displayMode));tabs.append(b);}
  const dl=button('download','↓ Raw bytes',downloadRaw);dl.disabled=currentRaw===null;dl.setAttribute('aria-label','Download exact raw channel bytes');toolbar.append(tabs,dl);host.append(toolbar,pre,note,el('div','hash','SHA-256  '+str(a.sha256||'Not recorded')));
  if(a.inline_omitted)host.append(el('div','attention-box','This output exceeds the inline evidence budget. The complete bytes remain in '+str(a.raw_path||'the snapshot artifact directory')+'. Raw download is disabled for this omitted record.'));
  if(a.error)host.append(el('div','attention-box '+(bad.has(str(a.status))?'bad':''),'Recorded error: '+(typeof a.error==='object'?pretty(a.error):str(a.error))));draw();
 }
 function renderEvents(host,values){host.replaceChildren();if(!values.length){host.append(el('div','empty','No matching events were recorded.'));return;}
  for(const value of values){const e=object(value),row=el('div','event'),mid=el('div'),head=el('div');head.append(el('span','event-kind',str(e.kind||'event').replaceAll('_',' ')));if(e.address)head.append(el('span','event-address',e.address));mid.append(head);if(e.detail!==undefined&&e.detail!==null&&str(e.detail)!=='')mid.append(el('div','event-detail',(typeof e.detail==='object'?pretty(e.detail):str(e.detail)).slice(0,12000)));row.append(el('div','event-seq',e.seq??'·'),mid,el('div','event-time',shortDate(e.at)));host.append(row);}
 }
 function showEvents(){const q=$('event-search').value.toLowerCase().trim(),shown=events.filter(v=>{const e=object(v);return !q||[e.kind,e.address,typeof e.detail==='object'?pretty(e.detail):e.detail].map(str).join(' ').toLowerCase().includes(q);});$('event-count').textContent=shown.length+' / '+events.length;renderEvents($('event-list'),shown);}
 function navigate(next){route=next;for(const b of document.querySelectorAll('[data-route]'))b.setAttribute('aria-pressed',String(b.dataset.route===route));$('collection-view').classList.toggle('hidden',!['collection','evidence'].includes(route));$('events-view').classList.toggle('hidden',route!=='events');$('topology-view').classList.toggle('hidden',route!=='topology');$('breadcrumb-view').textContent=route==='topology'?'Relationships':route==='events'?'Event trace':route==='evidence'?'Command evidence':'Collection';$('page-heading').textContent=route==='topology'?'Trace each relationship.':route==='events'?'Follow every decision.':route==='evidence'?'Evidence, byte by byte.':'Collection, in focus.';$('page-subtitle').textContent=route==='topology'?'Compare resolved endpoints with unresolved observations. Follow each decision back to its captured evidence.':route==='events'?'Trace recorded state changes, command outcomes, and discovery decisions in their original order.':route==='evidence'?'Choose a device and command. Compare fallback attempts, decode the stream, or inspect the original byte values.':'Follow a device from identification to command output. Inspect every recorded attempt and its evidence.';if(route==='topology')showTopology();if(route==='events')showEvents();if(route==='evidence'&&$('command-evidence'))$('command-evidence').scrollIntoView({block:'nearest'});announce($('breadcrumb-view').textContent+' view');}
 $('device-search').addEventListener('input',listDevices);$('event-search').addEventListener('input',showEvents);
 for(const b of document.querySelectorAll('[data-filter]'))b.addEventListener('click',()=>{filter=b.dataset.filter;for(const x of document.querySelectorAll('[data-filter]'))x.setAttribute('aria-pressed',String(x.dataset.filter===filter));listDevices();});
 for(const b of document.querySelectorAll('[data-route]'))b.addEventListener('click',()=>navigate(b.dataset.route));
 listDevices();showDevice();showEvents();
})();
</script>
</body>
</html>'''
