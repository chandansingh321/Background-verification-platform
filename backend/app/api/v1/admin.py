from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import current_admin
from app.schemas.requests import AdminLogin, ReviewDecision
from app.services import workflow

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/login")
async def login(body: AdminLogin) -> dict:
    return await workflow.login_admin(body.email, body.password)


@router.get("/summary")
async def summary(_examiner: str = Depends(current_admin)) -> dict:
    return await workflow.admin_summary()


@router.get("/applications")
async def list_applications(
    q: str = Query(default=""),
    status: str | None = None,
    document_status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    _examiner: str = Depends(current_admin),
) -> dict:
    return await workflow.admin_applications(
        query=q,
        status=status or None,
        document_status=document_status or None,
        page=page,
        page_size=page_size,
    )


@router.get("/applications/{application_id}")
async def application_detail(application_id: str, _examiner: str = Depends(current_admin)) -> dict:
    return await workflow.admin_application_detail(application_id)


@router.post("/documents/{document_id}/decision")
async def document_decision(
    document_id: str,
    body: ReviewDecision,
    examiner: str = Depends(current_admin),
) -> dict:
    return await workflow.decide_document(
        examiner,
        document_id,
        decision=body.decision,
        comment=body.comment,
    )


@router.post("/applications/{application_id}/decision")
async def application_decision(
    application_id: str,
    body: ReviewDecision,
    examiner: str = Depends(current_admin),
) -> dict:
    return await workflow.decide_application(
        examiner,
        application_id,
        decision=body.decision,
        comment=body.comment,
    )


@router.get("/documents/{document_id}/preview")
async def document_preview(document_id: str, _examiner: str = Depends(current_admin)) -> dict:
    return await workflow.preview_link(document_id)
