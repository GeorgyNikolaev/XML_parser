import os
import uuid
import pytest

from fastapi.testclient import TestClient

import sys
from pathlib import Path

# Для обнаружения src модуля
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return _project_root() / "data"


@pytest.fixture(scope="session")
def patient_filenames(data_dir: Path) -> list[str]:
    files = sorted(p.name for p in data_dir.glob("patient_*.xml"))
    return files


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """Используем отдельную базу данных Postgres для каждого тестового сеанса"""
    base = os.getenv(
        "TEST_DATABASE_BASE_URL",
        "postgresql+psycopg2://postgres:postgres@localhost:5432",
    ).rstrip("/")
    db_name = f"medical_test_{uuid.uuid4().hex}"
    return f"{base}/{db_name}"


@pytest.fixture(scope="session")
def app_client(test_database_url: str, data_dir: Path):
    # Необходимо установить перед импортом модулей settings/db/app
    os.environ["DATABASE_URL"] = test_database_url
    os.environ["DATA_DIR"] = str(data_dir)

    # Удалите уже импортированные модули, чтобы они корректно импортировались повторно
    # с помощью тестовых DATABASE_URL / DATA_DIR.
    for name in [
        "src.app.api",
        "src.app.services",
        "src.app.core",
        "src.app",
        "src.app.api.routes",
        "src.app.services.xml_parser",
        "src.app.core.models",
        "src.app.core.db",
        "src.app.core.config",
    ]:
        sys.modules.pop(name, None)

    # Необходимо импортировать модели, чтобы в Base.metadata были включены таблицы.
    from src.app.core import models as models_module

    from src.app.core.db import Base, get_engine

    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        from sqlalchemy import inspect

        tables = set(inspect(engine).get_table_names())
        assert "patients" in tables, f"Schema not created, tables={sorted(tables)}"
    except Exception:
        # Если проверка схемы не пройдена, пусть тесты выявят реальную ошибку.
        raise

    from src.app import api as api_module

    client = TestClient(api_module.app)
    try:
        yield client
    finally:
        client.close()

