from fastapi import APIRouter

from app.api.v1 import (
    admin_rescue,
    admin_users,
    animals,
    assistant,
    auth,
    emergency_reports,
    lost_found,
    notifications,
    rescuers,
    uploads,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(admin_users.router)
api_router.include_router(admin_users.stats_router)
api_router.include_router(uploads.router)
api_router.include_router(emergency_reports.router)
api_router.include_router(emergency_reports.admin_router)
api_router.include_router(notifications.router)
api_router.include_router(rescuers.router)
api_router.include_router(admin_rescue.router)
api_router.include_router(lost_found.router)
api_router.include_router(animals.router)
api_router.include_router(assistant.router)
