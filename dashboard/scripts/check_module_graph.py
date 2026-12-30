"""Follow every module a dashboard page loads, and refuse a release where one is missing, empty or not in Git.

    python3 scripts/check_module_graph.py                 the tracked files of this checkout (what a release holds)
    python3 scripts/check_module_graph.py --root DIR      a packaged copy, by what is on its disk

A module that exists only because somebody once compiled it here works on this machine and nowhere else: that is how
`conversation_latency_observer/dist/index.js` was missing from every clean checkout (2026-12-30). Standard library only.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parents[1]
PAGES = ('dashboard.html', 'receptionist_training.html')

_COMMENT = re.compile(r'/\*.*?\*/|^\s*//[^\n]*', re.S | re.M)
_FROM = re.compile(r'''(?:^|[;}\n])\s*(?:import|export)\b[^'"`;]*?\bfrom\s*["']([^"']+)["']''')
_BARE = re.compile(r'''(?:^|[;}\n])\s*import\s*["']([^"']+)["']''')
_DYNAMIC = re.compile(r'''\bimport\(\s*["']([^"']+)["']\s*\)''')
_SCRIPT = re.compile(r'<script\b([^>]*)>', re.I)
_SRC = re.compile(r'\bsrc\s*=\s*["\']([^"\']+)["\']', re.I)


def imports(source: str) -> list[str]:
    text = _COMMENT.sub('', source)
    return [name for pattern in (_FROM, _BARE, _DYNAMIC) for name in pattern.findall(text)]


def entries(html: str) -> list[str]:
    text = re.sub(r'<!--.*?-->', '', html, flags=re.S)
    found = (_SRC.search(tag) for tag in _SCRIPT.findall(text))
    return [m.group(1) for m in found if m and not re.match(r'(?:[a-z]+:)?//', m.group(1), re.I)]


def tracked(root: Path) -> set[Path]:
    listed = subprocess.run(['git', '-C', str(root), 'ls-files', '-z', '.'], capture_output=True, check=True).stdout
    return {(root / name.decode()).resolve() for name in listed.split(b'\0') if name}


def problems(root: Path, held: set[Path] | None, pages: tuple[str, ...] = PAGES) -> tuple[int, list[str]]:
    """(modules followed, what is wrong). `held` is what the release holds; None means whatever is on disk."""
    root, wrong, seen = root.resolve(), [], set()
    waiting: list[tuple[Path, str, str]] = []
    for page in pages:
        if (root / page).is_file():
            waiting += [(root, url, page) for url in entries((root / page).read_text(encoding='utf-8'))]
        else:
            wrong.append(f'{page}: the page itself is missing')
    while waiting:
        folder, name, asked_by = waiting.pop()
        name = name.split('?')[0].split('#')[0]
        if re.match(r'(?:[a-z]+:)?//', name, re.I):
            continue
        if name.startswith('/'):
            path = root / name.lstrip('/')
        elif name.startswith('.') or folder == root:
            path = folder / name
        else:
            wrong.append(f'{asked_by} imports "{name}", which a browser cannot resolve')
            continue
        path = path.resolve()
        if path in seen:
            continue
        seen.add(path)
        shown = path.relative_to(root) if path.is_relative_to(root) else path
        if not path.is_file():
            wrong.append(f'{shown} is missing (loaded by {asked_by})')
        elif held is not None and path not in held:
            wrong.append(f'{shown} is on this disk but not in Git, so no release has it (loaded by {asked_by})')
        elif not path.read_text(encoding='utf-8').strip():
            wrong.append(f'{shown} is empty (loaded by {asked_by})')
        elif path.suffix in ('.js', '.mjs'):
            waiting += [(path.parent, found, str(shown)) for found in imports(path.read_text(encoding='utf-8'))]
    return len(seen), sorted(wrong)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, help='a packaged dashboard folder; judged by its files, not by Git')
    args = parser.parse_args()
    count, wrong = problems(args.root, None) if args.root else problems(DASHBOARD, tracked(DASHBOARD))
    for line in wrong:
        print(f'  {line}', file=sys.stderr)
    print(f'module graph: {count} files followed, {len(wrong)} problem(s)')
    return 1 if wrong or not count else 0


if __name__ == '__main__':
    raise SystemExit(main())
