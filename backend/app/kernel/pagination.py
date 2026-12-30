import base64
import json
from dataclasses import dataclass

from app.kernel.errors import AppError


@dataclass(frozen=True)
class Page[T]:
    items: list[T]
    next_cursor: str | None


def encode_cursor(payload: dict[str, str | int]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> dict[str, str | int]:
    padded = cursor + "=" * (-len(cursor) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise AppError(
            code="invalid_cursor",
            message="Pagination cursor is malformed.",
            status_code=400,
            field="cursor",
        ) from exc

    if not isinstance(data, dict):
        raise AppError(
            code="invalid_cursor",
            message="Pagination cursor payload must be an object.",
            status_code=400,
            field="cursor",
        )
    return data
