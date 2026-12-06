from fastapi import APIRouter

from app.schemas.requests import ApplicantLogin, ApplicantRegister
from app.services import workflow

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
async def register(body: ApplicantRegister) -> dict:
    return await workflow.register_applicant(body.model_dump())


@router.post("/login")
async def login(body: ApplicantLogin) -> dict:
    return await workflow.login_applicant(body.email, body.password)
