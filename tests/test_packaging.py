from email.parser import BytesParser
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile

import pytest
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet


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


@pytest.fixture(scope='module')
def distributions(tmp_path_factory):
    root = tmp_path_factory.mktemp('packaging')
    source = root / 'source'
    source.mkdir()
    for name in ('setup.py', 'README.md'):
        shutil.copy(ROOT / name, source / name)
    shutil.copytree(ROOT / 'SHDA', source / 'SHDA', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    subprocess.run(
        [sys.executable, '-m', 'build', '--no-isolation', '--outdir', str(root / 'dist')],
        cwd=source, check=True, capture_output=True, text=True,
    )
    return root / 'dist'


def distribution_metadata(distributions):
    wheel = next(distributions.glob('*.whl'))
    with zipfile.ZipFile(wheel) as archive:
        wheel_metadata = archive.read(next(name for name in archive.namelist() if name.endswith('.dist-info/METADATA')))
    sdist = next(distributions.glob('*.tar.gz'))
    with tarfile.open(sdist) as archive:
        name = next(member for member in archive.getnames() if member.count('/') == 1 and member.endswith('/PKG-INFO'))
        sdist_metadata = archive.extractfile(name).read()
    return [BytesParser().parsebytes(data) for data in (wheel_metadata, sdist_metadata)]


def test_distribution_declares_direct_runtime_dependencies(distributions):
    expected = {'numpy', 'pandas', 'pyquery', 'requests'}
    pinned = {}
    for line in (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            name, version = line.split('==')
            pinned[name.lower()] = version
    for metadata in distribution_metadata(distributions):
        requirements = [Requirement(value) for value in metadata.get_all('Requires-Dist', [])]
        assert {requirement.name.lower() for requirement in requirements} == expected
        assert all(pinned[req.name.lower()] in req.specifier for req in requirements)


def test_distribution_declares_supported_python_versions(distributions):
    for metadata in distribution_metadata(distributions):
        supported = SpecifierSet(metadata['Requires-Python'])
        assert all(version in supported for version in ('3.9', '3.10', '3.11', '3.12'))
        assert all(version not in supported for version in ('3.8', '3.13'))
        versions = {item for item in metadata.get_all('Classifier', []) if item.startswith('Programming Language :: Python :: 3.')}
        assert versions == {f'Programming Language :: Python :: {version}' for version in ('3.9', '3.10', '3.11', '3.12')}


def test_offline_clean_install_loads_public_api(distributions, tmp_path):
    wheelhouse = os.environ.get('SHDA_TEST_WHEELHOUSE')
    if not wheelhouse:
        pytest.skip('Set SHDA_TEST_WHEELHOUSE to a complete offline wheelhouse')
    target = tmp_path / 'target'
    wheel = next(distributions.glob('*.whl'))
    subprocess.run(
        ['uv', 'pip', 'install', '--offline', '--no-index', '--cache-dir', str(tmp_path / 'uv-cache'),
         '--find-links', wheelhouse, '--python', sys.executable, '--target', str(target), str(wheel)],
        check=True, text=True,
    )
    subprocess.run(
        [sys.executable, '-I', '-S', '-c',
         'import sys; sys.path.insert(0, sys.argv[1]); import SHDA; assert callable(SHDA.SHDA); print(SHDA.__file__)',
         str(target)], cwd=tmp_path, check=True, capture_output=True, text=True,
    )


def test_setup_reads_version_without_importing_runtime_package():
    setup_py = (ROOT / 'setup.py').read_text(encoding='utf-8')

    assert 'from SHDA import __version__' not in setup_py
    assert 'read_version()' in setup_py
