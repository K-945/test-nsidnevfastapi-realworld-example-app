from functools import lru_cache
from typing import Dict, Type

from fastapi import Request

from app.core.settings.app import AppSettings
from app.core.settings.base import AppEnvTypes, BaseAppSettings
from app.core.settings.development import DevAppSettings
from app.core.settings.production import ProdAppSettings
from app.core.settings.test import TestAppSettings

environments: Dict[AppEnvTypes, Type[AppSettings]] = {
    AppEnvTypes.dev: DevAppSettings,
    AppEnvTypes.prod: ProdAppSettings,
    AppEnvTypes.test: TestAppSettings,
}


@lru_cache
def _get_cached_settings(app_env: AppEnvTypes) -> AppSettings:
    config = environments[app_env]
    return config()


def get_settings() -> AppSettings:
    app_env = BaseAppSettings().app_env
    return _get_cached_settings(app_env)


def get_settings_from_request(request: Request) -> AppSettings:
    return get_settings()
