from fastapi import APIRouter, Body, Depends
from starlette.status import HTTP_201_CREATED

from app.api.dependencies.database import get_repository
from app.core.config import get_app_settings
from app.core.settings.app import AppSettings
from app.db.repositories.users import UsersRepository
from app.models.schemas.users import (
    UserInCreate,
    UserInLogin,
    UserInResponse,
)
from app.services.authentication import login as login_service, register as register_service

router = APIRouter()


@router.post("/login", response_model=UserInResponse, name="auth:login")
async def login(
    user_login: UserInLogin = Body(..., embed=True, alias="user"),
    users_repo: UsersRepository = Depends(get_repository(UsersRepository)),
    settings: AppSettings = Depends(get_app_settings),
) -> UserInResponse:
    user_with_token = await login_service(
        users_repo,
        user_login=user_login,
        settings=settings,
    )
    return UserInResponse(user=user_with_token)


@router.post(
    "",
    status_code=HTTP_201_CREATED,
    response_model=UserInResponse,
    name="auth:register",
)
async def register(
    user_create: UserInCreate = Body(..., embed=True, alias="user"),
    users_repo: UsersRepository = Depends(get_repository(UsersRepository)),
    settings: AppSettings = Depends(get_app_settings),
) -> UserInResponse:
    user_with_token = await register_service(
        users_repo,
        user_create=user_create,
        settings=settings,
    )
    return UserInResponse(user=user_with_token)
