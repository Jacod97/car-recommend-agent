"""FastAPI 앱. 라우터를 등록한다. 실행: uv run uvicorn backend.api.main:app"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from backend.api import ApiError, chat, listings, to_api_error
from backend.config import MODEL_IMAGE_DIR, ROOT

MOCKUP_DIR = ROOT / "frontend" / "mockup"

app = FastAPI(title="차 뭐사징? API")
app.add_middleware(CORSMiddleware, allow_origin_regex=".*", allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(listings.router)
app.include_router(chat.router)

# 목업 화면을 같은 주소에서 연다(http://localhost:8000/app/). 같은 출처라 상담 쿠키가 그대로 오간다
app.mount("/images/models", StaticFiles(directory=MODEL_IMAGE_DIR, check_dir=False), name="model_images")
if MOCKUP_DIR.exists():
    app.mount("/app", StaticFiles(directory=MOCKUP_DIR, html=True), name="app")

    @app.middleware("http")
    async def revalidate_app(request: Request, call_next):
        """화면 파일을 고치면 바로 보이도록 매번 확인하게 한다 (예전 스크립트가 캐시에 남지 않게)."""
        response = await call_next(request)
        if request.url.path.startswith("/app"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/app/")


@app.exception_handler(ApiError)
def api_error(request: Request, error: ApiError):
    return JSONResponse(error.body(), status_code=error.status)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, error: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path")), "message": e["msg"]}
               for e in error.errors()]
    return api_error(request, ApiError(422, "VALIDATION_ERROR", "요청 값을 확인해 주세요.", details))


@app.exception_handler(Exception)
def unexpected_error(request: Request, error: Exception):
    return api_error(request, to_api_error(error))
