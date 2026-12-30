"""The release, rollback and release-again blocks of RELEASE_MODULE_GATE.md, run as written on a small repository
that starts the way the live one does: the compiled files on disk, ignored by Git."""
import os
import re
import shutil
import subprocess

import pytest

from scripts.check_module_graph import DASHBOARD, PAGES, InGit, OnDisk, problems

OBSERVER = 'js/abstract/conversation_latency_observer'
BLOCKS = dict(re.findall(r'^```bash (\w+)\n(.*?)^```$', (DASHBOARD / 'RELEASE_MODULE_GATE.md').read_text(), re.S | re.M))


@pytest.fixture
def world(tmp_path):
    home = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t',
            'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t', 'REPO': str(tmp_path / 'repo'), 'BRANCH': 'gate',
            'KEEP': str(tmp_path / 'keep')}
    repo, dash = tmp_path / 'repo', tmp_path / 'repo/dashboard'

    def sh(script):
        return subprocess.run(['bash', '-c', script], cwd=repo, env=home, capture_output=True, text=True)

    (dash / OBSERVER / 'dist').mkdir(parents=True)
    (dash / 'scripts').mkdir()
    for page in PAGES:
        (dash / page).write_text(f'<script type="module" src="/{OBSERVER}/dist/index.js"></script>')
    (repo / '.gitignore').write_text('dist\n')
    (dash / OBSERVER / 'dist/index.js').write_text('export const live = 1;\n')
    assert sh('git init -q -b main . && git add . && git commit -qm old && git checkout -qb gate').returncode == 0
    (repo / '.gitignore').write_text(f'dist\n!dashboard/{OBSERVER}/dist/\n')
    (dash / OBSERVER / 'dist/index.js').write_text('export const built = 1;\n')
    shutil.copy(DASHBOARD / 'scripts/check_module_graph.py', dash / 'scripts')
    done = sh('git add . && git commit -qm gate && git checkout -q main')
    assert done.returncode == 0, done.stderr
    (dash / OBSERVER / 'dist').mkdir(parents=True, exist_ok=True)
    (dash / OBSERVER / 'dist/index.js').write_text('export const live = 1;\n')
    assert sh('git status --porcelain').stdout == ''
    return dash, sh


def test_release_rollback_and_release_again_never_leave_a_page_without_its_module(world):
    dash, sh = world
    module = dash / OBSERVER / 'dist/index.js'
    for step, text in (('release', 'built'), ('rollback', 'live'), ('again', 'built')):
        done = sh(BLOCKS[step])
        assert done.returncode == 0, (step, done.stdout, done.stderr)
        assert module.read_text() == f'export const {text} = 1;\n' and problems(OnDisk(dash))[1] == []
        assert sh('git status --porcelain').stdout == ''
    assert problems(InGit(dash))[1] == []


def test_going_back_with_git_alone_is_what_breaks_the_page(world):
    dash, sh = world
    assert sh(BLOCKS['release']).returncode == 0
    assert sh('git revert --no-edit -m 1 HEAD').returncode == 0
    assert 'is missing on disk' in problems(OnDisk(dash))[1][0]


def test_a_release_with_nothing_live_to_keep_stops_before_it_changes_anything(world):
    dash, sh = world
    shutil.rmtree(dash / OBSERVER / 'dist')
    before = sh('git rev-parse HEAD').stdout
    assert sh(BLOCKS['release']).returncode != 0 and sh('git rev-parse HEAD').stdout == before
