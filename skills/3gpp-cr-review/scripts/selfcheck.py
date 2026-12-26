#!/usr/bin/env python3
"""一条命令回答："这个包现在能不能用？不能用的话下一步做什么？"

设计目标：拿到包的人不需要读任何文档。跑这一条，全绿就能直接审 CR；
有任何一项红，它自己会给出唯一要执行的下一条命令。

    python -m selfcheck               # 环境 + 包完整性 + 规则一致性 + 三套自检
    python -m selfcheck --fast        # 不跑三套自检（只想快速看环境有没有缺）
    python -m selfcheck --install     # 缺 lxml 时自动 pip install -r requirements.txt 后复检

退出码：0 可用；1 有必须先处理的问题。
"""
import argparse
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:  # 允许不带 PYTHONPATH、在任意目录运行
    sys.path.insert(0, str(HERE))
RESULTS = []


def add(name, ok, fix='', detail=''):
    RESULTS.append({'name': name, 'ok': bool(ok), 'fix': '' if ok else fix, 'detail': str(detail)})
    print(('PASS  ' if ok else 'FAIL  ') + name)
    if ok and detail:
        print(f'      {detail}')
    elif not ok:
        print(f'      → {fix}')
        if detail:
            print(f'      ({detail})')
    sys.stdout.flush()
    return ok


def check_python():
    v = sys.version_info
    need = (3, 9)
    return add('Python 版本 ≥ 3.9', v[:2] >= need,
               '装 Python 3.9 或更新版本，再用它重跑本命令', f'当前 {v.major}.{v.minor}.{v.micro}')


def import_or_install(module, install):
    try:
        return importlib.import_module(module), ''
    except Exception as exc:  # lxml 的导入错误可能是 ImportError 或 OSError（缺 DLL）
        first = f'{type(exc).__name__}: {exc}'.splitlines()[0]
        if install:
            if sys.prefix == sys.base_prefix:
                return None, '请在虚拟环境运行 --install，或先选用已包含 lxml 的 Python。'
            print(f'      正在安装依赖：{sys.executable} -m pip install -r requirements.txt')
            try:
                proc = subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(ROOT / 'requirements.txt')],
                                      capture_output=True, text=True, encoding='utf-8', errors='replace',
                                      timeout=90)
            except (OSError, subprocess.TimeoutExpired) as exc:
                return None, f'依赖安装失败：{exc}'
            if proc.returncode == 0:
                try:
                    return importlib.import_module(module), ''
                except Exception as exc2:
                    return None, f'安装后仍无法导入：{type(exc2).__name__}: {exc2}'.splitlines()[0]
            tail = ((proc.stderr or proc.stdout or '').strip().splitlines() or ['无输出'])[-1]
            return None, f'pip 安装失败（退出码 {proc.returncode}）：{tail}'
        return None, first


def check_lxml(install):
    mod, err = import_or_install('lxml', install)
    return add('依赖 lxml 可用', mod is not None,
               'python -m selfcheck --install   （或 pip install -r requirements.txt）', err)


def check_core(ok_lxml):
    """核心脚本要能导入，且关键入口还在——防止拿到的是半截包。"""
    if not ok_lxml:
        return add('核心脚本可导入', False, '先解决上一项 lxml，再重跑本命令', '跳过：缺 lxml')
    try:
        cr = importlib.import_module('cr_review')
        rp = importlib.import_module('render_plain')
    except Exception as exc:
        return add('核心脚本可导入', False, '包可能不完整或放错层级；重新解压整个包',
                   f'{type(exc).__name__}: {exc}'.splitlines()[0])
    need = [('cr_review', cr, ['compare', 'auto_checks', 'check_record', 'main']),
            ('render_plain', rp, ['build_draft', 'render_html', 'lint', 'main'])]
    missing = [f'{m}.{fn}' for m, mod, fns in need for fn in fns if not hasattr(mod, fn)]
    return add('核心脚本可导入', not missing, '包版本不匹配：重新解压整个包，不要混用旧文件', missing)


def check_manifest():
    try:
        import make_manifest as mm
    except Exception as exc:
        return add('包完整性与清单一致', False, '包可能不完整；重新解压整个包',
                   f'无法导入 make_manifest：{exc}')
    if not mm.OUT.is_file():
        return add('包完整性与清单一致', False, '清单缺失；确认拿到的是完整 zip（应含 package-manifest.json）',
                   '没有 package-manifest.json')
    old = json.loads(mm.OUT.read_text('utf-8'))
    old_map = {f['path']: f['sha256'] for f in old.get('files', [])}
    new_map = {f['path']: f['sha256'] for f in mm.build()['files']}
    added = sorted(set(new_map) - set(old_map))
    removed = sorted(set(old_map) - set(new_map))
    changed = sorted(k for k in set(old_map) & set(new_map) if old_map[k] != new_map[k])
    detail = ''
    if added or removed or changed:
        detail = '；'.join(x for x in (
            f'多出 {len(added)} 个' if added else '',
            f'缺少 {len(removed)} 个' if removed else '',
            f'内容被改 {len(changed)} 个' if changed else '') if x)
    return add('包完整性与清单一致', not (removed or changed) and not added,
               '有人改过这个包；确认来源后重新解压干净的副本，别在被改过的包上审 CR', detail)


