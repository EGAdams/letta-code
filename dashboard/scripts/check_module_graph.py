"""Follow every module a dashboard page loads, and refuse a release where one is missing, empty or not in Git.

    python3 scripts/check_module_graph.py                    this checkout: what Git's index holds, and what is on disk
    python3 scripts/check_module_graph.py --checkout DIR     the same for another checkout's dashboard folder
    python3 scripts/check_module_graph.py --rev REV          one commit, by its own content
    python3 scripts/check_module_graph.py --root DIR         a packaged copy, by what is on its disk

A module that exists only because somebody once compiled it here works on this machine and nowhere else: that is how
`conversation_latency_observer/dist/index.js` was missing from every clean checkout (2026-12-30). Git's copy is read
as Git holds it, never from the disk: an empty file can be staged under a good one. Nothing is written. Standard
library only.
"""
from __future__ import annotations

import argparse
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from typing import Protocol

DASHBOARD = Path(__file__).resolve().parents[1]
PAGES = ('dashboard.html', 'receptionist_training.html')

_SCRIPT = re.compile(r'<script\b([^>]*)>', re.I)
_SRC = re.compile(r'\bsrc\s*=\s*["\']([^"\']+)["\']', re.I)
_ELSEWHERE = re.compile(r'(?:[a-z][a-z0-9+.-]*:)?//|(?:data|blob):', re.I)

_TOKEN = re.compile(r'''(?P<space>\s+|//[^\n]*|/\*.*?\*/)|(?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')'''
                    r'''|(?P<word>[A-Za-z_$][\w$]*)|(?P<number>\d[\w.]*)''', re.S)
_REGEX = re.compile(r'/(?![*/])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*')
_TEMPLATE = re.compile(r'(?:\\.|[^`\\$]|\$(?!\{))*', re.S)
_BEFORE_REGEX = {'return', 'typeof', 'case', 'in', 'of', 'delete', 'void', 'throw', 'new', 'else', 'do', 'await', 'yield'}


def _tokens(source: str) -> list[tuple[str, str]]:
    """(kind, text) without spaces and comments. A string is a string whatever it holds; so is a plain template."""
    out: list[tuple[str, str]] = []
    braces: list[int] = []                        # one entry per open `${`: how many plain { are open inside it
    at = 0

    def template(start: int) -> int:
        """From just after ` or the } that closes a ${...}."""
        end = _TEMPLATE.match(source, start).end()
        whole = source[start - 1:start] == '`' and source[end:end + 1] == '`'
        out.append(('string' if whole else 'template', source[start:end]))
        if source[end:end + 2] == '${':
            braces.append(0)
            return end + 2
        return end + 1

    while at < len(source):
        found = _TOKEN.match(source, at)
        if found:
            if found.lastgroup == 'string':
                out.append(('string', found.group()[1:-1]))
            elif found.lastgroup != 'space':
                out.append((str(found.lastgroup), found.group()))
            at = found.end()
            continue
        char = source[at]
        if char == '`':
            at = template(at + 1)
            continue
        if char == '}' and braces and braces[-1] == 0:
            braces.pop()
            at = template(at + 1)
            continue
        if braces and char in '{}':
            braces[-1] += 1 if char == '{' else -1
        if char == '/':
            kind, text = out[-1] if out else ('', '')
            if not out or (kind == 'word' and text in _BEFORE_REGEX) or (kind == 'mark' and text not in ')]}'):
                regex = _REGEX.match(source, at)
                if regex:
                    out.append(('regex', ''))
                    at = regex.end()
                    continue
        out.append(('mark', char))
        at += 1
    return out


def imports(source: str) -> list[str]:
    """Every module this source names: import and export forms, and import() of a plain string or template."""
    tokens, names = _tokens(source), []
    for at, (kind, text) in enumerate(tokens):
        if kind != 'word' or text not in ('import', 'export') or (at and tokens[at - 1] == ('mark', '.')):
            continue
        after = tokens[at + 1:at + 3]
        if text == 'import' and after and after[0][0] == 'string':
            names.append(after[0][1])
        elif text == 'import' and len(after) == 2 and after[0] == ('mark', '(') and after[1][0] == 'string':
            if tokens[at + 3:at + 4] in ([('mark', ')')], [('mark', ',')]):
                names.append(after[1][1])
        elif after and (after[0] in (('mark', '{'), ('mark', '*')) or (text == 'import' and after[0][0] == 'word')):
            for step in range(at + 1, len(tokens) - 1):
                if tokens[step] == ('word', 'from') and tokens[step + 1][0] == 'string':
                    names.append(tokens[step + 1][1])
                    break
                if tokens[step][0] == 'mark' and tokens[step][1] not in '{},*':
                    break
                if tokens[step] == ('mark', '}') and tokens[step + 1] != ('word', 'from'):
                    break
    return names


