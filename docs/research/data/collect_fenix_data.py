#!/usr/bin/env python3
"""Aggregate Fenix Harness production data for the T1/T2/T7 papers.

Read-only over /root/fenix-harness. Produces docs/research/data/fenix-production-data.json
and a markdown summary. Every number cited in the papers must be traceable to this output.
"""
import json, re, os, sys, glob, subprocess, statistics, datetime, collections
from pathlib import Path

ROOT = Path(os.environ.get("FENIX_ROOT", "/root/fenix-harness"))
OUT_DIR = Path(__file__).resolve().parent
OUT_JSON = OUT_DIR / "fenix-production-data.json"
OUT_MD = OUT_DIR / "fenix-production-data.md"

def pct(xs, q):
    if not xs: return None
    xs = sorted(xs); k = (len(xs) - 1) * q; f = int(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

def dist(xs):
    xs = [x for x in xs if x is not None]
    return {"n": len(xs), "min": min(xs) if xs else None, "p50": pct(xs, .5), "p90": pct(xs, .9), "max": max(xs) if xs else None, "mean": (sum(xs)/len(xs)) if xs else None}

def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout

D = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "root": str(ROOT)}

# ---------- 1. git-level autonomy ----------
log = git("log", "--format=%ad%x09%s", "--date=short").splitlines()
commits = [(l.split("\t")[0], l.split("\t")[1]) for l in log if "\t" in l]
D["git"] = {
    "first_commit": commits[-1][0] if commits else None,
    "last_commit": commits[0][0] if commits else None,
    "total_commits": len(commits),
    "fenix_tagged_commits": sum(1 for _, s in commits if s.startswith("[fenix]")),
    "per_month": dict(collections.Counter(c[:7] for c, _ in commits).items()),
    "fenix_per_month": dict(collections.Counter(c[:7] for c, s in commits if s.startswith("[fenix]")).items()),
    "merge_implementer_commits": sum(1 for _, s in commits if s.startswith("[fenix] merge implementer")),
}

# ---------- 2. archive: created -> archived ----------
arch = []
for d in sorted((ROOT / "spec/archive").iterdir()):
    if not d.is_dir(): continue
    m = re.match(r"(\d{4}-\d{2}-\d{2})-(.+)", d.name)
    arch_date = m.group(1) if m else None
    name = m.group(2) if m else d.name
    created = None
    y = d / ".spec.yaml"
    if y.exists():
        mm = re.search(r"^created:\s*(\S+)", y.read_text(encoding="utf-8", errors="ignore"), re.M)
        if mm: created = mm.group(1)
    has_design = (d / "design.md").exists(); has_proposal = (d / "proposal.md").exists()
    n_specs = len(list((d / "specs").glob("*/spec.md"))) if (d / "specs").is_dir() else 0
    tasks = (d / "tasks.md").read_text(encoding="utf-8", errors="ignore") if (d / "tasks.md").exists() else ""
    n_tasks = len(re.findall(r"^- \[[ xX]\]", tasks, re.M))
    lat = None
    if created and arch_date:
        try: lat = (datetime.date.fromisoformat(arch_date) - datetime.date.fromisoformat(created)).days
        except Exception: pass
    arch.append({"name": name, "archived": arch_date, "created": created, "latency_days": lat, "n_specs": n_specs, "n_tasks": n_tasks})
prefix = lambda n: n.split("-", 1)[0] if "-" in n else n
D["archive"] = {
    "n": len(arch),
    "by_archive_month": dict(collections.Counter(a["archived"][:7] for a in arch if a["archived"]).items()),
    "by_created_month": dict(collections.Counter(a["created"][:7] for a in arch if a["created"]).items()),
    "name_prefix": collections.Counter(prefix(a["name"]) for a in arch).most_common(12),
    "evo_count": sum(1 for a in arch if a["name"].startswith("evo-")),
    "latency_days": dist([a["latency_days"] for a in arch]),
    "latency_le_1d": sum(1 for a in arch if a["latency_days"] is not None and a["latency_days"] <= 1),
    "tasks_per_spec": dist([a["n_tasks"] for a in arch]),
    "spec_files_per_spec": dist([a["n_specs"] for a in arch]),
    "with_design": sum(1 for a in arch if a and (ROOT / "spec/archive" / f"{a['archived']}-{a['name']}" / "design.md").exists()) if False else None,
}