def check_rules():
    try:
        rules = json.loads((ROOT / 'references/rules.json').read_text('utf-8'))
        groups = json.loads((ROOT / 'references/check-groups.json').read_text('utf-8'))
    except Exception as exc:
        return add('规则表可读且 204 条映射唯一', False, '包不完整；重新解压整个包',
                   f'{type(exc).__name__}: {exc}'.splitlines()[0])
    problems = []
    rid = [r['id'] for r in rules.get('rules', [])]
    if len(rid) != len(set(rid)):
        problems.append('规则 id 有重复')
    glist = groups.get('groups', [])
    if len(glist) != 24:
        problems.append(f'检查组数量为 {len(glist)}，应为 24')
    seen = [r for g in glist for r in g.get('rules', [])]
    dup = sorted({r for r in seen if seen.count(r) > 1})
    if dup:
        problems.append(f'被多个组重复覆盖：{", ".join(dup[:5])}')
    # 137 条由 24 组承接，67 条列入 reference 参考块（本身不构成独立要求），合起来必须正好覆盖全部 204 条
    ref = set(groups.get('reference', {}).get('rules', []))
    both = sorted(ref & set(seen))
    if both:
        problems.append(f'既在组里又在参考块里：{", ".join(both[:5])}')
    uncovered = sorted(set(rid) - set(seen) - ref)
    if uncovered:
        problems.append(f'既没有组也没有参考块：{", ".join(uncovered[:5])}')
    unknown = sorted((set(seen) | ref) - set(rid))
    if unknown:
        problems.append(f'引用了不存在的规则：{", ".join(unknown[:5])}')
    hb = rules.get('handbook', '')
    if groups.get('catalog_handbook') and hb and groups['catalog_handbook'] != hb:
        problems.append(f'两份文件 handbook 版本不一致：{hb} / {groups["catalog_handbook"]}')
    return add(f'规则表可读且映射唯一（{hb or "版本未记录"}）', not problems,
               '规则文件被改坏了；重新解压整个包',
               '；'.join(problems) if problems else f'24 组承接 {len(set(seen))} 条 + 参考块 {len(ref)} 条 = {len(rid)} 条')


def check_writable():
    try:
        with tempfile.NamedTemporaryFile(prefix='selfcheck-', suffix='.tmp', delete=True) as fh:
            fh.write(b'ok')
        return add('可写临时目录', True, '')
    except Exception as exc:
        return add('可写临时目录', False, '检查系统临时目录权限，或设置 TMPDIR / TEMP 指向可写目录',
                   f'{type(exc).__name__}: {exc}'.splitlines()[0])


def run_tests(names):
    """三套自检是"可用"的定义本身：只跑它们，不猜。"""
    if not names:
        print('SKIP  三套回归测试（--fast 或前置项未通过）')
        return None
    env = {'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONPATH': str(HERE),
           **{k: v for k, v in __import__('os').environ.items() if k not in {'PYTHONPATH'}}}
    totals, failed = {}, []
    for name in names:
        proc = subprocess.run([sys.executable, '-m', name], capture_output=True, text=True,
                              encoding='utf-8', errors='replace', cwd=str(HERE), env=env)
        summary = ''
        out = proc.stdout or ''
        m = re.search(r'"checks_passed"\s*:\s*(\d+)', out)
        f = re.search(r'"checks_failed"\s*:\s*(\d+)', out)
        if m:
            summary = f'{m.group(1)} 通过'
            if f and int(f.group(1)):
                failed.append(f'{name}: {f.group(1)} 项失败')
        if proc.returncode != 0 and not (f and int(f.group(1))):
            failed.append(f'{name}: 退出码 {proc.returncode}')
            tail = ((proc.stderr or out).strip().splitlines() or ['无输出'])[-1]
            summary = tail
        totals[name] = summary or '已运行'
        print(f'      {name}: {totals[name]}')
        sys.stdout.flush()

    detail = '；'.join(f'{k} = {v}' for k, v in totals.items())
    return add('三套自检通过', not failed, '自检失败说明包有问题；重新解压干净的副本，不要继续审 CR',
               detail if not failed else '；'.join(failed))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fast', action='store_true', help='跳过三套自检')
    ap.add_argument('--install', action='store_true', help='缺 lxml 时自动安装依赖后复检')
    ap.add_argument('--json', metavar='PATH', help='把逐项结果写成 JSON')
    a = ap.parse_args()

    print(f'包目录：{ROOT}\n')
    ok_py = check_python()
    ok_lxml = check_lxml(a.install) if ok_py else False
    ok_core = check_core(ok_lxml)
    ok_manifest = check_manifest()
    ok_rules = check_rules()
    ok_write = check_writable()
    ok_tests = run_tests([] if (a.fast or not (ok_lxml and ok_core)) else
                         ['test_cr_review', 'test_render_plain', 'test_make_manifest'])

    blocking = [r for r in RESULTS if not r['ok']]
    if blocking:
        print(f'\n结论：还不能用，先处理 {len(blocking)} 项：')
        for r in blocking:
            print(f'  - {r["name"]}：{r["fix"]}')
    else:
        print('\n结论：基础检查通过（回归已跳过）。' if a.fast else '\n结论：可用。按 SKILL.md 的流程审查 CR。')
    if a.json:
        Path(a.json).write_text(json.dumps({'usable': not blocking, 'checks': RESULTS},
                                           ensure_ascii=False, indent=2) + '\n', 'utf-8')
    return 0 if not blocking else 1


if __name__ == '__main__':
    sys.exit(main())
