from fastapi import APIRouter

from app.api.v1.activities import router as activities_router
from app.api.v1.agents import router as agents_router
from app.api.v1.monitoring import router as monitoring_router
from app.api.v1.ai_tasks import router as ai_tasks_router
from app.api.v1.analyze import router as analyze_router
from app.api.v1.auth import router as auth_router
from app.api.v1.capability_items import router as capability_items_router
from app.api.v1.companies import router as companies_router
from app.api.v1.tenders import router as tenders_router
from app.api.v1.users import router as users_router

v1_router = APIRouter(prefix="/api/v1")

v1_router.include_router(auth_router, prefix="/auth", tags=["auth"])
v1_router.include_router(users_router, prefix="/users", tags=["users"])
v1_router.include_router(tenders_router, prefix="/tenders", tags=["tenders"])
v1_router.include_router(activities_router, prefix="/tenders", tags=["activities"])
v1_router.include_router(analyze_router, prefix="/tenders", tags=["analysis"])
v1_router.include_router(companies_router, prefix="/companies", tags=["companies"])
v1_router.include_router(capability_items_router, prefix="/companies", tags=["companies"])
v1_router.include_router(agents_router, prefix="/agents", tags=["agents"])
v1_router.include_router(ai_tasks_router, prefix="/ai-tasks", tags=["ai-tasks"])
v1_router.include_router(monitoring_router, prefix="/monitoring", tags=["monitoring"])
