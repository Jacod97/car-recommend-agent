"""HTTP API. 오류 본문 형식은 docs/api-spec.md "오류 본문"을 따른다."""

import logging
import sqlite3

import openai


class ApiError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details or []

    def body(self):
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


def to_api_error(error):
    """처리 중 난 예외 → ApiError. DB·LLM 오류는 503, 그 밖은 500."""
    if isinstance(error, ApiError):
        return error
    logging.exception("request failed", exc_info=error)
    if isinstance(error, (sqlite3.Error, openai.APIError)):
        return ApiError(503, "SERVICE_UNAVAILABLE", "잠시 후 다시 시도해 주세요.")
    return ApiError(500, "INTERNAL_ERROR", "예상하지 못한 오류가 발생했습니다.")
