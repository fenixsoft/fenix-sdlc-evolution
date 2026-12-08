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

输出: data/path2/longlist.json（归档全部 spec 的候选条目 + 分类信号；条数随归档规模增长，
实际规模以运行时 stdout 摘要行为准）
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

FENIXD = Path('/root/fenixd')
ARCHIVE = FENIXD / 'spec' / 'archive'
OUT = Path(__file__).resolve().parent / 'longlist.json'

REPORT_CONCLUSION = re.compile(r'##+ 结论：(.+)')
REPORT_STATUS = re.compile(r'\*\*状态[:：]\s*([^*]+?)\s*(?:—.*)?\*\*')
def COUNT(label):
    return re.compile(r'\|\s*' + label + r'\s*\|\s*(\d+)\s*\|')
# 贪婪 .+ + 固定 10 位 epoch：spec 名可自带数字尾段（如 add-architect-agent-1789628607、
# evo-merge-back-wip-overlap-gate-575976），非贪婪会把名称尾段截走当 epoch，
# 派发轮数归属到截短名称上（真实 spec 的 run_count 恒 0）。epoch 取文件名最后一段 10 位数字。
RUN_FILE = re.compile(r'^(?P<spec>.+)-\d{10}(?:-\d+)?\.jsonl$')
# 结论行中的失败/否定形态：Python 子串语义下 '通过' in '未通过' 为 True，判定必须先于 pass 分支
NEGATIVE_FORMS = ('未通过', '未全部通过', '未能通过', '❌')


def parse_report(spec_dir):
    """终局验证报告 → {verdict, status, passed, failed, errors, product_bug, reports}"""
    rp = spec_dir / 'verification-report.md'
    if not rp.exists():
        return None
    text = rp.read_text(encoding='utf-8', errors='ignore')
    conclusions = REPORT_CONCLUSION.findall(text)
    statuses = REPORT_STATUS.findall(text)
    # 否定感知判定：先匹配失败形态（含否定词判 fail；env 相关否定落 env），再匹配 ✅/通过 判 pass，
    # 避免「❌ N 场景未通过」这类结论因「通过」子串命中被误判为 pass
    last = conclusions[-1] if conclusions else ''
    if not conclusions:
        verdict = 'unknown'
    elif any(w in last for w in NEGATIVE_FORMS):
        verdict = 'env' if '环境' in last else 'fail'
    elif '✅' in last or '通过' in last:
        verdict = 'pass'
    elif any('环境' in c for c in conclusions):
        verdict = 'env'
    else:
        verdict = 'fail'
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
        # sorted 去重截断：set 迭代序随 PYTHONHASHSEED 逐进程漂移，截断子集必须确定性
        hits = sorted(set(re.findall(r'`((?:core|bin|docs|agents|spec|tests)/[^`\s]+)`', text)))[:20]
        if not hits:
            # 顶层目录白名单是 fenixd 顶层源码目录的硬编码快照（非动态生成：fenixd 顶层
            # 混有 dist/__pycache__/vendor 等杂项，动态拼分支会把垃圾路径采进交付域），
            # 新增顶层目录（如 evaluation/、data/）的存量交付路径会漏采；整体命中 0 条时
            # 告警暴露，避免 downstream_touch 静默失真。
            print(f'警告: {spec_dir.name} 无 Deliverables 声明段，且顶层目录兜底清单'
                  f'（core|bin|docs|agents|spec|tests）命中 0 条，存量交付路径可能漏采', file=sys.stderr)
        return hits
    paths = re.findall(r'-\s*path:\s*(\S+)', m.group(1))
    return [p for p in paths if not p.startswith(('.fenix/', '~/'))]


def derive_signal(rec):
    """dispute_audits 记录不带 signal_type/type 字段：从 verdicts/reasoning 文本归纳信号。
    含 env 关键词（'环境'/'env'）→ 'env'（供下游 env_blocked 判定）；归纳不出返回空串，
    由调用方以 kind 值占位参与信号集合。只扫 reasoning/verdicts，不扫 diff（代码差异会引入无关命中）。"""
    parts = [str(rec.get('reasoning', ''))]
    for v in rec.get('verdicts') or []:
        if isinstance(v, dict):
            parts.append(str(v.get('verdict', '')))
            parts.append(str(v.get('reasoning', '')))
    text = ' '.join(parts)
    return 'env' if ('环境' in text or 'env' in text) else ''


def load_ledger(path, spec_field='spec', signal_fallback=False):
    """台账 jsonl → spec_name → [records]

    signal_fallback：记录缺 signal_type/type 时以 derive_signal 归纳，归纳不出用 kind 值占位，
    保证争议终审信号不静默丢弃。仅 dispute 源启用；arbiter/admin 记录自带 signal_type，不受影响。
    """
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
            signal = rec.get('signal_type', rec.get('type', ''))
            if signal_fallback and not signal:
                signal = derive_signal(rec) or rec.get('kind', '')
            table[spec].append({
                'kind': rec.get('kind', ''),
                'signal_type': signal,
                'severity': rec.get('severity', ''),
                'created': rec.get('created', rec.get('time', '')),
            })
    return table


