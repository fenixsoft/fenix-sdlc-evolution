#!/usr/bin/env python3
"""扫描 fenixd SPEC 归档，生成 Path 2 重放候选长名单。

信号源（全部来自 fenixd 主树只读扫描）：
- spec/archive/<date-name>/verification-report.md : 终局验证报告（场景计数/结论）
- spec/archive/<date-name>/{proposal,tasks}.md     : 能力增改形态 + 交付路径
- .fenix/runs/archive/<spec>-*.jsonl               : 派发轮数（重放工作量代理）
- .fenix/verify-progress/<spec>/                   : 验证产物存在性与轮次
- .fenix/arbiter_ledger.jsonl                      : 仲裁处置记录（人工裁决信号）
- .fenix/dispute_audits.jsonl                      : 争议终审记录（人工裁决信号）
- .fenix/admin_alerts_archive.jsonl                : 运维处置归档（人工裁决信号）

输出: data/path2/longlist.json（593 条候选 + 分类信号）
"""
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

FENIXD = Path('/root/fenixd')
ARCHIVE = FENIXD / 'spec' / 'archive'
OUT = Path(__file__).resolve().parent / 'longlist.json'

REPORT_CONCLUSION = re.compile(r'##+ 结论：(.+)')
REPORT_STATUS = re.compile(r'\*\*状态[:：]\s*([^*]+?)\s*(?:—.*)?\*\*')
COUNT = lambda label: re.compile(r'\|\s*' + label + r'\s*\|\s*(\d+)\s*\|')
RUN_FILE = re.compile(r'^(?P<spec>.+?)-\d{6,}(?:-\d+)?\.jsonl$')


def parse_report(spec_dir):
    """终局验证报告 → {verdict, status, passed, failed, errors, product_bug, reports}"""
    rp = spec_dir / 'verification-report.md'
    if not rp.exists():
        return None
    text = rp.read_text(encoding='utf-8', errors='ignore')
    conclusions = REPORT_CONCLUSION.findall(text)
    statuses = REPORT_STATUS.findall(text)
    verdict = 'pass' if conclusions and ('✅' in conclusions[-1] or '通过' in conclusions[-1]) else (
        'env' if any('环境' in c for c in conclusions) else ('fail' if conclusions else 'unknown'))
    status = statuses[-1].strip() if statuses else ''
    def c(label, text=text):
        m = COUNT(label).findall(text)
        return int(m[-1]) if m else None
    return {
        'verdict': verdict,
        'status': status[:60],
        'passed': c('通过'),
        'failed': c('失败'),
        'errors': c('错误'),
        'product_bug': c('产品 Bug'),
        'n_conclusions': len(conclusions),
    }


def parse_caps(spec_dir):
    """proposal.md 能力增改形态"""
    pp = spec_dir / 'proposal.md'
    if not pp.exists():
        return {'new_caps': 0, 'mod_caps': 0}
    text = pp.read_text(encoding='utf-8', errors='ignore')
    new_caps = len(re.findall(r'^- `[^`]+`', text.split('### New Capabilities')[-1].split('###')[0], re.M)) if '### New Capabilities' in text else 0
    mod_caps = len(re.findall(r'^- `[^`]+`', text.split('### Modified Capabilities')[-1].split('###')[0], re.M)) if '### Modified Capabilities' in text else 0
    return {'new_caps': new_caps, 'mod_caps': mod_caps}


def parse_deliverables(spec_dir):
    """tasks.md Deliverables yaml → 文件路径清单（下游触碰分析用）"""
    tp = spec_dir / 'tasks.md'
    if not tp.exists():
        return []
    text = tp.read_text(encoding='utf-8', errors='ignore')
    m = re.search(r'## Deliverables\s+```yaml(.*?)```', text, re.S)
    if not m:
        # 存量 spec 无声明段：从勾选行中提取明显路径
        return list(set(re.findall(r'`((?:core|bin|docs|agents|spec|tests)/[^`\s]+)`', text)))[:20]
    paths = re.findall(r'-\s*path:\s*(\S+)', m.group(1))
    return [p for p in paths if not p.startswith(('.fenix/', '~/'))]


def load_ledger(path, spec_field='spec'):
    """台账 jsonl → spec_name → [records]"""
    table = defaultdict(list)
    if not path.exists():
        return table
    for line in path.read_text(encoding='utf-8', errors='ignore').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        spec = rec.get(spec_field)
        if spec:
            table[spec].append({
                'kind': rec.get('kind', ''),
                'signal_type': rec.get('signal_type', rec.get('type', '')),
                'severity': rec.get('severity', ''),
                'created': rec.get('created', rec.get('time', '')),
            })
    return table


