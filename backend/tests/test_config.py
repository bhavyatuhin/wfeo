from app.core.config import Settings


def test_defaults_contain_no_credentials(monkeypatch):
    for name in ("CDSE_PASSWORD", "EARTHDATA_PASSWORD", "DATABASE_URL", "OPEN_METEO_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    s = Settings(_env_file=None)
    assert s.cdse_password is None and s.earthdata_password is None and s.database_url is None


def test_secrets_are_read_from_env_and_not_leaked_in_repr(monkeypatch):
    monkeypatch.setenv("CDSE_PASSWORD", "super-secret-value")
    s = Settings(_env_file=None)
    assert s.cdse_password.get_secret_value() == "super-secret-value"
    assert "super-secret-value" not in repr(s)
    assert "super-secret-value" not in s.model_dump_json()


def test_cors_origin_parsing():
    s = Settings(_env_file=None, cors_origins="http://a.test, http://b.test,")
    assert s.cors_origin_list == ["http://a.test", "http://b.test"]
