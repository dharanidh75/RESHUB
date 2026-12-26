import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.core.errors import ServiceError

logger = logging.getLogger("reshub.api")


def register_errors(app: FastAPI):
    @app.exception_handler(ServiceError)
    async def expected(request: Request, exc: ServiceError):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        logger.error("request_failed method=%s route=%s error=%s", request.method,
                     getattr(request.scope.get("route"), "path", "unknown"), type(exc).__name__)
        return JSONResponse({"detail": "Unable to complete request."}, status_code=500)
