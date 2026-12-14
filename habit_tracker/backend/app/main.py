from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import load_settings
from app.routes import auth, dashboard, days, domains, tasks
from app.services.exceptions import AppError


def create_app() -> FastAPI:
    load_settings()

    application = FastAPI(title="HabitTracker API", version="1.0.0")

    @application.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "detail": exc.detail},
            headers=exc.headers,
        )

    application.include_router(auth.router)
    application.include_router(domains.router)
    application.include_router(tasks.router)
    application.include_router(days.router)
    application.include_router(dashboard.router)
    return application


app = create_app()
