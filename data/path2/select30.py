#!/usr/bin/env python3
"""从 longlist.json 分层抽选 30 个重放任务。

分层（用户对齐标准：流畅/打回/人工裁决 + 下游触碰 + 近期优先 + 跨域分散）：
- R 组（rework，10）：终局通过但曾有失败场景或产品 Bug —— 重放修复循环
- A 组（adjudication，10）：带人工裁决/仲裁信号且终局通过 —— 归因校准集（ground truth）
- S 组（smooth，10）：绿地形态、一次通过、无裁决 —— 基线流畅重放

硬约束：有交付路径清单（快照钉扎+沙箱复制需要）；日期分散；交付路径域（顶层目录/二级目录）不聚类。
确定性：固定随机种子 42，输出含入选理由。
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
LONGLIST = HERE / 'longlist.json'
if not LONGLIST.exists():
    raise SystemExit('缺少 %s：请先运行 scan_archive.py 生成长名单' % LONGLIST)
try:
    with open(LONGLIST, encoding='utf-8') as f:
        E = json.load(f)
except json.JSONDecodeError as exc:
    raise SystemExit('%s 损坏（JSON 解析失败：%s），重新运行 scan_archive.py 可再生' % (LONGLIST, exc))
rng = random.Random(42)

def domains(e):
    out = set()
    for p in e['deliverables']:
        parts = p.split('/')
        out.add('/'.join(parts[:2]) if len(parts) > 1 else parts[0])
    return out

# 近期优先月份权重窗口（2026-09..2026-12）：窗外月份近期加分按 0 计，按月去重告警一次
MONTH_WEIGHTS = {'2026-09': 0, '2026-10': 1, '2026-11': 2, '2026-12': 3}
_warned_months = set()

def score_common(e):
    s = 0.0
    # 近期优先（2026-09=0 → 2026-12=3）；窗外月份记 0 并去重告警一次
    month = e['date'][:7]
    if month not in MONTH_WEIGHTS and month not in _warned_months:
        _warned_months.add(month)
        print('警告: 近期优先月份权重表未覆盖 %s，该月条目近期加分按 0 计' % month, file=sys.stderr)
    s += MONTH_WEIGHTS.get(month, 0)
    # 下游触碰越多，回归闸门与蒸馏信号越有戏
    s += min(e['downstream_touch'], 5) * 0.3
    # 交付物数量适中（2–12：太小无回归面，太大重放贵）
    n = len(e['deliverables'])
    if 2 <= n <= 12:
        s += 1
    elif n > 12:
        s += max(0, 2 - (n - 12) * 0.1)
    # 有验证轮次产物
    s += min(e['verify_rounds'], 3) * 0.3
    return s

pool = [e for e in E if e['deliverables'] and e['final_pass']]
picked = []
used_domains = Counter()

def diversity_ok(e, max_per_domain=3):
    return all(used_domains[d] < max_per_domain for d in domains(e))

def take(cands, k, tag, reason_key):
    # 按 id 判重：picked 是 dict 列表，值相等会把内容相同的两条不同记录误判为已选
    picked_ids = {id(e) for e in picked}
    cands = [e for e in cands if id(e) not in picked_ids]
    cands.sort(key=lambda e: (-score_common(e) - e[reason_key] * 2, rng.random()))
    out = []
    for e in cands:
        if len(out) >= k:
            break
        if not diversity_ok(e):  # 循环内复查：先选条目已占用域额度，防止同域突破每域 3 条
            continue
        out.append(e)
        for d in domains(e):
            used_domains[d] += 1
    for e in out:
        e['group'] = tag
    picked.extend(out)
    return out

# R 组：rework 权重 = 产品Bug*3 + 失败*2 + 验证轮次
for e in pool:
    rep = e['report'] or {}
    e['_rw'] = (rep.get('product_bug') or 0) * 3 + (rep.get('failed') or 0) * 2 + min(e['verify_rounds'], 4)
gR = take([e for e in pool if e['rework']], 10, 'R', '_rw')

# A 组：裁决权重 = 裁决记录数，信号类型多样性（每类最多 2 个）
signal_used = Counter()
gA = []
picked_ids = {id(e) for e in picked}
cands = sorted([e for e in pool if e['adjudication_n'] > 0 and id(e) not in picked_ids],
               key=lambda e: (-e['adjudication_n'], rng.random()))
for e in cands:
    if len(gA) >= 10:
        break
    sig = e['adjudication_signals'][0] if e['adjudication_signals'] else 'unknown'
    if signal_used[sig] >= 2:
        continue
    if not diversity_ok(e):
        continue
    gA.append(e)
    signal_used[sig] += 1
    for d in domains(e):
        used_domains[d] += 1
    e['group'] = 'A'
picked.extend(gA)

# S 组：平滑权重 = 绿地 + 验证轮次少（一次过）
for e in pool:
    e['_sm'] = (2 if e['greenfield'] else 0) + (1 if e['verify_rounds'] <= 1 else 0) + (1 if not e['adjudication_n'] else 0)
gS = take([e for e in pool if not e['adjudication_n'] and not e['rework']], 10, 'S', '_sm')

# 兜底：不足则从剩余池补
for tag, cond in (('S', lambda e: not e['adjudication_n'] and not e['rework']), ('A', lambda e: True)):
    while sum(1 for e in picked if e['group'] == tag) < 10:
        picked_ids = {id(e) for e in picked}
        rest = [e for e in pool if cond(e) and id(e) not in picked_ids and diversity_ok(e)]
        if not rest:
            break
        rest.sort(key=lambda e: (-score_common(e), rng.random()))
        e = rest[0]
        e['group'] = tag
        e['fallback'] = True  # 兜底填充标记：非正常路径入组（A 组兜底允许无裁决信号条目）
        picked.append(e)
        for d in domains(e):
            used_domains[d] += 1

order = {'R': 0, 'A': 1, 'S': 2}
picked.sort(key=lambda e: (order[e['group']], e['date']))
out = [{
    'group': e['group'], 'name': e['name'], 'dir': e['dir'], 'date': e['date'],
    'prefix': e['prefix'],
    'report': e['report'], 'caps': e['caps'],
    'deliverables': e['deliverables'], 'downstream_touch': e['downstream_touch'],
    'verify_rounds': e['verify_rounds'],
    'adjudication_signals': e['adjudication_signals'], 'adjudication_n': e['adjudication_n'],
    'fallback': e.get('fallback', False),
    'pick_reason': ('失败场景=%s 产品Bug=%s 验证轮=%s' % ((e['report'] or {}).get('failed'), (e['report'] or {}).get('product_bug'), e['verify_rounds']) if e['group'] == 'R'
                    else ('兜底填充 signals=%s n=%s' % (','.join(e['adjudication_signals'][:3]) or '无', e['adjudication_n']) if e.get('fallback')
                          else '裁决信号=%s n=%s' % (','.join(e['adjudication_signals'][:3]), e['adjudication_n'])) if e['group'] == 'A'
                    else '绿地=%s 验证轮=%s 下游=%s' % (e['greenfield'], e['verify_rounds'], e['downstream_touch'])),
} for e in picked]
(HERE / 'selected30.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
print('入选 %d 条：R=%d A=%d S=%d' % (len(out), len(gR), len(gA), sum(1 for e in picked if e['group'] == 'S')))
print('域分布 top10:', used_domains.most_common(10))
print('月份分布:', dict(Counter(e['date'][:7] for e in picked)))
for e in out:
    print(f"[{e['group']}] {e['date']} {e['name']} — {e['pick_reason']}")
