"""Работа с БД"""
from contextlib import contextmanager
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from src.app.core.config import settings


class Base(DeclarativeBase):
    pass


_engine = None
_SessionLocal: sessionmaker[Session] | None = None

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from loguru import logger
from urllib.parse import urlparse


def get_engine():
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine

    logger.info("Connecting to database {}", settings.DATABASE_URL)

    # Парсим URL для получения имени базы данных
    parsed_url = urlparse(settings.DATABASE_URL)
    db_name = parsed_url.path[1:] if parsed_url.path else None  # убираем первый слеш

    # Создаем engine для подключения к стандартной базе 'postgres'
    # (или любой другой, которая точно существует)
    system_db_url = settings.DATABASE_URL.replace(f"/{db_name}", "/postgres")

    try:
        # Пробуем подключиться к целевой базе
        _engine = create_engine(settings.DATABASE_URL, echo=False, future=True)
        # Проверяем подключение
        with _engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.success(f"Successfully connected to database {db_name}")

    except OperationalError as e:
        # Ошибка подключения - возможно, базы не существует
        logger.warning(f"Cannot connect to database {db_name}: {e}")
        logger.info(f"Attempting to create database {db_name}...")

        # Подключаемся к системной базе 'postgres'
        system_engine = create_engine(system_db_url, echo=False, future=True)
        with system_engine.connect() as conn:
            # Отключаем autocommit и выполняем создание БД в транзакции
            conn.execute(text("commit"))  # Завершаем открытую транзакцию
            try:
                # Создаем базу данных
                conn.execute(text(f"CREATE DATABASE {db_name}"))
                logger.success(f"Database {db_name} created successfully")
            except Exception as create_error:
                # Если база уже существует (маловероятно, но проверим)
                if "already exists" in str(create_error):
                    logger.info(f"Database {db_name} already exists")
                else:
                    logger.error(f"Failed to create database: {create_error}")
                    raise

        # Создаем engine для новой базы
        _engine = create_engine(settings.DATABASE_URL, echo=False, future=True)
        logger.success(f"Connected to newly created database {db_name}")

    # Создаем фабрику сессий
    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _SessionLocal is None:
        get_engine()
    assert _SessionLocal is not None
    return _SessionLocal


@contextmanager
def session_scope() -> Session:
    session_factory = get_session_factory()
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


