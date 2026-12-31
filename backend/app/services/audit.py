from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.models import AuditLog, User


def _json_safe(data: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if data is None:
        return None
    result: dict[str, Any] = {}
    for k, v in data.items():
        if hasattr(v, "isoformat"):
            result[k] = v.isoformat()
        elif isinstance(v, (int, float, str, bool)) or v is None:
            result[k] = v
        elif isinstance(v, dict):
            result[k] = _json_safe(v)
        elif isinstance(v, list):
            result[k] = [str(x) if not isinstance(x, (int, float, str, bool, type(None))) else x for x in v]
        else:
            result[k] = str(v)
    return result


def log_audit(
    db: Session,
    *,
    actor: Optional[User],
    action: str,
    entity_type: str,
    entity_id: Optional[str | int],
    description: str,
    old_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_username=actor.username if actor else "system",
        actor_role=actor.role if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        description=description,
        old_values=_json_safe(old_values),
        new_values=_json_safe(new_values),
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
