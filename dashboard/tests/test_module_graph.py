"""The release gate's module check: what a page loads must exist, hold something, and be in Git, by Git's own copy."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import check_module_graph as graph
from scripts.check_module_graph import DASHBOARD, InGit, OnDisk, imports, problems

PAGE = ('dashboard.html',)


def git(root, *args):
    return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'commit.gpgsign=false', '-C', str(root), *args],
                          check=True, capture_output=True, text=True).stdout


@pytest.fixture
def site(tmp_path):
    (tmp_path / 'js/dist').mkdir(parents=True)
    (tmp_path / 'dashboard.html').write_text(
        '<!-- <script src="/js/gone.js"></script> --><script src="https://cdn.example/x.js"></script>'
        '<script type="module" src="/js/boot.js?v=1"></script>')
    (tmp_path / 'js/boot.js').write_text('// import "./gone.js";\nimport {\n  a,\n} from "./facade.js";\nimport("./lazy.js");\n')
    (tmp_path / 'js/facade.js').write_text('export * from "./dist/index.js";\n')
    (tmp_path / 'js/dist/index.js').write_text('export const a = 1;\n')
    (tmp_path / 'js/lazy.js').write_text('import "./boot.js";\n')
    git(tmp_path, 'init', '-q')
    git(tmp_path, 'add', '.')
    return tmp_path


def test_a_whole_graph_passes_on_disk_in_the_index_and_in_a_commit(site):
    git(site, 'commit', '-qm', 'x')
    assert [problems(r, PAGE) for r in (OnDisk(site), InGit(site), InGit(site, 'HEAD'))] == [(4, [])] * 3


def test_a_missing_or_empty_module_deep_in_the_graph_is_named(site):
    (site / 'js/dist/index.js').write_text(' \n')
    assert problems(OnDisk(site), PAGE)[1] == ['js/dist/index.js is empty on disk (loaded by js/facade.js)']
    (site / 'js/dist/index.js').unlink()
    assert problems(OnDisk(site), PAGE)[1] == ['js/dist/index.js is missing on disk (loaded by js/facade.js)']


def test_a_module_only_this_disk_has_is_refused(site):
    git(site, 'rm', '-q', '--cached', 'js/dist/index.js')
    assert problems(OnDisk(site), PAGE)[1] == []
    assert problems(InGit(site), PAGE)[1] == ['js/dist/index.js is missing in Git (loaded by js/facade.js)']


def test_an_empty_module_in_git_is_refused_though_the_disk_has_a_good_one(site):
    good = (site / 'js/dist/index.js').read_text()
    (site / 'js/dist/index.js').write_text('')
    git(site, 'add', '.')
    git(site, 'commit', '-qm', 'empty')
    (site / 'js/dist/index.js').write_text(good)
    assert problems(OnDisk(site), PAGE)[1] == []
    for held in (InGit(site), InGit(site, 'HEAD')):
        assert problems(held, PAGE)[1] == [f'js/dist/index.js is empty {held.name} (loaded by js/facade.js)']


def test_the_command_judges_git_and_disk_and_writes_nothing(site, monkeypatch, capsys):
    monkeypatch.setattr(graph.problems, '__defaults__', (PAGE,))
    monkeypatch.setattr('sys.argv', ['check', '--checkout', str(site)])
    before = (site / '.git/index').read_bytes()
    assert graph.main() == 0
    (site / 'js/lazy.js').unlink()
    assert graph.main() == 1
    assert 'js/lazy.js is missing on disk' in capsys.readouterr().out and (site / '.git/index').read_bytes() == before


def test_a_name_a_browser_cannot_resolve_is_refused(site):
    (site / 'js/lazy.js').write_text('import x from "left-pad";\n')
    assert 'cannot resolve' in problems(OnDisk(site), PAGE)[1][0]


@pytest.mark.parametrize('source, named', [
    ('import a from "./a.js";import * as b from "./b.js"\nexport {c} from "./c.js";\nimport "./d.js";', ['./a.js', './b.js', './c.js', './d.js']),
    ('/* import "./no.js" */ const x = "from \\"./no.js\\"";', []),
    ('const lazy = () => import(`./x.js`);', ['./x.js']), ('import(`./${name}.js`);', []),
    ('const glob = "/*";\nimport "./after.js";\nconst end = "*/";', ['./after.js']),
    ('const u = "http://x"; import("./y.js")', ['./y.js']), ('const r = /["\'`]/; import("./z.js")', ['./z.js']),
    ('const t = `a ${ b ? `// ${c}` : "}" } import("./no.js")`; import("./q.js")', ['./q.js']),
    ('import d, { e as f } from \'./e.js\';\nexport const g = 1;\nexport * as h from "./h.js"', ['./e.js', './h.js']),
    ('import.meta.url; x.import("./no.js"); export { a }; const from = "./no.js"', []),
    ('const half = a / b; import("./k.js"); const c = d / e;', ['./k.js']), ('import("./l.js", { with: {} })', ['./l.js']),
])
def test_import_forms(source, named):
    assert imports(source) == named


def test_the_scanner_agrees_with_bun_about_every_module_here():
    bun = shutil.which('bun') or str(Path.home() / '.bun/bin/bun')
    if not Path(bun).is_file():
        pytest.skip('no bun')
    files = [f for f in git(DASHBOARD, 'ls-files', '-z', 'js').split('\0') if f.endswith(('.js', '.mjs')) and (DASHBOARD / f).is_file()]
    script = ('const t=new Bun.Transpiler({loader:"js"}),o={};for(const f of await Bun.stdin.json()){try{o[f]=t.scanImports('
              'await Bun.file(f).text()).map(i=>i.path)}catch{}}console.log(JSON.stringify(o))')
    said = json.loads(subprocess.run([bun, '-e', script], input=json.dumps(files), cwd=DASHBOARD, capture_output=True, text=True, check=True).stdout)
    assert len(said) > 300
    wrong = {f: (sorted(set(names)), sorted(set(imports((DASHBOARD / f).read_text())))) for f, names in said.items()
             if not set(names) <= set(imports((DASHBOARD / f).read_text()))}
    assert wrong == {}


def test_this_dashboard_ships_every_module_it_loads():
    count, wrong = problems(InGit(DASHBOARD))
    assert wrong == [] and count > 100


OBSERVER = 'dashboard/js/abstract/conversation_latency_observer'


@pytest.fixture
def observer(tmp_path):
    """A small repository holding only what the build check needs."""
    tsc = Path(os.environ.get('DASHBOARD_TSC') or DASHBOARD.parent / 'node_modules/typescript/bin/tsc')
    if not tsc.is_file() or not shutil.which('node'):
        pytest.skip('no locked TypeScript here')
    shutil.copy(DASHBOARD.parent / 'bun.lock', tmp_path)
    shutil.copytree(DASHBOARD.parent / OBSERVER, tmp_path / OBSERVER)
    (tmp_path / 'dashboard/scripts').mkdir()
    for name in ('check_observer_build.sh', 'same_code.mjs'):
        shutil.copy(DASHBOARD / 'scripts' / name, tmp_path / 'dashboard/scripts')
    git(tmp_path, 'init', '-q')
    git(tmp_path, 'add', '-f', '.')

    def run():
        return subprocess.run(['bash', str(tmp_path / 'dashboard/scripts/check_observer_build.sh')], capture_output=True, text=True,
                              env={**os.environ, 'DASHBOARD_TSC': str(tsc)})
    return tmp_path, run


def test_the_compiled_observer_matches_a_fresh_build(observer):
    _, run = observer
    done = run()
    assert done.returncode == 0, done.stderr
    assert '4 compiled files match' in done.stdout


@pytest.mark.parametrize('name, old, new', [
    ('conversation-latency-observer.d.ts', 'sequence?: number', 'sequence?: string'),
    ('conversation-latency-observer.d.ts', 'sequence?: number', 'sequence: number'),
    ('conversation-latency-observer.js', '"speech_ended"', '"speech_over"'),
    ('index.js', 'export', '// export'),
])
def test_a_compiled_file_that_says_something_else_in_git_is_refused(observer, name, old, new):
    root, run = observer
    file = root / OBSERVER / 'dist' / name
    good = file.read_text()
    assert old in good
    file.write_text(good.replace(old, new, 1))
    git(root, 'add', '-f', '.')
    file.write_text(good)                                   # the disk is right again; Git is not
    done = run()
    assert done.returncode == 1 and f'{name} is out of date in Git' in done.stderr


def test_a_compiled_file_git_lacks_is_refused_and_layout_alone_is_not(observer):
    root, run = observer
    file = root / OBSERVER / 'dist/conversation-latency-observer.d.ts'
    file.write_text(file.read_text().replace('"', "'").replace(';\n', '\n').replace('  ', '      '))
    git(root, 'add', '-f', '.')
    assert run().returncode == 0
    git(root, 'rm', '-q', '--cached', f'{OBSERVER}/dist/index.d.ts')
    done = run()
    assert done.returncode == 1 and 'does not hold the files a build makes' in done.stderr
