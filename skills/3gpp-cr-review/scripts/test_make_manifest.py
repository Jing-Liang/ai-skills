#!/usr/bin/env python3
"""包清单与出包流程的自包含回归测试。

造一个假包目录（含 `__pycache__`、`.pyc`、`.log` 等不该进包的东西），覆盖：
清单收录范围、`--check` 的一致/新增/删除/改动判定、`build_zip` 的条目集合与顶层目录、
清单本身必须进包、非 zip 目标与已存在目标的拒绝、`--force` 覆盖、以及解压后重算哈希仍一致。

运行（模块方式，见 references/pitfalls.md）：
    python -m test_make_manifest            # 全绿则退出码 0
    python -m test_make_manifest --out result.json
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import make_manifest as mm

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append({'name': name, 'ok': bool(ok), 'detail': '' if ok else str(detail)})
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else '\n      ' + str(detail)))
    return ok


def make_fake_package(tmp):
    """最小假包：两个正常文件、一份 rules.json、以及四类不该进包的东西。"""
    root = Path(tmp) / 'fake-pkg'
    (root / 'scripts' / '__pycache__').mkdir(parents=True)
    (root / 'references').mkdir()
    (root / 'SKILL.md').write_text('# fake\n', 'utf-8')
    (root / 'scripts' / 'tool.py').write_text('print(1)\n', 'utf-8')
    (root / 'scripts' / 'tool.pyc').write_text('junk', 'utf-8')
    (root / 'scripts' / '__pycache__' / 'tool.cpython-311.pyc').write_text('junk', 'utf-8')
    (root / 'run.log').write_text('junk', 'utf-8')
    (root / '.DS_Store').write_text('junk', 'utf-8')
    sidecar = root / 'references' / 'rules.json.sidecar'
    sidecar.write_text('junk', 'utf-8')
    (root / 'references' / 'rules.json').write_text(
        json.dumps({'handbook': 'R2 Handbook 99/2099', 'rules': []}), 'utf-8')
    # 子进程要跑假包里的这份脚本副本，否则会去操作真实包
    shutil.copy2(Path(__file__).resolve().parent / 'make_manifest.py',
                 root / 'scripts' / 'make_manifest.py')
    return root



def with_root(root):
    """把模块的 ROOT/OUT 指到假包上，返回还原函数。"""
    old = (mm.ROOT, mm.OUT)
    mm.ROOT = root
    mm.OUT = root / 'package-manifest.json'
    return lambda: (mm.ROOT, mm.OUT, setattr(mm, 'ROOT', old[0]), setattr(mm, 'OUT', old[1]))


def run_cli(root, *args):
    """跑假包里的脚本副本，确认 --check / --zip 的退出码与参数联动。"""
    script = root / 'scripts' / 'make_manifest.py'
    proc = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True,
                          encoding='utf-8', errors='replace', cwd=str(root / 'scripts'),
                          env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    return proc.returncode, (proc.stdout or '') + (proc.stderr or '')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', help='把逐项结果写成 JSON')
    a = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix='mm-test-')
    try:
        root = make_fake_package(tmp)
        restore = with_root(root)
        try:
            # --- 清单收录范围 ---
            m = mm.build()
            paths = [f['path'] for f in m['files']]
            want = ['references/rules.json', 'scripts/make_manifest.py', 'scripts/tool.py', 'SKILL.md']
            check('清单收录正常文件', paths == want, paths)
            check('跳过 __pycache__/.pyc/.log/.DS_Store', not any(
                p.endswith(('.pyc', '.log')) or '__pycache__' in p or p.startswith('.') for p in paths), paths)
            check('跳过隐藏的旁挂副本', 'references/rules.json.sidecar' not in paths, paths)
            check('不登记清单自己', 'package-manifest.json' not in paths, paths)
            check('包名为目录名', m['package'] == 'fake-pkg', m['package'])
            check('读出 handbook 版本', m['bundled_handbook'] == 'R2 Handbook 99/2099', m['bundled_handbook'])
            check('file_count 与条目数一致', m['file_count'] == len(m['files']), m['file_count'])
            entry = next(f for f in m['files'] if f['path'] == 'SKILL.md')
            expect = sha256((root / 'SKILL.md').read_bytes()).hexdigest()
            check('哈希为真实内容哈希', entry['sha256'] == expect, entry)
            check('字节数为真实大小', entry['bytes'] == (root / 'SKILL.md').stat().st_size, entry)

            # --- --check 的无清单 / 一致 / 三类不一致 ---
            code, out = run_cli(root, '--check')
            check('缺清单时 --check 失败', code == 1 and '缺少 package-manifest.json' in out, (code, out))

            code, out = run_cli(root)
            check('默认调用写出清单', code == 0 and (root / 'package-manifest.json').is_file(), (code, out))
            code, out = run_cli(root, '--check')
            check('刚写完时 --check 一致', code == 0 and '一致' in out, (code, out))

            (root / 'extra.md').write_text('new\n', 'utf-8')
            code, out = run_cli(root, '--check')
            check('--check 报新增', code == 1 and '新增：extra.md' in out, (code, out))
            (root / 'extra.md').unlink()

            (root / 'SKILL.md').write_text('# fake v2\n', 'utf-8')
            code, out = run_cli(root, '--check')
            check('--check 报改动', code == 1 and '改动：SKILL.md' in out, (code, out))
            (root / 'SKILL.md').write_text('# fake\n', 'utf-8')

            (root / 'scripts' / 'tool.py').unlink()
            code, out = run_cli(root, '--check')
            check('--check 报删除', code == 1 and '删除：scripts/tool.py' in out, (code, out))
            (root / 'scripts' / 'tool.py').write_text('print(1)\n', 'utf-8')

            # --- 出包 ---
            dest = Path(tmp) / 'share' / 'fake-pkg.zip'
            code, out = run_cli(root, '--zip', str(dest))
            check('--zip 成功并建父目录', code == 0 and dest.is_file(), (code, out))
            with zipfile.ZipFile(dest) as zf:
                names = zf.namelist()
            check('zip 顶层为包名一层', {n.split('/')[0] for n in names} == {'fake-pkg'}, names)
            check('zip 含清单本身且唯一', sum(n.endswith('package-manifest.json') for n in names) == 1, names)
            check('zip 条目 = 清单文件 + 清单', sorted(names) == sorted(
                ['fake-pkg/package-manifest.json', 'fake-pkg/SKILL.md', 'fake-pkg/references/rules.json',
                 'fake-pkg/scripts/make_manifest.py', 'fake-pkg/scripts/tool.py']), names)
            check('zip 不含 .pyc/.log', not any(
                n.endswith(('.pyc', '.log')) or '__pycache__' in n for n in names), names)

            code, out = run_cli(root, '--zip', str(dest))
            check('已存在时拒绝覆盖', code == 1 and '已存在' in out, (code, out))
            code, out = run_cli(root, '--zip', str(dest), '--force')
            check('--force 覆盖成功', code == 0 and 'zip：' in out, (code, out))

            bad = Path(tmp) / 'share' / 'noext'
            code, out = run_cli(root, '--zip', str(bad))
            check('非 .zip 目标被拒', code == 1 and not bad.exists(), (code, out))
            check('拒绝时不留半成品', not list((Path(tmp) / 'share').glob('*.tmp')), 'tmp 残留')

            # --- 解压后重算哈希仍一致：这才是收货方跑 --check 的真实路径 ---
            unpacked = Path(tmp) / 'unpacked'
            with zipfile.ZipFile(dest) as zf:
                zf.extractall(unpacked)
            got = unpacked / 'fake-pkg'
            man = json.loads((got / 'package-manifest.json').read_text('utf-8'))
            mismatch = [f['path'] for f in man['files']
                        if sha256((got / f['path']).read_bytes()).hexdigest() != f['sha256']]
            check('解压后逐个文件哈希一致', not mismatch, mismatch)

            restore()
            code, out = run_cli(got, '--check')
            check('解压副本能跑 --check', code == 0 and '一致' in out, (code, out))
        finally:
            restore()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    failed = [r for r in RESULTS if not r['ok']]
    summary = {'checks_passed': len(RESULTS) - len(failed), 'checks_failed': len(failed)}
    print(json.dumps(summary, ensure_ascii=False))
    if a.out:
        Path(a.out).write_text(json.dumps({'summary': summary, 'checks': RESULTS},
                                          ensure_ascii=False, indent=2) + '\n', 'utf-8')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
