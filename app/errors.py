"""統一錯誤格式：對應 OpenAPI 的 Error schema 與 02-api-design.md 第 5 節的錯誤碼。"""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: list[dict] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def _body(code: str, message: str, details: list[dict]) -> dict:
    return {"code": code, "message": message, "details": details}


async def api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details))


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """把 FastAPI 預設的 422 轉成設計規定的 400 與統一格式（見 04-architecture-data-model.md 第 2 節）。

    本服務唯一會觸發框架驗證的是 PATCH 的 JSON body（截圖張數、格式、大小由 ScanService 自行檢查），
    所以驗證錯誤一律回報為 INVALID_REVIEW_STATUS。
    """
    details = []
    for err in exc.errors():
        loc = [str(part) for part in err.get("loc", ()) if part != "body"]
        details.append({"field": ".".join(loc) or "body", "issue": str(err.get("input", err.get("msg")))})
    return JSONResponse(
        status_code=400,
        content=_body("INVALID_REVIEW_STATUS", "reviewStatus 只能是 confirmed 或 rejected。", details),
    )


def scan_not_found() -> ApiError:
    return ApiError(404, "SCAN_NOT_FOUND", "找不到這次掃描。")
