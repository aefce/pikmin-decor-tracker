"""Pikmin Decor Tracker API 進入點。"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import models
from .database import SessionLocal, engine, get_db
from .errors import ApiError, api_error_handler, validation_error_handler
from .repositories import DecorTypeRepository
from .routers import advice_router, scan_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 與課堂範例相同：create_all 只適合首次建立資料表，不是 Schema Migration。
    models.Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        DecorTypeRepository(db).ensure_seed()
    yield


app = FastAPI(
    title="Pikmin Decor Tracker API",
    version="0.1.0",
    summary="皮克敏飾品收集小幫手。粉絲自製課程作業，與 Nintendo、Niantic 無關。",
    lifespan=lifespan,
)
app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.include_router(scan_router)
app.include_router(advice_router)


@app.get("/health", tags=["Operation"])
def health(db: Session = Depends(get_db)):
    """部署檢查：HTTP 與資料庫都能回應。"""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "reachable"}
