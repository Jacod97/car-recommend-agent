"""FastAPI 앱. 라우터를 등록한다. 실행: uv run uvicorn backend.api.main:app"""

import logging
import sqlite3

import openai
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api import ApiError, chat, listings

app = FastAPI(title="차 뭐사징? API")
app.add_middleware(CORSMiddleware, allow_origin_regex=".*", allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(listings.router)
app.include_router(chat.router)


@app.exception_handler(ApiError)
def api_error(request: Request, error: ApiError):
    return JSONResponse(error.body(), status_code=error.status)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, error: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path")), "message": e["msg"]}
               for e in error.errors()]
    return api_error(request, ApiError(422, "VALIDATION_ERROR", "요청 값을 확인해 주세요.", details))


@app.exception_handler(sqlite3.Error)
@app.exception_handler(openai.APIError)
def unavailable(request: Request, error: Exception):
    logging.exception("service unavailable", exc_info=error)
    return api_error(request, ApiError(503, "SERVICE_UNAVAILABLE", "잠시 후 다시 시도해 주세요."))


@app.exception_handler(Exception)
def internal_error(request: Request, error: Exception):
    logging.exception("internal error", exc_info=error)
    return api_error(request, ApiError(500, "INTERNAL_ERROR", "예상하지 못한 오류가 발생했습니다."))
