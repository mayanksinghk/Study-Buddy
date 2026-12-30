from dataclasses import dataclass

from app.config import DeploymentMode, Settings, get_settings


@dataclass(frozen=True)
class Entitlements:
    max_active_cohorts: int | None
    anti_repeat_history_window: int
    allow_private_bank: bool
    custom_pdf_header: bool
    managed_notifications: bool


def get_entitlements(settings: Settings | None = None) -> Entitlements:
    cfg = settings or get_settings()

    if cfg.deployment_mode == DeploymentMode.SELF_HOSTED:
        return Entitlements(
            max_active_cohorts=None,
            anti_repeat_history_window=3,
            allow_private_bank=True,
            custom_pdf_header=True,
            managed_notifications=False,
        )

    # Default hosted free/starter baseline; billing module refines per-tenant overrides.
    return Entitlements(
        max_active_cohorts=2,
        anti_repeat_history_window=3,
        allow_private_bank=False,
        custom_pdf_header=False,
        managed_notifications=True,
    )
