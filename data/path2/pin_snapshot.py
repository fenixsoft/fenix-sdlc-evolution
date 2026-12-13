#!/usr/bin/env python3
"""为 30 个选中 SPEC 解析快照锚点（患者提交 + 交付路径前态 + 知识快照）。

协议（docs/protocol.md 详述）：
- 患者（patient）= SPEC 合并提交 M 的父提交 P：git 历史完整，冷启动重放在 P 检出
- 外科医生（surgeon）= 当前 fenixd 检出（钉扎 commit）+ 消融臂补丁
- 前态：每个交付路径在 P 的 blob（null = SPEC 新增文件）
- 知识快照：P 上 spec/knowledge/ 全目录清单（重放环境用 P 期知识态）
- 重放轮数信号：同名 merge implementer branch 提交数（恢复 run_count 死信号）
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FENIXD = Path('/root/fenixd')


def git(*args, cwd=None, check=False):
    r = subprocess.run(['git'] + list(args), cwd=cwd or FENIXD, capture_output=True, text=True)
    if r.returncode != 0:
        if check:
            # 区分「命令失败」与「结果为空」：关键查询失败时 stderr 留痕，返回值契约不变
            print('警告: git %s 失败(rc=%d): %s' % (' '.join(args), r.returncode, r.stderr.strip()), file=sys.stderr)
        return ''
    return r.stdout.strip()


def is_spec_merge_branch(subject, spec):
    """subject 是否命中本 spec 的 merge implementer branch（fenix/<spec>-<单段数字>）。

    按 subject 拆出 fenix/ 之后的分支名后整体精确比对：分支后缀只允许一段数字。
    不用可选双段数字（(?:-\\d+)?）——那会把名为 <spec>-<纯数字> 的前缀兄弟 spec
    的分支（如 <spec>-575976-1789674928）并入本 spec，merges[0] 锚到兄弟更早的
    merge 提交，患者锚点与 replay_rounds 静默错位。
    """
    branch = subject.rsplit('fenix/', 1)[-1]
    return re.fullmatch(re.escape(spec) + r'-\d+', branch) is not None


def merge_commits(spec):
    """该 spec 的全部 merge implementer branch 提交（最早在前）"""
    # --fixed-strings 按字面初筛（与 130 行兜底路径口径归一）：--grep 默认按正则解释，
    # spec 名含 . + 等元字符时会漏配该 spec 的真实 merge 提交；字面匹配仍是子串语义，
    # 会混入以 <spec>- 为前缀的兄弟 spec（如 add-xxx-ui-*），
    # 这里按分支段正则后过滤：fenix/<spec>- 后必须紧跟数字并收尾，grep 只作初筛
    # check=True：git log 异常失败（仓库锁、对象库损坏等）时 stderr 留痕警告，
    # 避免「查询失败」被当「无 merge 提交」静默降级为 approximate/unresolvable
    out = git('log', '--all', '--format=%H %cI %s', '--fixed-strings',
              '--grep=merge implementer branch fenix/%s-' % spec, check=True)
    rows = []
    for line in out.splitlines():
        parts = line.split(' ', 2)
        if len(parts) == 3 and is_spec_merge_branch(parts[2], spec):
            rows.append({'commit': parts[0], 'date': parts[1], 'subject': parts[2]})
    rows.reverse()  # 最早在前
    return rows


# git 异常失败留痕（blob_at 的 rev-parse 与 ls_tree_at 的 ls-tree 共用）：(commit, 查询, rc, stderr)。
# 「路径不存在」（null=SPEC 新增契约）与「目录确实为空」（ls-tree rc=0 无输出）是正常语义，不计入
_GIT_QUERY_FAILURES = []


def blob_at(commit, path):
    """返回 path 在 commit 的 blob 哈希；None=该路径在患者提交不存在（SPEC 新增文件，契约不变）。

    git 进程异常失败（仓库锁、对象库损坏、not a git repository 等）返回值与「路径不存在」
    相同，会把前态静默误标为新增。--verify --quiet 下路径不存在=rc 1 且无任何输出（--quiet
    仅在 --verify 模式抑制报错），其余 rc!=0 必有 stderr，据此区分失败类型：异常失败累计
    留痕，main 收尾打印条数与样本，不中断主流程。
    """
    r = subprocess.run(['git', 'rev-parse', '--quiet', '--verify', f'{commit}:{path}'],
                       cwd=FENIXD, capture_output=True, text=True)
    if r.returncode != 0:
        if r.stderr.strip():
            # 非「路径不存在」语义的异常失败：留痕待排查，返回值契约不变
            _GIT_QUERY_FAILURES.append((commit, path, r.returncode, r.stderr.strip()))
        return None
    return r.stdout.strip() or None


def ls_tree_at(commit, *args):
    """git ls-tree <commit> [args] 的异常失败留痕版，返回 stdout（strip 后）。

    ls-tree 无「路径不存在」失败语义（不存在的路径 rc=0 且输出为空，属正常「目录为空」）；
    rc!=0 必为仓库级异常（仓库锁、对象库损坏等），沿用 git() 会把空串静默落为
    knowledge_tree=[]/knowledge_n=0/patient_tree_files=0，知识快照与患者树规模被低估且无留痕。
    复用 blob_at 的判别思路：rc!=0 且 stderr 非空时计入 _GIT_QUERY_FAILURES（与 rev-parse
    异常失败合并统计，main 收尾打印），返回值契约不变（正常路径输出逐字节不变）。
    """
    r = subprocess.run(['git', 'ls-tree', commit] + list(args), cwd=FENIXD, capture_output=True, text=True)
    if r.returncode != 0 and r.stderr.strip():
        _GIT_QUERY_FAILURES.append((commit, 'ls-tree ' + ' '.join(args), r.returncode, r.stderr.strip()))
    return r.stdout.strip()


def main():
    global FENIXD
    ap = argparse.ArgumentParser(description='为 30 个选中 SPEC 解析快照锚点')
    ap.add_argument('--fenixd-root', default=str(FENIXD), help='fenixd 仓库根目录（默认 %(default)s）')
    args = ap.parse_args()
    FENIXD = Path(args.fenixd_root).resolve()
    # selected30.json 由上游 select30.py 生成：缺失/损坏时给出可操作指引而非裸栈（对齐 select30.py 对 longlist.json 的守卫）
    sel_path = HERE / 'selected30.json'
    if not sel_path.exists():
        raise SystemExit('缺少 %s：请先运行 select30.py 生成本名单' % sel_path)
    try:
        sel = json.loads(sel_path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        raise SystemExit('%s 损坏（JSON 解析失败：%s），重新运行 select30.py 可再生' % (sel_path, exc))
    # 最小 schema 校验：上游 select30.py 输出结构漂移（顶层非列表/条目缺键）时，
    # 循环内 e['name']、e['deliverables'] 与收尾 group/name/dir/date 取值会裸栈 KeyError/TypeError，
    # 这里与上方 JSONDecodeError 守卫风格对齐，指明缺失键名并给出可再生指引
    # deliverables 元素非字符串同理：作 pre_state 字典键不可哈希会 TypeError 裸栈，
    # 且失败发生在大量 git 查询完成之后，浪费已做的工作，故在校验阶段即拦截
    if not isinstance(sel, list):
        raise SystemExit('%s 结构异常（顶层应为列表，实际为 %s），重新运行 select30.py 可再生'
                         % (sel_path, type(sel).__name__))
    for i, e in enumerate(sel):
        if not isinstance(e, dict):
            raise SystemExit('%s 条目 #%d 不是对象（实际为 %s），重新运行 select30.py 可再生'
                             % (sel_path, i, type(e).__name__))
        missing = [k for k in ('group', 'name', 'dir', 'date', 'deliverables') if k not in e]
        if missing:
            raise SystemExit('%s 条目 #%d（%s）缺少必需键 %s，重新运行 select30.py 可再生'
                             % (sel_path, i, e.get('name', '?'), '、'.join(missing)))
        if not isinstance(e['deliverables'], list):
            raise SystemExit('%s 条目 #%d（%s）deliverables 应为列表（实际为 %s），重新运行 select30.py 可再生'
                             % (sel_path, i, e.get('name', '?'), type(e['deliverables']).__name__))
        for j, p in enumerate(e['deliverables']):
            if not isinstance(p, str):
                raise SystemExit('%s 条目 #%d（%s）deliverables 元素 #%d 应为字符串（实际为 %s），重新运行 select30.py 可再生'
                                 % (sel_path, i, e.get('name', '?'), j, type(p).__name__))
    probe = subprocess.run(['git', 'rev-parse', '--git-dir'], cwd=FENIXD, capture_output=True, text=True)
    if probe.returncode != 0:
        print('错误: FENIXD 根 %s 不是可用的 git 仓库（git rev-parse --git-dir 失败）: %s'
              % (FENIXD, probe.stderr.strip()), file=sys.stderr)
        raise SystemExit(1)
    first = git('rev-list', '--max-parents=0', 'HEAD').splitlines()
    print('仓库根提交:', first)
    manifest = []
    for e in sel:
        spec = e['name']
        merges = merge_commits(spec)
        if not merges:
            # 兜底：取最早含 spec 名的提交的父提交（近似，标记 approximate）
            # --grep 按正则解释，spec 名含 . + 等元字符时初筛失真，这里按字面匹配（--fixed-strings）；
            # 与主路径同口径：format 带上 %s 后按分支段正则后过滤，排除以 <spec>- 为前缀的
            # 兄弟 spec 提交（spec 名是兄弟 spec 名前缀时字面初筛会混入，如 code-review 与
            # code-review-fix 并存），无候选则退化为 unresolvable，宁缺毋错锚
            # check=True：同 merge_commits，git log 异常失败留痕警告，不静默降级
            out = git('log', '--all', '--format=%H %cI %s', '--fixed-strings', '--grep=' + spec, check=True)
            cand = []
            for line in out.splitlines():
                parts = line.split(' ', 2)
                if len(parts) == 3 and is_spec_merge_branch(parts[2], spec):
                    cand.append((parts[0], parts[1]))
            if cand:
                # git log 默认新→旧排序，取末行=最早提交；anchor_date 与正常路径 schema 对齐
                c, anchor_date = cand[-1]
                parent = git('rev-parse', f'{c}^', check=True)
                entry = {'approximate': True, 'patient': parent, 'anchor_commit': c,
                         'anchor_date': anchor_date, 'merge_commits': [], 'replay_rounds': 0}
            else:
                entry = {'approximate': True, 'patient': None, 'anchor_commit': None,
                         'anchor_date': None, 'merge_commits': [], 'replay_rounds': 0,
                         'unresolvable': True}
        else:
            first_merge = merges[0]
            parent = git('rev-parse', f'{first_merge["commit"]}^', check=True)
            entry = {'approximate': False, 'patient': parent,
                     'anchor_commit': first_merge['commit'], 'anchor_date': first_merge['date'],
                     'merge_commits': merges, 'replay_rounds': len(merges)}
        # rev-parse 解析父提交失败时 git() 返回空串：统一置 patient=None 并归入 unresolvable，
        # 避免伪患者值落入 ok/approx/dead 三类之外、且 manifest 出现 "" 与 null 双形态
        if not entry.get('patient') and not entry.get('unresolvable'):
            entry['patient'] = None
            entry['unresolvable'] = True
        if entry.get('patient'):
            pre = {}
            for p in e['deliverables']:
                pre[p] = blob_at(entry['patient'], p)
            entry['pre_state'] = pre
            entry['knowledge_tree'] = [l for l in ls_tree_at(entry['patient'], '-r', '--name-only', '--', 'spec/knowledge').splitlines() if l]
            entry['knowledge_n'] = len(entry['knowledge_tree'])
            entry['patient_tree_files'] = len(ls_tree_at(entry['patient'], '-r', '--name-only').splitlines())
        manifest.append({**{k: e[k] for k in ('group', 'name', 'dir', 'date')}, **entry})
    (HERE / 'snapshot_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    ok = sum(1 for m in manifest if m.get('patient') and not m['approximate'])
    approx = sum(1 for m in manifest if m.get('approximate') and m.get('patient'))
    dead = sum(1 for m in manifest if m.get('unresolvable'))
    print('锚点解析: 精确=%d 近似=%d 失败=%d' % (ok, approx, dead))
    for m in manifest:
        flag = 'OK' if (not m['approximate'] and m.get('patient')) else ('~' if m.get('patient') else 'X')
        print(f"[{flag}] {m['group']} {m['name']} 患者={str(m.get('patient'))[:10]} 前态文件={len(m.get('pre_state', {}))} 重放轮={m['replay_rounds']} P期知识页={m.get('knowledge_n', '-')}")
    if _GIT_QUERY_FAILURES:
        print('警告: git 查询异常失败 %d 次（rev-parse/ls-tree），相关前态可能被误标为新增、'
              '知识快照与患者树规模可能被低估；样本: %s'
              % (len(_GIT_QUERY_FAILURES),
                 ' | '.join('%s:%s rc=%d %s' % (c, p, rc, msg.splitlines()[0])
                            for c, p, rc, msg in _GIT_QUERY_FAILURES[:3])), file=sys.stderr)


if __name__ == '__main__':
    main()
