from fastapi import APIRouter

from app.administrative import department_routes
from app.administrative import routes as administrative
from app.api.routes import login, private, users
from app.core.config import settings
from app.cost_centers import routes as cost_centers
from app.employees import routes as employees
from app.positions import routes as positions

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(administrative.router)
api_router.include_router(department_routes.router)
api_router.include_router(positions.router)
api_router.include_router(cost_centers.router)
api_router.include_router(employees.router)


if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
