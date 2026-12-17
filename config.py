import os

basedir = os.path.abspath(os.path.dirname(__file__))


def normalize_database_url(database_url):
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg2://" + database_url[len("postgres://"):]
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + database_url[len("postgresql://"):]
    return database_url


def get_database_uri(environ=None):
    environ = os.environ if environ is None else environ
    database_url = environ.get("DATABASE_URL")
    if not database_url and environ.get("APP_ENV") == "production":
        raise RuntimeError("Set DATABASE_URL to a persistent database before deploying.")
    if database_url:
        return normalize_database_url(database_url)
    return "sqlite:///" + os.path.join(basedir, "workout.db")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    # Local development defaults to SQLite; deployments must provide DATABASE_URL.
    SQLALCHEMY_DATABASE_URI = get_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False