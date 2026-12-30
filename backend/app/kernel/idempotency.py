import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.kernel.db import Base
from app.kernel.errors import AppError


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"

    idempotency_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    scope: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


def hash_request_payload(payload: object) -> str:
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def get_idempotent_replay(
    session: AsyncSession,
    *,
    scope: str,
    key: str,
    request_hash: str,
) -> tuple[int, dict[str, object]] | None:
    stmt = select(IdempotencyKey).where(
        IdempotencyKey.scope == scope,
        IdempotencyKey.idempotency_key == key,
    )
    record = (await session.execute(stmt)).scalar_one_or_none()
    if record is None:
        return None

    if record.request_hash != request_hash:
        raise AppError(
            code="idempotency_conflict",
            message="Idempotency-Key was already used with a different request payload.",
            status_code=409,
            field="Idempotency-Key",
        )

    body = json.loads(record.response_body)
    return record.status_code, body


async def save_idempotent_response(
    session: AsyncSession,
    *,
    scope: str,
    key: str,
    request_hash: str,
    status_code: int,
    response_body: dict[str, object],
) -> None:
    record = IdempotencyKey(
        scope=scope,
        idempotency_key=key,
        request_hash=request_hash,
        status_code=status_code,
        response_body=json.dumps(response_body, separators=(",", ":"), sort_keys=True, default=str),
    )
    session.add(record)
