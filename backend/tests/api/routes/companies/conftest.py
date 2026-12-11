import secrets
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlmodel import Session

from app.api.deps import get_db
from app.core.config import settings
from app.core.db import init_db
from app.main import app
from tests.utils.user import authentication_token_from_user_code
from tests.utils.utils import NORMAL_USER_CODE, get_superuser_token_headers

BACKEND_DIR = Path(__file__).resolve().parents[4]


@pytest.fixture()
def company_database() -> Generator[tuple[Config, Engine]]:
    """Create an unmigrated, dedicated PostgreSQL database for one test."""
    admin_url = make_url(str(settings.DATABASE_URL)).set(database="postgres")
    database_name = f"company_api_test_{secrets.token_hex(6)}"
    assert database_name != make_url(str(settings.DATABASE_URL)).database

    admin_engine = create_engine(admin_url)
    with admin_engine.connect() as connection:
        connection.execution_options(isolation_level="AUTOCOMMIT")
        connection.execute(text(f'CREATE DATABASE "{database_name}"'))

    target_url = admin_url.set(database=database_name)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "app" / "alembic"))
    config.set_main_option(
        "test_database_url", target_url.render_as_string(hide_password=False)
    )
    engine = create_engine(target_url)

    try:
        yield config, engine
    finally:
        engine.dispose()
        with admin_engine.connect() as connection:
            connection.execution_options(isolation_level="AUTOCOMMIT")
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
            )
        admin_engine.dispose()


@pytest.fixture()
def company_engine(company_database: tuple[Config, Engine]) -> Generator[Engine]:
    config, engine = company_database
    command.upgrade(config, "head")
    with Session(engine) as session:
        init_db(session)
    yield engine


@pytest.fixture()
def db(company_engine: Engine) -> Generator[Session]:
    with Session(company_engine) as session:
        yield session


@pytest.fixture()
def client(company_engine: Engine) -> Generator[TestClient]:
    def get_test_db() -> Generator[Session]:
        with Session(company_engine) as session:
            yield session

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture()
def superuser_token_headers(client: TestClient) -> dict[str, str]:
    return get_superuser_token_headers(client)


@pytest.fixture()
def normal_user_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return authentication_token_from_user_code(
        client=client, user_code=NORMAL_USER_CODE, db=db
    )
