"""The layer rules of CLAUDE.MD (3.2), checked on the imports of each module."""
import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(__file__).parents[1] / 'app'
HTTP_BORDER = ('fastapi', 'starlette', 'app.api', 'app.schemas')
WHAT_WE_USE = re.compile(r'postg|redis|kratos|\bory\b|viacep|celeno.?api|\bs3\b|boto|\baws\b|scrypt', re.I)


def imports_of(path: Path) -> set[str]:
    modules = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            # `from app import api` imports app.api: check the imported names too.
            modules |= {node.module} | {f'{node.module}.{alias.name}' for alias in node.names}
    return modules


def offenders(layer: str, forbidden: tuple[str, ...]) -> list[str]:
    return sorted(f'{path.relative_to(APP)} imports {module}'
                  for path in (APP / layer).rglob('*.py') for module in imports_of(path)
                  if any(module == f or module.startswith(f'{f}.') for f in forbidden))


def test_the_domain_does_not_know_the_http_border():
    assert offenders('domain', HTTP_BORDER) == []


def test_domain_does_not_know_infrastructure():
    assert offenders('domain', ('app.infrastructure',)) == []


def test_only_the_services_import_by_name():
    assert offenders('domain', ('importlib',)) == ['domain/services.py imports importlib',
                                                   'domain/services.py imports importlib.import_module']


def test_infrastructure_only_knows_core():
    assert offenders('infrastructure', ('app.api', 'app.schemas', 'app.domain', 'app.models')) == []


CONTEXTS = sorted(path.parent.name for path in (APP / 'domain').glob('*/__init__.py'))


@pytest.mark.parametrize('context', CONTEXTS)
def test_a_context_reaches_another_only_through_services(context):
    others = tuple(f'app.domain.{other}' for other in CONTEXTS if other != context)
    assert offenders(f'domain/{context}', others) == []


def models_reached(context: str) -> list[tuple[Path, str]]:
    """(module, X) for each models.X a context's modules name."""
    return [(path, node.attr) for path in (APP / 'domain' / context).rglob('*.py')
            for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, ast.Attribute) and ast.unparse(node.value) == 'models']


def repositories_of(context: str) -> set[str]:
    """The models a context's entities stand for (their `repository = models.X`)."""
    return {node.value.attr for path in (APP / 'domain' / context).rglob('*.py')
            for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, ast.Assign) and [ast.unparse(target) for target in node.targets] == ['repository']}


@pytest.mark.parametrize('context', CONTEXTS)
def test_a_context_reads_another_ones_tables_only_through_its_entities(context):
    others = set().union(*(repositories_of(other) for other in CONTEXTS if other != context))
    assert sorted(f'{path.relative_to(APP)}: models.{name}' for path, name in models_reached(context)
                  if name in others) == []


def test_the_reception_reaches_the_contexts_only_through_services():
    contexts = tuple(f'app.domain.{context}' for context in CONTEXTS)
    assert sorted(m for m in imports_of(APP / 'domain' / 'reception.py') if m.startswith(contexts)) == []


@pytest.mark.parametrize('layer', ['domain', 'infrastructure'])
def test_behavior_lives_in_classes(layer):
    loose = [f'{path.relative_to(APP)}: {node.name}' for path in (APP / layer).rglob('*.py')
             for node in ast.parse(path.read_text()).body if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]
    assert sorted(loose) == []


def test_a_message_does_not_name_what_we_use():
    """The messages reach the user: what is behind them is ours to know."""
    named = [f'{path.relative_to(APP)}: {text}' for path in APP.rglob('*.py')
             for node in ast.walk(ast.parse(path.read_text()))
             if isinstance(node, ast.Call) and ast.unparse(node.func).startswith('exceptions.')
             for text in map(ast.unparse, node.args) if WHAT_WE_USE.search(text)]
    assert named == []


@pytest.mark.parametrize('module', ['app.domain.reception', *(f'app.domain.{c}' for c in CONTEXTS)])
def test_each_package_can_be_the_first_one_imported(module):
    """A cycle of imports that breaks shows up only in some import order."""
    run = subprocess.run([sys.executable, '-c', f'import {module}'], cwd=APP.parent, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
