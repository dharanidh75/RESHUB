from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter()


@router.get("/ready", responses={503: {"description": "Dependency unavailable"}})
def ready(request: Request):
    if not request.app.state.readiness.ready():
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ready"}
