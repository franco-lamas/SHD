from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github' / 'workflows' / 'python-publish.yml'


def workflow_text():
    return WORKFLOW.read_text(encoding='utf-8')


def test_publish_workflow_is_manual_only_and_not_push_triggered():
    text = workflow_text()

    assert 'workflow_dispatch:' in text
    assert 'push:' not in text
    assert 'pull_request:' not in text


def test_publish_workflow_uses_oidc_without_token_secrets():
    text = workflow_text()

    assert 'id-token: write' in text
    assert 'pypa/gh-action-pypi-publish' in text
    assert 'secrets.' not in text
    assert 'TWINE_PASSWORD' not in text
    assert 'password:' not in text


def test_publish_workflow_builds_with_python_module_build_and_ignores_docs():
    text = workflow_text()

    assert 'python -m build' in text
    assert 'README.md' not in text
    assert 'example.py' not in text


def test_setup_reads_version_without_importing_runtime_package():
    setup_py = (ROOT / 'setup.py').read_text(encoding='utf-8')

    assert 'from SHDA import __version__' not in setup_py
    assert 'read_version()' in setup_py
