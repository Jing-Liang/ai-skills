#!/usr/bin/env python3
"""刷新或核对 package-manifest.json：逐个文件记录真实 SHA-256。

用途：把包发给别人前确认"发出去的就是审过的这一份"；拿到别人的包时核对有没有被改过。
它证明完整性，**不证明** handbook 是最新版本，也不构成安装凭据。

    python -m make_manifest                     # 写 package-manifest.json
    python -m make_manifest --check             # 只比对，不写；不一致时退出码 1
    python -m make_manifest --zip ../share.zip  # 刷新清单并按清单打 zip（含清单本身）

清单不登记自己（无法自哈希），所以 `--zip` 会把 package-manifest.json 作为最后一个条目放进包内，
否则对方解压后跑 `--check` 会说"缺少清单"。
"""
import argparse
from hashlib import sha256
import json
from datetime import datetime, timezone
import os
from pathlib import Path
import stat as statmod
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'package-manifest.json'
SKIP_DIRS = {'__pycache__', '.git'}
SKIP_NAMES = {'package-manifest.json', '.bluework-install.json'}
HIDDEN = statmod.FILE_ATTRIBUTE_HIDDEN | statmod.FILE_ATTRIBUTE_SYSTEM


def is_hidden(p):
    """隐藏/系统属性的文件不算包内容。

    终端安全或加密客户端会在原文件旁留下隐藏副本（本机实测有 `*.docx.IPGSD`，内容与正本同哈希），
    这类文件不该进清单，也不该进 zip。
    """
    if p.name.startswith('.'):
        return True
    try:
        attrs = p.stat().st_file_attributes
    except (AttributeError, OSError):
        return False
    return bool(attrs & HIDDEN)


def files():
    for p in sorted(ROOT.rglob('*'), key=lambda path: (path.as_posix().casefold(), path.as_posix())):
        if not p.is_file() or p.is_symlink():
            continue
        rel = p.relative_to(ROOT)
        if set(rel.parts) & SKIP_DIRS or p.name in SKIP_NAMES or p.suffix.lower() in {'.pyc', '.log', '.ipgsd', '.sidecar'}:
            continue
        if is_hidden(p):
            continue
        yield rel.as_posix(), p


def digest(path):
    h = sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def build():
    entries = [{'path': rel, 'bytes': p.stat().st_size, 'sha256': digest(p)} for rel, p in files()]
    rules = ROOT / 'references/rules.json'
    handbook = ''
    if rules.is_file():
        try:
            doc = json.loads(rules.read_text('utf-8'))
            handbook = str(doc.get('handbook') or doc.get('version') or '')
        except Exception:
            handbook = ''
    return {
        'package': ROOT.name,
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'bundled_handbook': handbook,
        'file_count': len(entries),
        'scope': 'Hashes prove this copy is byte-identical to what was tested. '
                 'They do not prove the bundled handbook is the latest version.',
        'files': entries,
    }


def build_zip(dest, manifest, force=False):
    """按清单打包，顶层保留文件夹名，并把清单本身作为最后一个条目。不改动源目录。"""
    import zipfile
    dest = Path(dest).expanduser().resolve()
    if dest.suffix.lower() != '.zip':
        print(f'输出路径需要 .zip 结尾：{dest}', file=sys.stderr)
        return 1
    if dest.exists() and not force:
        print(f'已存在，未覆盖：{dest}\n换一个文件名，或确认要覆盖时加 --force', file=sys.stderr)
        return 1
    names = [f['path'] for f in manifest['files']] + [OUT.name]
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in names:
            source = ROOT / rel
            entry = zipfile.ZipInfo.from_file(source, f'{ROOT.name}/{rel}')
            entry.create_system = 3
            mode = 0o100755 if rel.endswith('.sh') else 0o100644
            entry.external_attr = mode << 16
            z.writestr(entry, source.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    print(f'zip：{dest}（{len(names)} 个条目，{dest.stat().st_size} 字节，顶层 {ROOT.name}/）')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='只核对，不写文件')
    ap.add_argument('--zip', metavar='PATH', help='刷新清单后按清单打一个 zip（含清单本身）')
    ap.add_argument('--force', action='store_true', help='允许覆盖已存在的 zip')
    a = ap.parse_args()

    current = build()
    if a.check:
        if not OUT.is_file():
            print('缺少 package-manifest.json；先跑 python -m make_manifest')
            return 1
        old = json.loads(OUT.read_text('utf-8'))
        old_map = {f['path']: f['sha256'] for f in old.get('files', [])}
        new_map = {f['path']: f['sha256'] for f in current['files']}
        added = sorted(set(new_map) - set(old_map))
        removed = sorted(set(old_map) - set(new_map))
        changed = sorted(k for k in set(old_map) & set(new_map) if old_map[k] != new_map[k])
        for label, items in (('新增', added), ('删除', removed), ('改动', changed)):
            for item in items:
                print(f'{label}：{item}')
        if not (added or removed or changed):
            print(f'一致：{current["file_count"]} 个文件，handbook {current["bundled_handbook"] or "未记录"}')
            return 0
        print('清单与磁盘不一致；确认是有意改动后跑 python -m make_manifest 刷新')
        return 1

    OUT.write_text(json.dumps(current, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(f'{OUT}：{current["file_count"]} 个文件，handbook {current["bundled_handbook"] or "未记录"}')
    if a.zip:
        return build_zip(a.zip, current, a.force)
    return 0


if __name__ == '__main__':
    sys.exit(main())
