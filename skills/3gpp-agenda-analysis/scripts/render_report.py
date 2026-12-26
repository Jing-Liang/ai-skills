#!/usr/bin/env python3
"""Render DOCX using a host documents renderer or LibreOffice + pdftoppm."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def find_renderer() -> Path | None:
    home = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))
    candidates = sorted((home/'plugins/cache/openai-primary-runtime/documents').glob(
        '*/skills/documents/render_docx.py'))
    return candidates[-1] if candidates else None


def find_font() -> Path | None:
    candidates = [
        Path(os.environ.get('WINDIR', 'C:/Windows'))/'Fonts/simsun.ttc',
        Path('/Applications/Microsoft Word.app/Contents/Resources/DFonts/Simsun.ttc'),
        Path.home()/'Library/Fonts/Simsun.ttc',
        Path.home()/'Library/Fonts/simsun.ttc',
        Path.home()/'.local/share/fonts/simsun.ttc',
        Path('/usr/share/fonts/truetype/msttcorefonts/simsun.ttc'),
    ]
    return next((p for p in candidates if p.is_file()), None)


def expose_cjk_font(source: Path) -> None:
    executable = Path(sys.executable).resolve()
    if len(executable.parents) < 3:
        return
    target_dir = executable.parents[2]/'native/libreoffice-headless/libreoffice/LibreOfficeDev.app/Contents/Resources/fonts/truetype'
    if not target_dir.is_dir():
        return
    target = target_dir/source.name
    if target.exists():
        return
    if target.is_symlink():
        raise SystemExit(f'Refusing to replace broken font link: {target}')
    target.symlink_to(source)


def find_soffice() -> str | None:
    command = shutil.which('soffice') or shutil.which('libreoffice')
    if command:
        return command
    paths = [Path('/Applications/LibreOffice.app/Contents/MacOS/soffice')]
    for env_name in ('PROGRAMFILES', 'PROGRAMFILES(X86)'):
        if os.environ.get(env_name):
            paths.append(Path(os.environ[env_name])/'LibreOffice/program/soffice.exe')
    return next((str(p) for p in paths if p.is_file()), None)


def portable_render(report: Path, output: Path, soffice: str, pdftoppm: str,
                    keep_pdf: bool) -> None:
    with tempfile.TemporaryDirectory(prefix='3gpp-render-') as temp:
        profile = (Path(temp)/'lo-profile').as_uri()
        subprocess.run([soffice, f'-env:UserInstallation={profile}', '--headless',
                        '--convert-to', 'pdf', '--outdir', str(output), str(report)], check=True)
        pdf = output/(report.stem+'.pdf')
        if not pdf.is_file():
            raise SystemExit('LibreOffice returned without producing a PDF')
        subprocess.run([pdftoppm, '-png', '-r', '144', str(pdf), str(output/'page')], check=True)
        if not list(output.glob('page-*.png')):
            raise SystemExit('PDF conversion produced no page images')
        if not keep_pdf:
            pdf.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--renderer', type=Path, help='Host documents/render_docx.py')
    parser.add_argument('--font', type=Path, help='Installed CJK font; defaults to detected SimSun')
    parser.add_argument('--soffice', help='LibreOffice executable; selects the portable route')
    parser.add_argument('--pdftoppm', help='Poppler pdftoppm executable')
    parser.add_argument('--no-pdf', action='store_true')
    parser.add_argument('--verbose', action='store_true')
    args = parser.parse_args()
    report = args.report.resolve()
    if not report.is_file():
        raise SystemExit(f'Report not found: {report}')
    font = args.font or find_font()
    if font is None or not font.is_file():
        raise SystemExit('SimSun not found. Install a licensed SimSun font, or pass --font explicitly for preview. DOCX font names remain unchanged.')
    expose_cjk_font(font.resolve())
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    renderer = args.renderer or (None if args.soffice else find_renderer())
    if renderer:
        if not renderer.is_file():
            raise SystemExit(f'Renderer not found: {renderer}')
        command = [sys.executable, str(renderer), str(report), '--output_dir', str(output)]
        if not args.no_pdf:
            command.append('--emit_pdf')
        if args.verbose:
            command.append('--verbose')
        env = os.environ.copy()
        env.update(TMPDIR=tempfile.gettempdir(), TEMP=tempfile.gettempdir(), TMP=tempfile.gettempdir())
        return subprocess.run(command, env=env, check=False).returncode
    soffice = args.soffice or find_soffice()
    pdftoppm = args.pdftoppm or shutil.which('pdftoppm')
    if not soffice or not pdftoppm:
        raise SystemExit('Rendering requires a documents renderer or LibreOffice and Poppler. Pass --renderer, or --soffice and --pdftoppm. Generation/analysis scripts remain usable.')
    portable_render(report, output, soffice, pdftoppm, not args.no_pdf)
    print(f'Pages rendered to {output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
