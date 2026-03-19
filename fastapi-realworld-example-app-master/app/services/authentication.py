from fastapi import HTTPException
from starlette.status import HTTP_201_CREATED, HTTP_400_BAD_REQUEST

from app.core.config import get_app_settings
from app.core.settings.app import AppSettings
from app.db.errors import EntityDoesNotExist
from app.db.repositories.users import UsersRepository
from app.models.domain.users import User
from app.models.schemas.users import UserInCreate, UserInLogin, UserWithToken
from app.resources import strings
from app.services import jwt
from app.services.users import check_email_is_taken, check_username_is_taken, generate_user_response


async def login(
    users_repo: UsersRepository,
    *,
    user_login: UserInLogin,
    settings: AppSettings,
) -> UserWithToken:
    wrong_login_error = HTTPException(
        status_code=HTTP_400_BAD_REQUEST,
        detail=strings.INCORRECT_LOGIN_INPUT,
    )

    try:
        user = await users_repo.get_user_by_email(email=user_login.email)
    except EntityDoesNotExist as existence_error:
        raise wrong_login_error from existence_error

    if not user.check_password(user_login.password):
        raise wrong_login_error

    return generate_user_response(user, settings)


async def register(
    users_repo: UsersRepository,
    *,
    user_create: UserInCreate,
    settings: AppSettings,
) -> UserWithToken:
    if await check_username_is_taken(users_repo, user_create.username):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=strings.USERNAME_TAKEN,
        )

    if await check_email_is_taken(users_repo, user_create.email):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=strings.EMAIL_TAKEN,
        )

    user = await users_repo.create_user(**user_create.dict())
    return generate_user_response(user, settings)