# ---------- 3. STATE.md: pushed SPECs with durations & tokens ----------
s = (ROOT / ".fenix/STATE.md").read_text(encoding="utf-8", errors="ignore")
entries = []
for e in re.split(r"\n(?=### )", s):
    m = re.match(r"### (\S+)", e)
    if not m: continue
    g = lambda k: (re.search(r"^- " + re.escape(k) + r": (.*)$", e, re.M) or [None, None])[1]
    rec = {"name": m.group(1), "status": g("status"), "created": g("created"), "updated": g("updated")}
    for k in ["total_duration", "_impl_run_budget_used", "_tokens_in", "_tokens_out", "_cache_read_tokens", "_review_rejections"]:
        v = g(k)
        try: rec[k] = int(v) if v not in (None, "null") else None
        except Exception: rec[k] = None
    entries.append(rec)
pushed = [e for e in entries if e["status"] == "pushed"]
tok = lambda e: (e["_tokens_in"] or 0) + (e["_tokens_out"] or 0)
D["state_pushed"] = {
    "n": len(pushed),
    "created_range": [min(e["created"] for e in pushed if e["created"]), max(e["created"] for e in pushed if e["created"])] if pushed else None,
    "name_prefix": collections.Counter(prefix(e["name"]) for e in pushed).most_common(),
    "total_duration_s": dist([e["total_duration"] for e in pushed]),
    "impl_runs": dist([e["_impl_run_budget_used"] for e in pushed]),
    "impl_runs_dist": dict(collections.Counter(e["_impl_run_budget_used"] for e in pushed)),
    "tokens_in_out": dist([tok(e) for e in pushed]),
    "cache_read_tokens": dist([e["_cache_read_tokens"] for e in pushed]),
    "tokens_out": dist([e["_tokens_out"] for e in pushed]),
    "total_tokens": sum(tok(e) for e in pushed),
    "review_rejections_dist": dict(collections.Counter(e.get("_review_rejections") for e in pushed)),
}

# ---------- 4. alerts ----------
try:
    alerts = json.load(open(ROOT / ".fenix/admin_alerts.json", encoding="utf-8"))
    items = alerts if isinstance(alerts, list) else list(alerts.values())
    items = [a for a in items if isinstance(a, dict)]
    sig = collections.Counter(str(a.get("signal_type") or a.get("type") or a.get("kind")) for a in items)
    sev = collections.Counter(str(a.get("severity")) for a in items)
    D["alerts"] = {"n": len(items), "signal_types": sig.most_common(), "severity": sev.most_common(),
                   "signal_x_severity": {k: dict(v) for k, v in {st: collections.Counter(str(a.get("severity")) for a in items if str(a.get("signal_type") or a.get("type") or a.get("kind")) == st) for st, _ in sig.most_common()}.items()}}
except Exception as ex:
    D["alerts"] = {"error": str(ex)}

# ---------- 5. runs archive ----------
runs = sorted(glob.glob(str(ROOT / ".fenix/runs/archive/*.jsonl")))
kinds = collections.Counter(Path(r).name.rsplit("-", 2)[0] for r in runs)
D["runs_archive"] = {"n": len(runs), "by_kind": kinds.most_common(20)}
models = collections.Counter(); usage_events = 0
for r in runs[:200]:
    for line in open(r, encoding="utf-8", errors="ignore"):
        try: ev = json.loads(line)
        except Exception: continue
        m = ev.get("message") if isinstance(ev.get("message"), dict) else None
        if m and m.get("model"): models[m["model"]] += 1
        if m and m.get("usage"): usage_events += 1
