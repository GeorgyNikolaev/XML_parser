import os
import uuid
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return _project_root() / "data"


@pytest.fixture(scope="session")
def patient_filenames(data_dir: Path) -> list[str]:
    files = sorted(p.name for p in data_dir.glob("patient_*.xml"))
    assert len(files) == 10, f"Expected 10 xml files in {data_dir}, got {len(files)}"
    return files


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """
    Use a dedicated Postgres database per test session.

    We keep Postgres here because the models use Postgres UUID type.
    """
    base = os.getenv(
        "TEST_DATABASE_BASE_URL",
        "postgresql+psycopg2://postgres:postgres@localhost:5432",
    ).rstrip("/")
    db_name = f"medical_test_{uuid.uuid4().hex}"
    return f"{base}/{db_name}"


@pytest.fixture(scope="session")
def app_client(test_database_url: str, data_dir: Path):
    # Must be set before importing settings/db/app modules.
    os.environ["DATABASE_URL"] = test_database_url
    os.environ["DATA_DIR"] = str(data_dir)

    # Remove already-imported modules so they re-import cleanly
    # with the test DATABASE_URL / DATA_DIR.
    for name in [
        # Packages (important: they may hold stale submodule attributes)
        "src.app.api",
        "src.app.services",
        "src.app.core",
        "src.app",
        # Submodules
        "src.app.api.routes",
        "src.app.services.xml_parser",
        "src.app.core.models",
        "src.app.core.db",
        "src.app.core.config",
    ]:
        sys.modules.pop(name, None)

    # Importing models is required so Base.metadata includes tables.
    from src.app.core import models as models_module  # noqa: F401

    from src.app.core.db import Base, get_engine

    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        from sqlalchemy import inspect

        tables = set(inspect(engine).get_table_names())
        assert "patients" in tables, f"Schema not created, tables={sorted(tables)}"
    except Exception:
        # If schema verification fails, let tests surface the real error.
        raise

    from src.app import api as api_module

    client = TestClient(api_module.app)
    try:
        yield client
    finally:
        client.close()

