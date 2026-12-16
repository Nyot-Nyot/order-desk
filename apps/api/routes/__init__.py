"""API v1 router aggregation."""

from fastapi import APIRouter

from modules.auth.api.routes import router as auth_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
