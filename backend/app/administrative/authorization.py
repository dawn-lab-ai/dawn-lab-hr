import uuid
from dataclasses import dataclass
from enum import StrEnum

from app.models import User


class AdministrativeResource(StrEnum):
    COMPANY = "company"
    DEPARTMENT = "department"
    POSITION = "position"
    COST_CENTER = "cost_center"
    EMPLOYEE = "employee"


class AdministrativeAction(StrEnum):
    READ = "read"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"


@dataclass(frozen=True)
class AdministrativeContext:
    company_id: uuid.UUID | None = None


class AuthorizationDenied(Exception):
    pass


_ALLOWED = {
    (AdministrativeResource.COMPANY, AdministrativeAction.READ),
    (AdministrativeResource.COMPANY, AdministrativeAction.CREATE),
    (AdministrativeResource.COMPANY, AdministrativeAction.UPDATE),
    (AdministrativeResource.COMPANY, AdministrativeAction.DELETE),
    (AdministrativeResource.DEPARTMENT, AdministrativeAction.READ),
    (AdministrativeResource.DEPARTMENT, AdministrativeAction.CREATE),
    (AdministrativeResource.DEPARTMENT, AdministrativeAction.UPDATE),
    (AdministrativeResource.DEPARTMENT, AdministrativeAction.DELETE),
    (AdministrativeResource.POSITION, AdministrativeAction.READ),
    (AdministrativeResource.POSITION, AdministrativeAction.CREATE),
    (AdministrativeResource.POSITION, AdministrativeAction.UPDATE),
    (AdministrativeResource.POSITION, AdministrativeAction.DELETE),
    (AdministrativeResource.COST_CENTER, AdministrativeAction.READ),
    (AdministrativeResource.COST_CENTER, AdministrativeAction.CREATE),
    (AdministrativeResource.COST_CENTER, AdministrativeAction.UPDATE),
    (AdministrativeResource.COST_CENTER, AdministrativeAction.DELETE),
    (AdministrativeResource.EMPLOYEE, AdministrativeAction.READ),
    (AdministrativeResource.EMPLOYEE, AdministrativeAction.CREATE),
    (AdministrativeResource.EMPLOYEE, AdministrativeAction.UPDATE),
    (AdministrativeResource.EMPLOYEE, AdministrativeAction.DELETE),
}


def authorize(
    *,
    operator: User,
    resource: AdministrativeResource,
    action: AdministrativeAction,
    context: AdministrativeContext,
) -> None:
    """Central policy seam for every administrative read and command."""
    _ = context  # Reserved for current and future administrative ownership rules.
    if operator.is_active and (resource, action) in _ALLOWED:
        return
    raise AuthorizationDenied
