from pathlib import Path

from SHDA import __version__
from SHDA.common.brokers import brokers


ROOT = Path(__file__).resolve().parents[1]


def test_veta_host_has_expected_host_only_value():
    veta = next(broker for broker in brokers if broker['broker_id'] == 284)

    assert veta['page'] == 'homebroker.vetacap.com.ar'
    assert not veta['page'].startswith(('http://', 'https://'))
    assert not veta['page'].endswith('/')


def test_version_and_changelog_document_release_candidate():
    changelog = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')

    assert __version__ == '0.0.4-rc5'
    assert 'v0.0.4-rc5' in changelog
    assert 'depth' in changelog.lower()
    assert '48hs' in changelog


def test_readme_and_example_exclude_removed_48hs_settlement():
    assert '48hs' not in (ROOT / 'README.md').read_text(encoding='utf-8')
    assert '48hs' not in (ROOT / 'example.py').read_text(encoding='utf-8')
