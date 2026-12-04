from fastapi import APIRouter

from app.api.v1.approvals import router as approvals_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.execution import router as execution_router
from app.api.v1.finance import router as finance_router
from app.api.v1.finance import webhook_router
from app.api.v1.learning import router as learning_router
from app.api.v1.opportunities import router as opportunities_router
from app.api.v1.research import router as research_router
from app.api.v1.runner import router as runner_router
from app.api.v1.scoring import router as scoring_router
from app.api.v1.sources import router as sources_router

router = APIRouter(prefix="/api/v1")
router.include_router(approvals_router)
router.include_router(dashboard_router)
router.include_router(execution_router)
router.include_router(finance_router)
router.include_router(learning_router)
router.include_router(opportunities_router)
router.include_router(research_router)
router.include_router(runner_router)
router.include_router(sources_router)
router.include_router(scoring_router)
router.include_router(webhook_router)
