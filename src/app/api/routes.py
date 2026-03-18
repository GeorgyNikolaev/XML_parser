"""API эндпоинты"""
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from loguru import logger

from src.app.core.config import settings
from src.app.services.xml_parser import ParsedFileStats, parse_and_store_xml

router = APIRouter()

_FILENAME_ALLOWED_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


@router.post("/xml-files/ingest", response_model=dict)
def ingest_from_filename(
    filename: str = Query(..., description="Имя XML-файла для загрузки")
) -> dict:
    """
    Принять имя XML-файла, считать его из локальной папки DATA_DIR и сохранить данные в БД.

    Args:
        filename: имя файла (только безопасные символы)
    """
    # Валидация формата имени файла (без спец. символов и разделителей путей)
    if not filename or not _FILENAME_ALLOWED_RE.match(filename):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename: bad characters",
        )

    data_dir = Path(settings.DATA_DIR).resolve()

    # Безопасно формируем путь к файлу
    try:
        # Разрешаем путь относительно data_dir
        file_path = (data_dir / filename).resolve()

        # Проверяем, что файл действительно внутри data_dir
        # Это защита от path traversal атак (../../../etc/passwd)
        if not str(file_path).startswith(str(data_dir)):
            raise HTTPException(
                status_code=400,
                detail="Invalid filename: path traversal detected"
            )

    except Exception as e:
        logger.error(f"Error resolving path: {e}")
        raise HTTPException(
            status_code=400,
            detail="Invalid filename"
        )

    # Проверяем существование файла
    if not file_path.exists():
        logger.info(f"File not found: {file_path}")
        raise HTTPException(
            status_code=404,
            detail=f"File not found: {filename}"
        )

    # Проверяем, что это файл, а не директория
    if not file_path.is_file():
        raise HTTPException(
            status_code=400,
            detail=f"Path is not a file: {filename}"
        )

    logger.info("Ingesting XML from {}", file_path)

    try:
        stats: ParsedFileStats = parse_and_store_xml(file_path)

        return {
            "file": stats.file_path.name,
            "full_path": str(file_path),
            "relative_path": str(file_path.relative_to(data_dir)),
            "patient_uuid": stats.patient_uuid,
            "parameters_count": stats.parameters_count,
            "diagnoses_count": stats.diagnoses_count,
            "therapies_count": stats.therapies_count,
        }
    except Exception as e:
        logger.error(f"Error parsing XML {file_path}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing file: {str(e)}"
        )