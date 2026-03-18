## Medical XML Loader (тестовое задание)

Микросервис на Python (FastAPI), который **читает медицинские XML-документы** из локальной директории (`data/`) и **загружает нормализованные данные** в PostgreSQL.

Проект сделан как **тестовое задание для собеседования**: важны читаемость, аккуратная валидация входных данных, воспроизводимый запуск и наличие интеграционных/функциональных тестов.

## Что делает сервис

- **Парсит один XML-файл** по имени файла.
- **Сохраняет данные** в PostgreSQL в связанную схему:
  - `patients` + агрегированные флаги риска
  - `document_headers`, `identifiers`, `parameters`, `diagnoses`, `therapies`, `epicrises`
- Возвращает статистику по обработанному файлу: patient UUID и количества сущностей.

## API

- **POST** `/api/xml-files/ingest?filename=patient_001.xml`
  - читает файл из `DATA_DIR`
  - валидирует `filename` (без спецсимволов и без обхода директорий)
  - пишет в БД

Swagger UI доступен по `http://localhost:8000/docs#`.

## Принятые решения (и почему)

- **FastAPI + Swagger**: быстрый и удобный контракт + ручное тестирование через `/docs`.
- **PostgreSQL + SQLAlchemy**: реляционная модель с явными связями; удобно проверять целостность и строить последующую аналитику.
- **Нормализация данных**:
  - пациент — центральная сущность (`patients`)
  - параметры/диагнозы/терапии вынесены в отдельные таблицы, чтобы не раздувать `patients` и поддерживать переменную структуру документа
- **Простые эвристики из текста эпикриза**: дополнительные флаги (`smoker`, `alcohol_abuse`, `has_cv_events_history`, `has_allergies`) для демонстрации “feature extraction” без ML.
- **Безопасность для имени файла**:
  - запрет “плохих” символов
  - защита от path traversal (`../...`) через проверку, что путь остаётся внутри `DATA_DIR`
- **Тесты**: при запуске pytest создаются отдельная тестовая база (имя вида `medical_test_<uuid>`), чтобы не портить основную.

## Упрощения (сделаны сознательно)

- **Файлы читаются локально** из `DATA_DIR`, а не из внешнего хранилища (S3/MinIO).
- **Миграции не подключены** (таблицы создаются при старте/в тестах через `Base.metadata.create_all()`).
- **Минимальная доменная валидация XML**: предполагается “почти валидный” формат входных файлов.
- **Названия заболеваний/лекарств** сохраняются как строки (без справочников и дедупликации по кодам).

## Что можно улучшить / добавить (roadmap)

- **Хранилище документов**: принимать URL/S3 key, скачивать, версионировать, хранить исходный документ.
- **Строгая схема XML**: XSD-валидация и понятные ошибки пользователю.
- **Идемпотентность на уровне “документа”**: уникальные ключи/constraints для `document_headers`, `parameters` и т.д. (вместо “best effort” проверок).
- **Observability**: structured-логи, метрики, трассировка (OpenTelemetry).
- **Dockerfile** и полноценный `docker-compose` для сервиса+БД, чтобы запуск был одной командой.
- **Миграции**: Alembic, корректная эволюция схемы и CI проверка миграций.
- **Нагрузочные тесты** и профилирование парсера (если файлов много).

## Структура проекта

- `src/app/api/` — FastAPI приложение и роуты
- `src/app/core/` — конфигурация, БД, модели
- `src/app/services/xml_parser.py` — парсинг и запись в БД
- `data/` — тестовые XML-документы (`patient_001.xml` … `patient_010.xml`)
- `tests/` — интеграционные и функциональные тесты

## Как запустить с нуля (локально)

Нужно:
- **Python 3.10+**
- **Docker** (для PostgreSQL) или установленный локально Postgres

### 1) Скачать проект

```bash
git clone <https://github.com/GeorgyNikolaev/XML_parser>
cd test_project
```

### 2) Поднять PostgreSQL (Docker Compose)

```bash
docker compose up -d postgres
```

Порт по умолчанию: `5432`, креды: `postgres/postgres`, база: `medical`.

### 3) Создать виртуальное окружение и установить зависимости

Вариант A (через `pyproject.toml`):

```bash
python3 -m venv venv
source venv/bin/activate
pip install -e ".[test]"
```

Вариант B (через `requirements.txt`):

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

### 4) Настроить переменные окружения (опционально)

По умолчанию:
- `DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/medical`
- `DATA_DIR=./data`

Можно переопределить:

```bash
export DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/medical"
export DATA_DIR="./data"
```

### 5) Запустить сервис

```bash
uvicorn src.app.api:app --host 0.0.0.0 --port 8000
```

Открыть Swagger: `http://localhost:8000/docs#`.

### 6) Протестировать через Swagger

В Swagger вызови:

- `POST /api/xml-files/ingest`
  - `filename`: например `patient_001.xml`

### 7) Запустить тесты

```bash
pytest -q
```

Примечание: тесты создают отдельную тестовую базу (имя вида `medical_test_<uuid>`), чтобы не портить основную.
