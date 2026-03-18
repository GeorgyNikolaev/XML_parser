"""Точка входа"""
import uvicorn

from src.app.core.config import settings


def run() -> None:
    """Запуск микросервиса"""
    uvicorn.run(
        "app.api:app",
        host=settings.HOST,
        port=settings.PORT
    )


if __name__ == "__main__":
    run()


