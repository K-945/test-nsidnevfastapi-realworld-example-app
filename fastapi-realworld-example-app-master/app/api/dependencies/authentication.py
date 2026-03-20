# noqa:WPS201
from typing import Callable, Optional

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from starlette import requests, status
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.dependencies.config import get_settings
from app.api.dependencies.database import get_repository
from app.core.settings.app import AppSettings
from app.db.errors import EntityDoesNotExist
from app.db.repositories.users import UsersRepository
from app.models.domain.users import User
from app.resources import strings
from app.services import jwt

HEADER_KEY = "Authorization"


class RWAPIKeyHeader(APIKeyHeader):
    async def __call__(  # noqa: WPS610
        self,
        request: requests.Request,
    ) -> Optional[str]:
        try:
            return await super().__call__(request)
        except StarletteHTTPException as original_auth_exc:
            raise HTTPException(
                status_code=original_auth_exc.status_code,
                detail=strings.AUTHENTICATION_REQUIRED,
            )


def get_authorization_header_retriever(
    *,
    required: bool = True,
) -> Callable:  # type: ignore
    return get_authorization_header if required else get_authorization_header_optional


def get_authorization_header(
    api_key: str = Security(RWAPIKeyHeader(name=HEADER_KEY)),
    settings: AppSettings = Depends(get_settings),
) -> str:
    try:
        token_prefix, token = api_key.split(" ")
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=strings.WRONG_TOKEN_PREFIX,
        )
    if token_prefix != settings.jwt_token_prefix:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=strings.WRONG_TOKEN_PREFIX,
        )

    return token


def get_authorization_header_optional(
    authorization: Optional[str] = Security(
        RWAPIKeyHeader(name=HEADER_KEY, auto_error=False),
    ),
    settings: AppSettings = Depends(get_settings),
) -> str:
    if authorization:
        return get_authorization_header(authorization, settings)

    return ""


def get_username_from_token(
    token: str = Depends(get_authorization_header),
    settings: AppSettings = Depends(get_settings),
) -> str:
    try:
        return jwt.get_username_from_token(
            token,
            str(settings.secret_key.get_secret_value()),
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=strings.MALFORMED_PAYLOAD,
        )


def get_username_from_token_optional(
    token: str = Depends(get_authorization_header_optional),
    settings: AppSettings = Depends(get_settings),
) -> Optional[str]:
    if not token:
        return None

    try:
        return jwt.get_username_from_token(
            token,
            str(settings.secret_key.get_secret_value()),
        )
    except ValueError:
        return None


async def get_current_user(
    users_repo: UsersRepository = Depends(get_repository(UsersRepository)),
    username: str = Depends(get_username_from_token),
) -> User:
    try:
        return await users_repo.get_user_by_username(username=username)
    except EntityDoesNotExist:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=strings.MALFORMED_PAYLOAD,
        )


async def get_current_optional_user(
    users_repo: UsersRepository = Depends(get_repository(UsersRepository)),
    username: Optional[str] = Depends(get_username_from_token_optional),
) -> Optional[User]:
    if not username:
        return None

    try:
        return await users_repo.get_user_by_username(username=username)
    except EntityDoesNotExist:
        return None


def get_current_user_authorizer(*, required: bool = True) -> Callable:  # type: ignore
    return get_current_user if required else get_current_optional_user
