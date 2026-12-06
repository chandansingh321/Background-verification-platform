from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.dependencies.auth import bearer_token
from app.schemas.requests import OtpRequest, OtpVerify
from app.services import workflow

router = APIRouter(tags=["applications"])


@router.post("/applications", status_code=201)
async def create_application(token: str = Depends(bearer_token)) -> dict:
    return await workflow.create_application(token)


@router.post("/applications/submit")
async def submit_application(token: str = Depends(bearer_token)) -> dict:
    return await workflow.submit_application(token)


@router.post("/applications/documents", status_code=201)
async def upload_document(
    category: str = Form(),
    document_type: str = Form(),
    file: UploadFile = File(),
    token: str = Depends(bearer_token),
) -> dict:
    return await workflow.add_document(
        token,
        category=category,
        document_type=document_type,
        upload=file,
    )


@router.delete("/applications/documents/{document_id}", status_code=204)
async def delete_document(document_id: str, token: str = Depends(bearer_token)) -> None:
    await workflow.remove_document(token, document_id)


@router.post("/otp/request")
async def request_otp(body: OtpRequest) -> dict:
    return await workflow.request_otp(body.phone)


@router.post("/otp/verify")
async def verify_otp(body: OtpVerify) -> dict:
    return await workflow.verify_otp(body.phone, body.code.strip())


@router.get("/applicant/home")
async def read_home(token: str = Depends(bearer_token)) -> dict:
    return await workflow.applicant_home(token)


@router.get("/applicant/application")
async def read_own_application(token: str = Depends(bearer_token)) -> dict:
    return await workflow.applicant_application(token)
