from fastapi import APIRouter, Depends, Response
from app.core.auth import get_current_user
from app.db.session import get_db
from app.schemas.plan import Advance, Proposal
from app.services.plan import PlanService
from app.integrations.providers import completion

router = APIRouter(prefix="/plans", tags=["plans"])


def service(db=Depends(get_db), user=Depends(get_current_user)):
    return PlanService(db, user.id, completion)


@router.post("/")
def propose(body: Proposal, plans=Depends(service)):
    return plans.propose(body)


@router.get("/")
def recent(folder_id: int | None = None, plans=Depends(service)):
    return plans.recent(folder_id)


@router.get("/{plan_id}")
def read(plan_id: str, plans=Depends(service)):
    return plans.read(plan_id)


@router.post("/{plan_id}/advance")
def advance(plan_id: str, body: Advance, plans=Depends(service)):
    return plans.advance(plan_id, body)


@router.post("/{plan_id}/cancel")
def cancel(plan_id: str, plans=Depends(service)):
    return plans.cancel(plan_id)


@router.get("/{plan_id}/pdf")
def download(plan_id: str, plans=Depends(service)):
    return Response(plans.download(plan_id), media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="roadmap.pdf"', "Cache-Control": "no-store"})
