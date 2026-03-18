"""Настройки проекта"""
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Класс настроек"""

    # Настройки базы данных
    DATABASE_URL: str = Field(default='postgresql+psycopg2://postgres:postgres@localhost:5432/medical', alias='DATABASE_URL')

    # Настройки сервиса
    HOST: str = Field(default='0.0.0.0', alias='HOST')
    PORT: int = Field(default=8000, alias='PORT')

    # Настройки приложение
    DATA_DIR: str = Field(default='./data', alias='DATA_DIR')


settings = Settings()

