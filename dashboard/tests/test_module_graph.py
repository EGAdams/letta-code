"""The release gate's module check: what a page loads must exist, hold something, and be in Git."""
import subprocess

import pytest

from scripts.check_module_graph import DASHBOARD, imports, problems, tracked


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
    return tmp_path


def check(root, held=None):
    return problems(root, held, ('dashboard.html',))


def test_a_whole_graph_passes(site):
    assert check(site) == (4, [])


def test_a_missing_or_empty_module_deep_in_the_graph_is_named(site):
    (site / 'js/dist/index.js').write_text(' \n')
    assert check(site)[1] == ['js/dist/index.js is empty (loaded by js/facade.js)']
    (site / 'js/dist/index.js').unlink()
    assert check(site)[1] == ['js/dist/index.js is missing (loaded by js/facade.js)']


def test_a_module_only_this_disk_has_is_refused(site):
    subprocess.run(['git', 'init', '-q', str(site)], check=True)
    (site / '.gitignore').write_text('dist\n')
    subprocess.run(['git', '-C', str(site), 'add', '.'], check=True)
    [wrong] = check(site, tracked(site))[1]
    assert wrong.startswith('js/dist/index.js is on this disk but not in Git')


def test_a_name_a_browser_cannot_resolve_is_refused(site):
    (site / 'js/lazy.js').write_text('import x from "left-pad";\n')
    assert 'cannot resolve' in check(site)[1][0]


def test_import_forms():
    assert imports('import a from "./a.js";import * as b from "./b.js"\nexport {c} from "./c.js";\nimport "./d.js";\n'
                   '/* import "./no.js" */ const x = "from \\"./no.js\\"";') == ['./a.js', './b.js', './c.js', './d.js']


def test_this_dashboard_ships_every_module_it_loads():
    count, wrong = problems(DASHBOARD, tracked(DASHBOARD))
    assert wrong == [] and count > 100
