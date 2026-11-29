"""HTTP API. 오류 본문 형식은 docs/api-spec.md "오류 본문"을 따른다."""


class ApiError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details or []

    def body(self):
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}
