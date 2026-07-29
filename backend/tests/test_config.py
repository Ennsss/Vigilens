# backend/tests/test_config.py
"""Configuration resolution, especially the fail-closed secret key.

config.py used to read:

    SECRET_KEY = os.environ.get('SECRET_KEY') or 'a-very-hard-to-guess-secret-string'

In a public repository that fallback is a published session key: anyone can
forge a session cookie against a default deployment. These tests pin the
replacement behaviour so the fallback cannot come back.
"""
import importlib
import sys

import pytest


def reload_config(monkeypatch, **env):
    """Re-import config with a controlled environment.

    Config resolves values at class-definition time, so the module has to be
    reloaded rather than merely re-read.
    """
    for key in ('SECRET_KEY', 'VIGILENS_DEV', 'ANOMALY_THRESHOLD', 'SEG_LEN',
                'FRAME_STRIDE', 'CORS_ORIGINS', 'VIGILENS_HTTPS', 'MAX_UPLOAD_MB'):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)

    sys.modules.pop('config', None)
    return importlib.import_module('config')


def test_missing_secret_key_is_fatal(monkeypatch):
    """No SECRET_KEY and not in dev mode must refuse to start."""
    with pytest.raises(RuntimeError, match='SECRET_KEY'):
        reload_config(monkeypatch)


def test_explicit_secret_key_is_used(monkeypatch):
    config = reload_config(monkeypatch, SECRET_KEY='an-explicit-key')
    assert config.Config.SECRET_KEY == 'an-explicit-key'


def test_dev_mode_generates_an_ephemeral_key(monkeypatch):
    """Dev mode gets a random key, never a shared constant."""
    first = reload_config(monkeypatch, VIGILENS_DEV='1').Config.SECRET_KEY
    second = reload_config(monkeypatch, VIGILENS_DEV='1').Config.SECRET_KEY

    assert first and second
    assert first != second, "dev key is constant, so it is a known key"
    assert len(first) >= 32


def test_no_hardcoded_fallback_remains(monkeypatch):
    """Guard against the old literal being reintroduced."""
    import pathlib
    source = pathlib.Path(__file__).parent.parent / 'config.py'
    assert 'a-very-hard-to-guess-secret-string' not in source.read_text()


def test_detection_parameters_are_env_overridable(monkeypatch):
    config = reload_config(
        monkeypatch, SECRET_KEY='k', ANOMALY_THRESHOLD='0.0231',
        SEG_LEN='16', FRAME_STRIDE='2',
    )
    assert config.Config.ANOMALY_THRESHOLD == pytest.approx(0.0231)
    assert config.Config.SEG_LEN == 16
    assert config.Config.FRAME_STRIDE == 2


def test_threshold_defaults_to_the_historical_value(monkeypatch):
    """0.015 remains the default, but as a documented placeholder."""
    config = reload_config(monkeypatch, SECRET_KEY='k')
    assert config.Config.ANOMALY_THRESHOLD == pytest.approx(0.015)


def test_cors_origins_are_explicit(monkeypatch):
    """An empty origin list would mean 'any site' under supports_credentials."""
    config = reload_config(monkeypatch, SECRET_KEY='k')
    assert config.Config.CORS_ORIGINS
    assert all(o.startswith('http') for o in config.Config.CORS_ORIGINS)


def test_cors_origins_parse_from_env(monkeypatch):
    config = reload_config(
        monkeypatch, SECRET_KEY='k',
        CORS_ORIGINS='https://a.example, https://b.example',
    )
    assert config.Config.CORS_ORIGINS == ['https://a.example', 'https://b.example']


def test_secure_cookie_follows_https_flag(monkeypatch):
    assert reload_config(monkeypatch, SECRET_KEY='k').Config.SESSION_COOKIE_SECURE is False
    assert reload_config(
        monkeypatch, SECRET_KEY='k', VIGILENS_HTTPS='1'
    ).Config.SESSION_COOKIE_SECURE is True


def test_upload_cap_is_set(monkeypatch):
    config = reload_config(monkeypatch, SECRET_KEY='k', MAX_UPLOAD_MB='10')
    assert config.Config.MAX_CONTENT_LENGTH == 10 * 1024 * 1024
