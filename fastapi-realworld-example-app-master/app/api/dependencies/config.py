from fastapi import Depends

from app.core.config import get_app_settings
from app.core.settings.app import AppSettings


def get_settings(
    settings: AppSettings = Depends(get_app_settings),
) -> AppSettings:
    return settings