D["runs_archive"]["models_in_first_200"] = models.most_common(10)

# ---------- 6. knowledge ----------
kroot = ROOT / "spec/knowledge"
pages = [p for p in kroot.glob("domains/*/*.md") if not p.name.startswith("_domain")]
domains = [p for p in kroot.glob("domains/*") if p.is_dir()]
adr = list((kroot / "adr").glob("ADR-*.md"))
inbox_done = list((kroot / "_inbox/done").glob("*.md")) if (kroot / "_inbox/done").is_dir() else []
inbox_pending = [p for p in (kroot / "_inbox").glob("*.md")] if (kroot / "_inbox").is_dir() else []
lines = sum(len(p.read_text(encoding="utf-8", errors="ignore").splitlines()) for p in pages)
log = (kroot / "log.md").read_text(encoding="utf-8", errors="ignore") if (kroot / "log.md").exists() else ""
D["knowledge"] = {"pages": len(pages), "domains": len(domains), "domain_names": sorted(p.name for p in domains),
                  "total_lines": lines, "lines_per_page": dist([len(p.read_text(encoding='utf-8', errors='ignore').splitlines()) for p in pages]),
                  "adr": len(adr), "inbox_done": len(inbox_done), "inbox_pending": len(inbox_pending),
                  "log_lines": len([l for l in log.splitlines() if l.strip()]),
                  "log_kinds": collections.Counter(re.sub(r"[\d:,\-]+", "", l.split("|")[1] if "|" in l and len(l.split("|")) > 1 else l[:20]) for l in log.splitlines() if l.strip() and not l.startswith("#")).most_common(10)}

# ---------- 7. self-review / evolution ----------
todo = ROOT / ".fenix/todo.md"
if todo.exists():
    t = todo.read_text(encoding="utf-8", errors="ignore")
    sections = re.split(r"\n(?=## )", t)
    D["todo"] = {re.match(r"## (.*)", sec).group(1)[:40]: len(re.findall(r"^### ", sec, re.M)) for sec in sections if re.match(r"## (.*)", sec)}
git_log_evo = git("log", "--format=%s").splitlines()
D["evolution"] = {"evo_archived": D["archive"]["evo_count"],
                  "evolution_commits": sum(1 for x in git_log_evo if "evolution" in x or "自进化" in x),
                  "self_review_commits": sum(1 for x in git_log_evo if "self-review" in x),
                  "knowledge_log_commits": sum(1 for x in git_log_evo if "knowledge" in x)}

# ---------- 8. regression / tests ----------
D["tests"] = {"test_files": len(list((ROOT / "tests").rglob("test_*.py"))),
              "pytest_ini": (ROOT / "pytest.ini").exists()}
reg = ROOT / ".fenix/regression"
D["regression_dir_files"] = len(list(reg.glob("*"))) if reg.is_dir() else 0

# ---------- 8b. daemon logs: run outcomes by role (log window) ----------
logs = sorted(glob.glob(str(ROOT / ".fenix/logs/fenix-harness.log*")))
runmet = collections.Counter(); blocked = collections.Counter(); verd = collections.Counter(); ts = []
for f in logs:
    for line in open(f, encoding="utf-8", errors="ignore"):
        try: d = json.loads(line)
        except Exception: continue
        if d.get("timestamp"): ts.append(d["timestamp"])
        m = str(d.get("message", ""))
        mm = re.match(r"run metrics: ([\w-]+) ([\w-]+)", m)
        if mm: runmet[f"{mm.group(1)}/{mm.group(2)}"] += 1
        mb = re.match(r"'[^']+' blocked: (.*)", m)
        if mb: blocked[re.sub(r"'[^']*'", "'X'", mb.group(1))[:60]] += 1
        for kw in ("verified", "bug-found"):
            if kw in m: verd[kw] += 1; break
