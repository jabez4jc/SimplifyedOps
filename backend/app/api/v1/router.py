from fastapi import APIRouter
from app.api.v1 import auth, servers, schedules, costs, credentials, audit

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(servers.router)
api_router.include_router(schedules.router)
api_router.include_router(costs.router)
api_router.include_router(credentials.router)
api_router.include_router(audit.router)
