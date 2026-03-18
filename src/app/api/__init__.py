from fastapi import FastAPI
from src.app.api.routes import router
from src.app.core.db import Base, get_engine
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: создаем схемы в базе
    _ensure_schema_created()
    yield

def _ensure_schema_created() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Medical XML Loader Service",
    version="0.1.0",
    description="Service for loading patient medical XML data into PostgreSQL",
    lifespan=lifespan
)

app.include_router(router, prefix="/api")