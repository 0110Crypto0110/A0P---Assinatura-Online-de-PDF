"""Registro no log de auditoria append-only (REQ-55, REQ-56)."""
import uuid
from typing import Optional

from sqlalchemy.orm import Session as DbSession

from app.db.models import AuditLog


def record(db: DbSession, action: str, result: str, ip: str, user_agent: str,
           user_id: Optional[uuid.UUID] = None) -> None:
    """Adiciona o registro à transação atual. Quem chama faz o commit."""
    db.add(AuditLog(action=action, result=result, ip=ip,
                    user_agent=user_agent[:512], user_id=user_id))