def count_runs(spec, runs_index):
    """runs/archive 中该 spec 的派发轮数（main 预建 {spec: count} 索引后查表）"""
    return runs_index.get(spec, 0)


def verify_rounds(spec):
    """verify-progress/<spec>/ 下的验证产物轮次（report 文件名去重，.bak 备份副本不计轮）"""
    d = FENIXD / '.fenix' / 'verify-progress' / spec
    if not d.exists():
        return 0
    stamps = set()
    # glob 收窄到 *.json 排除备份：report.json.bak 是上一份报告的备份副本（如
    # fix-mobile-touch-disclosure），不是独立验证轮次，计轮会虚增 verify_rounds 扭曲
    # select30 分层；真实多轮形态是 report.json + report-verify-<spec>-<epoch>-*.json，
    # 均 .json 结尾，计数不受影响。文件名去重保留：嵌套目录同名 report.json 只计一轮。
    for f in d.rglob('report*.json'):
        stamps.add(f.name)
    return len(stamps) if stamps else (1 if any(d.iterdir()) else 0)


def main():
    global FENIXD, ARCHIVE
    ap = argparse.ArgumentParser(description='扫描 fenixd SPEC 归档，生成 Path 2 重放候选长名单')
    ap.add_argument('--fenixd-root', default=str(FENIXD), help='fenixd 仓库根目录（默认 %(default)s）')
    args = ap.parse_args()
    FENIXD = Path(args.fenixd_root).resolve()
    ARCHIVE = FENIXD / 'spec' / 'archive'
    if not ARCHIVE.is_dir():
        raise SystemExit(f'归档目录不存在: {ARCHIVE}（--fenixd-root={args.fenixd_root}）')
    arbiter = load_ledger(FENIXD / '.fenix' / 'arbiter_ledger.jsonl')
    dispute = load_ledger(FENIXD / '.fenix' / 'dispute_audits.jsonl', signal_fallback=True)
    admin = load_ledger(FENIXD / '.fenix' / 'admin_alerts_archive.jsonl')

    # 一次遍历 runs/archive 建 {spec: 派发轮数} 索引，避免每个 spec 全量重扫目录（O(规格数 × 归档文件数)）
    runs_index = defaultdict(int)
    runs_dir = FENIXD / '.fenix' / 'runs' / 'archive'
    if runs_dir.exists():
        for f in runs_dir.iterdir():
            m = RUN_FILE.match(f.name)
            if m:
                runs_index[m.group('spec')] += 1

    # 交付路径 → 出现过该路径的全部 spec（下游触碰分析）
    path_owners = defaultdict(list)
    entries = []
    spec_dirs = sorted(p for p in ARCHIVE.iterdir() if p.is_dir())
    for sd in spec_dirs:
        # 单目录异常隔离：权限/扫描中途目录被移走等 IO 失败只告警跳过该目录，不放大为整轮扫描崩溃
        try:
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
                'run_count': count_runs(name, runs_index),
                'verify_rounds': verify_rounds(name),
                'arbiter': arbiter.get(name, []),
                'dispute': dispute.get(name, []),
                'admin': admin.get(name, []),
                'project': 'fenixd',
            })
            for p in paths:
                path_owners[p].append(name)
        except OSError as exc:
            print(f'警告: 跳过不可读的归档目录 {sd.name}: {exc}', file=sys.stderr)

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

    OUT.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding='utf-8')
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
    print('前缀分布:', dict(Counter(e['prefix'] for e in entries)))

    # 报告解析健康度：REPORT_CONCLUSION 只认「结论：」全角冒号、COUNT 依赖表格标签
    # 逐字相等，与 fenixd verify_report 渲染格式强耦合；格式漂移（半角冒号、标签改名）
    # 时 parse_report 不报错而是静默退化为 verdict=unknown / 计数全 None。统计占比并
    # 超阈值告警，使漂移可被发现。只走 stdout/stderr，不改 longlist.json 条目形态。
    rep_entries = [e for e in entries if e['report']]
    n_rep = len(rep_entries)
    if n_rep:
        n_unknown = sum(1 for e in rep_entries if e['report'].get('verdict') == 'unknown')
        n_countless = sum(1 for e in rep_entries
                          if all(e['report'].get(k) is None
                                 for k in ('passed', 'failed', 'errors', 'product_bug')))
        DEGRADE_THRESHOLD = 0.2
        print(f'报告解析: 有效={n_rep}  verdict=unknown={n_unknown}  计数全缺失={n_countless}')
        for label, cnt in (('verdict=unknown', n_unknown), ('计数全缺失', n_countless)):
            if cnt / n_rep > DEGRADE_THRESHOLD:
                print(f'警告: 报告解析疑似退化——{cnt}/{n_rep} 份 {label}'
                      f'（占比超阈值 {DEGRADE_THRESHOLD:.0%}），verify_report 渲染格式可能漂移，'
                      f'longlist 的 final_pass/rework 分类随之失真', file=sys.stderr)


if __name__ == '__main__':
    sys.exit(main())
