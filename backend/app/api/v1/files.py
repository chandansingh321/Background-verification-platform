from fastapi import APIRouter
from fastapi.responses import Response

from app.services import workflow

router = APIRouter(tags=["files"])


@router.get("/files/{token}")
async def preview_file(token: str) -> Response:
    data, content_type = await workflow.read_preview(token)
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "no-store"})