D["logs"] = {"window": [min(ts)[:10], max(ts)[:10]] if ts else None, "n_lines": sum(1 for f in logs for _ in open(f, encoding="utf-8", errors="ignore")),
             "run_outcomes": dict(runmet.most_common()), "blocked_reasons": blocked.most_common(8), "verdict_keyword_lines": dict(verd)}

# ---------- 9. code size ----------
D["code"] = {"fenixd_py_lines": len((ROOT / "fenixd.py").read_text(encoding="utf-8", errors="ignore").splitlines()),
             "core_py_files": len(list((ROOT / "core").rglob("*.py"))),
             "core_py_lines": sum(len(p.read_text(encoding="utf-8", errors="ignore").splitlines()) for p in (ROOT / "core").rglob("*.py")),
             "agent_prompts": len(list((ROOT / "agents").glob("*.md"))),
             "skills": len([p for p in (ROOT / "skills").iterdir() if p.is_dir()]),
             "help_docs": len(list((ROOT / "docs/help").rglob("*.md")))}

json.dump(D, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

# ---------- markdown ----------
md = [f"# Fenix production data snapshot ({D['generated_at']})", "", f"Source: `{ROOT}` (read-only). Regenerate: `python3 docs/research/data/collect_fenix_data.py`", ""]
g = D["git"]; a = D["archive"]; sp = D["state_pushed"]; al = D["alerts"]; k = D["knowledge"]
md += ["## Git", f"- {g['total_commits']} commits, {g['first_commit']} → {g['last_commit']}; `[fenix]`-tagged: {g['fenix_tagged_commits']} ({100*g['fenix_tagged_commits']/max(1,g['total_commits']):.1f}%); implementer merges: {g['merge_implementer_commits']}", ""]
md += ["## Archive (629 SPECs)", f"- n={a['n']}; evo-*={a['evo_count']}; by archive month: {a['by_archive_month']}",
       f"- created→archived calendar days: {a['latency_days']}; ≤1 day: {a['latency_le_1d']}",
       f"- tasks per SPEC: {a['tasks_per_spec']}; spec files per SPEC: {a['spec_files_per_spec']}",
       f"- name prefixes: {a['name_prefix']}", ""]
md += ["## STATE.md pushed SPECs (recent window)", f"- n={sp['n']} created {sp['created_range']}",
       f"- total_duration (s): {sp['total_duration_s']}", f"- impl runs: {sp['impl_runs_dist']}",
       f"- tokens in+out: {sp['tokens_in_out']}; cache read: {sp['cache_read_tokens']}; out: {sp['tokens_out']}; total: {sp['total_tokens']:,}",
       f"- review rejections: {sp['review_rejections_dist']}", ""]
md += ["## Alerts", f"- n={al.get('n')}; severity: {al.get('severity')}", f"- signal types: {al.get('signal_types')}", ""]
md += ["## Runs archive", f"- {D['runs_archive']['n']} runs; kinds: {D['runs_archive']['by_kind'][:10]}", ""]
md += ["## Knowledge", f"- pages={k['pages']} domains={k['domains']} lines={k['total_lines']} ADR={k['adr']} inbox done/pending={k['inbox_done']}/{k['inbox_pending']} log lines={k['log_lines']}", ""]
md += ["## Evolution", f"- {D['evolution']}; todo sections: {D.get('todo')}", ""]
md += ["## Logs (run outcomes by role)", f"- window {D['logs']['window']}; lines {D['logs']['n_lines']}; verdict keyword lines {D['logs']['verdict_keyword_lines']}", f"- run outcomes: {list(D['logs']['run_outcomes'].items())[:24]}", ""]
md += ["## Tests / code", f"- {D['tests']}; {D['code']}", ""]
OUT_MD.write_text("\n".join(md), encoding="utf-8")
print("\n".join(md))
