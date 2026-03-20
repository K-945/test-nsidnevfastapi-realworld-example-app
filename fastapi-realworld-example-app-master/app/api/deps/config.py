from typing import AsyncGenerator

from fastapi import Depends

from app.core.config import get_app_settings
from app.core.settings.app import AppSettings


def get_settings() -> AppSettings:
    return get_app_settings()