def entries(html: str) -> list[str]:
    text = re.sub(r'<!--.*?-->', '', html, flags=re.S)
    found = (_SRC.search(tag) for tag in _SCRIPT.findall(text))
    return [m.group(1) for m in found if m and not _ELSEWHERE.match(m.group(1))]


class IRelease(Protocol):
    """A dashboard folder somewhere, by paths relative to it."""
    name: str

    def read(self, path: str) -> str | None:
        """The file's text, or None when this release does not hold it."""


class OnDisk:
    """IRelease: a folder."""

    def __init__(self, root: Path, name: str = 'on disk') -> None:
        self._root, self.name = root.resolve(), name

    def read(self, path: str) -> str | None:
        file = self._root / path
        return file.read_text(encoding='utf-8', errors='replace') if file.is_file() else None


class InGit:
    """IRelease: what Git holds for a dashboard folder, in its index or in one commit. Read-only."""

    def __init__(self, root: Path, rev: str = '') -> None:
        self._root, self.name = root.resolve(), f'in {rev}' if rev else 'in Git'
        listing = ['ls-tree', '-r', '-z', rev, '.'] if rev else ['ls-files', '-s', '-z', '.']
        self._blobs: dict[str, str] = {}
        for line in self._git(*listing).split(b'\0'):
            about, tab, path = line.partition(b'\t')
            if tab:
                self._blobs[path.decode()] = about.split()[2 if rev else 1].decode()

    def _git(self, *args: str) -> bytes:
        return subprocess.run(['git', '--no-optional-locks', '-C', str(self._root), *args], capture_output=True, check=True).stdout

    def read(self, path: str) -> str | None:
        blob = self._blobs.get(path)
        return self._git('cat-file', 'blob', blob).decode('utf-8', 'replace') if blob else None


def problems(release: IRelease, pages: tuple[str, ...] = PAGES) -> tuple[int, list[str]]:
    """(modules followed, what is wrong)."""
    wrong: list[str] = []
    seen: set[str] = set()
    waiting: list[tuple[str, str, str]] = []
    for page in pages:
        html = release.read(page)
        if html is None:
            wrong.append(f'{page}: the page itself is missing {release.name}')
        else:
            waiting += [('', url, page) for url in entries(html)]
    while waiting:
        folder, name, asked_by = waiting.pop()
        name = name.split('?')[0].split('#')[0]
        if _ELSEWHERE.match(name):
            continue
        if not name.startswith(('/', '.')) and asked_by not in pages:
            wrong.append(f'{asked_by} imports "{name}", which a browser cannot resolve')
            continue
        path = posixpath.normpath(name.lstrip('/') if name.startswith('/') else posixpath.join(folder, name))
        if path in seen:
            continue
        seen.add(path)
        source = release.read(path)
        if source is None:
            wrong.append(f'{path} is missing {release.name} (loaded by {asked_by})')
        elif not source.strip():
            wrong.append(f'{path} is empty {release.name} (loaded by {asked_by})')
        elif path.endswith(('.js', '.mjs')):
            waiting += [(posixpath.dirname(path), found, path) for found in imports(source)]
    return len(seen), sorted(wrong)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--checkout', type=Path, default=DASHBOARD, help='the dashboard folder of a Git checkout')
    which = parser.add_mutually_exclusive_group()
    which.add_argument('--rev', help='judge one commit of the checkout, not its index and disk')
    which.add_argument('--root', type=Path, help='a packaged dashboard folder; judged by its files, not by Git')
    args = parser.parse_args()
    if args.root:
        releases: list[IRelease] = [OnDisk(args.root)]
    elif args.rev:
        releases = [InGit(args.checkout, args.rev)]
    else:
        releases = [InGit(args.checkout), OnDisk(args.checkout)]
    failed = False
    for release in releases:
        count, wrong = problems(release)
        failed = failed or bool(wrong) or not count
        print(f'module graph {release.name}: {count} files followed, {len(wrong)} problem(s)')
        for line in wrong:
            print(f'  {line}')
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
