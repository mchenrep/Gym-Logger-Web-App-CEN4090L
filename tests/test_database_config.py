import pytest

from config import get_database_uri, normalize_database_url


def test_production_requires_a_database_url():
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        get_database_uri({"APP_ENV": "production"})


def test_postgres_url_uses_sqlalchemy_driver_scheme():
    assert get_database_uri({"DATABASE_URL": "postgres://user:pass@host/db"}) == (
        "postgresql+psycopg2://user:pass@host/db"
    )


def test_standard_postgresql_url_uses_installed_driver():
    assert normalize_database_url("postgresql://user:pass@host/db") == (
        "postgresql+psycopg2://user:pass@host/db"
    )


def test_local_database_defaults_to_sqlite():
    assert get_database_uri({}).startswith("sqlite:///")
