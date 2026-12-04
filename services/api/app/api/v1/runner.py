from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.production.service import bootstrap_runner

router = APIRouter(prefix="/runner", tags=["runner"])


class RunnerBootstrapResponse(BaseModel):
    run_id: str
    stage: str
    input_url: str
    input_sha256: str
    output_url: str
    expires_at: int


@router.post("/bootstrap", response_model=RunnerBootstrapResponse)
def runner_bootstrap(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str, Header(min_length=20, max_length=4096)],
) -> RunnerBootstrapResponse:
    prefix = "Bearer "
    if not authorization.startswith(prefix):
        from app.core.errors import UnauthorizedError

        raise UnauthorizedError("runner_capability_required", "Runner capability is required")
    payload = bootstrap_runner(session, settings, token=authorization.removeprefix(prefix))
    session.commit()
    return RunnerBootstrapResponse.model_validate(payload)
