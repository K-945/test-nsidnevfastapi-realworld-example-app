from typing import Callable, Optional, Protocol, runtime_checkable

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from starlette import requests, status
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.deps.config import get_settings
from app.api.deps.database import get_repository
from app.core.settings.app import AppSettings
from app.db.errors import EntityDoesNotExist
from app.db.repositories.users import UsersRepository
from app.models.domain.users import User
from app.resources import strings
from app.services import jwt

HEADER_KEY = "Authorization"


class RWAPIKeyHeader(APIKeyHeader):
    async def __call__(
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


@runtime_checkable
class TokenDecoder(Protocol):
    def decode(self, token: str) -> str:
        ...


class JWTTokenDecoder:
    def __init__(self, secret_key: str) -> None:
        self._secret_key = secret_key

    def decode(self, token: str) -> str:
        return jwt.get_username_from_token(token, self._secret_key)


@runtime_checkable
class UserProvider(Protocol):
    async def get_user_by_username(self, username: str) -> User:
        ...


class DatabaseUserProvider:
    def __init__(self, users_repo: UsersRepository) -> None:
        self._users_repo = users_repo

    async def get_user_by_username(self, username: str) -> User:
        return await self._users_repo.get_user_by_username(username=username)


def get_token_decoder(settings: AppSettings = Depends(get_settings)) -> TokenDecoder:
    return JWTTokenDecoder(str(settings.secret_key.get_secret_value()))


def _get_authorization_header(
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


def _get_authorization_header_optional(
    authorization: Optional[str] = Security(
        RWAPIKeyHeader(name=HEADER_KEY, auto_error=False),
    ),
    settings: AppSettings = Depends(get_settings),
) -> str:
    if authorization:
        return _get_authorization_header(authorization, settings)

    return ""


def get_user_provider(
    users_repo: UsersRepository = Depends(get_repository(UsersRepository)),
) -> UserProvider:
    return DatabaseUserProvider(users_repo)


async def get_current_user(
    user_provider: UserProvider = Depends(get_user_provider),
    token: str = Depends(_get_authorization_header),
    token_decoder: TokenDecoder = Depends(get_token_decoder),
) -> User:
    try:
        username = token_decoder.decode(token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=strings.MALFORMED_PAYLOAD,
        )

    try:
        return await user_provider.get_user_by_username(username)
    except EntityDoesNotExist:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=strings.MALFORMED_PAYLOAD,
        )


async def get_current_user_optional(
    user_provider: UserProvider = Depends(get_user_provider),
    token: str = Depends(_get_authorization_header_optional),
    token_decoder: TokenDecoder = Depends(get_token_decoder),
) -> Optional[User]:
    if token:
        return await get_current_user(user_provider, token, token_decoder)

    return None


def get_current_user_authorizer(*, required: bool = True) -> Callable:
    return get_current_user if required else get_current_user_optional
