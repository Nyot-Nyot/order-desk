"""API v1 router aggregation."""

from fastapi import APIRouter

from modules.agent.api.routes import router as agent_router
from modules.approvals.api.routes import router as approvals_router
from modules.audit.api.routes import router as audit_router
from modules.auth.api.routes import router as auth_router
from modules.conversations.api.routes import router as conversations_router
from modules.customers.api.routes import router as customers_router
from modules.dashboard.api.routes import router as dashboard_router
from modules.integrations.meta.api.routes import router as meta_router
from modules.inventory.api.routes import router as inventory_router
from modules.messaging.api.routes import router as webhooks_router
from modules.orders.api.routes import router as orders_router
from modules.products.api.routes import router as products_router
from modules.quotations.api.routes import router as quotations_router
from modules.settings.api.routes import router as settings_router
from modules.users.api.routes import router as users_router
from modules.workflows.api.routes import router as workflows_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(customers_router)
api_v1_router.include_router(products_router)
api_v1_router.include_router(inventory_router)
api_v1_router.include_router(agent_router)
api_v1_router.include_router(orders_router)
api_v1_router.include_router(quotations_router)
api_v1_router.include_router(approvals_router)
api_v1_router.include_router(workflows_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(settings_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(conversations_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(meta_router)
api_v1_router.include_router(webhooks_router)