def count_runs(spec):
    """runs/archive 中该 spec 的派发轮数"""
    d = FENIXD / '.fenix' / 'runs' / 'archive'
    if not d.exists():
        return 0
    n = 0
    for f in d.iterdir():
        m = RUN_FILE.match(f.name)
        if m and m.group('spec') == spec:
            n += 1
    return n


def verify_rounds(spec):
    """verify-progress/<spec>/ 下的验证产物轮次（report 时间戳去重）"""
    d = FENIXD / '.fenix' / 'verify-progress' / spec
    if not d.exists():
        return 0
    stamps = set()
    for f in d.rglob('report*.json*'):
        stamps.add(f.name)
    return len(stamps) if stamps else (1 if any(d.iterdir()) else 0)


def main():
    arbiter = load_ledger(FENIXD / '.fenix' / 'arbiter_ledger.jsonl')
    dispute = load_ledger(FENIXD / '.fenix' / 'dispute_audits.jsonl')
    admin = load_ledger(FENIXD / '.fenix' / 'admin_alerts_archive.jsonl')

    # 交付路径 → 出现过该路径的全部 spec（下游触碰分析）
    path_owners = defaultdict(list)
    entries = []
    spec_dirs = sorted(p for p in ARCHIVE.iterdir() if p.is_dir())
    for sd in spec_dirs:
        name = re.sub(r'^\d{4}-\d{2}-\d{2}-', '', sd.name)
        date = sd.name[:10]
        rep = parse_report(sd)
        caps = parse_caps(sd)
        paths = parse_deliverables(sd)
        prefix = name.split('-')[0]  # add/fix/evo/refactor/remove...
        entries.append({
            'name': name,
            'dir': sd.name,
            'date': date,
            'prefix': prefix,
            'report': rep,
            'caps': caps,
            'deliverables': paths,
            'run_count': count_runs(name),
            'verify_rounds': verify_rounds(name),
            'arbiter': arbiter.get(name, []),
            'dispute': dispute.get(name, []),
            'admin': admin.get(name, []),
            'project': 'fenixd',
        })
        for p in paths:
            path_owners[p].append(name)

    # 下游触碰：存在更晚归档的 spec 共享交付路径
    date_of = {e['name']: e['date'] for e in entries}
    for e in entries:
        later = set()
        for p in e['deliverables']:
            for owner in path_owners.get(p, []):
                if owner != e['name'] and date_of.get(owner, '') > e['date']:
                    later.add(owner)
        e['downstream_touch'] = len(later)

    # 汇总分类信号
    for e in entries:
        rep = e['report'] or {}
        signals = set()
        for src in ('arbiter', 'dispute', 'admin'):
            for r in e[src]:
                st = str(r.get('signal_type', ''))
                if st:
                    signals.add(st)
        e['adjudication_signals'] = sorted(signals)
        e['adjudication_n'] = len(e['arbiter']) + len(e['dispute']) + len(e['admin'])
        e['env_blocked'] = any('env' in s for s in e['adjudication_signals'])
        e['rework'] = bool(
            (rep.get('failed') or 0) > 0
            or (rep.get('product_bug') or 0) > 0
            or (rep.get('n_conclusions') or 0) > 1
            or e['run_count'] >= 3
        )
        e['greenfield'] = e['caps']['new_caps'] > e['caps']['mod_caps'] and e['prefix'] == 'add'
        e['final_pass'] = rep.get('verdict') == 'pass' if rep else False

    OUT.write_text(json.dumps(entries, ensure_ascii=False, indent=1))
    # 摘要
    n = len(entries)
    passed = sum(1 for e in entries if e['final_pass'])
    rework = sum(1 for e in entries if e['rework'])
    adj = sum(1 for e in entries if e['adjudication_n'] > 0)
    envb = sum(1 for e in entries if e['env_blocked'])
    green = sum(1 for e in entries if e['greenfield'])
    dt = sum(1 for e in entries if e['downstream_touch'] > 0)
    print(f'扫描完成: {n} 条 → {OUT.name}')
    print(f'终局通过={passed}  rework信号={rework}  有裁决记录={adj}  其中env_blocked={envb}  greenfield形态={green}  有下游触碰={dt}')
    from collections import Counter
    print('前缀分布:', dict(Counter(e['prefix'] for e in entries)))


if __name__ == '__main__':
    sys.exit(main())
