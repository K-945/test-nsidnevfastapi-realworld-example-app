from app.core.settings.app import AppSettings
from app.db.errors import EntityDoesNotExist
from app.db.repositories.users import UsersRepository
from app.models.schemas.users import UserInCreate, UserInLogin, UserWithToken
from app.services import jwt
from app.services.authentication import check_email_is_taken, check_username_is_taken


class AuthService:
    def __init__(self, users_repo: UsersRepository, settings: AppSettings):
        self._users_repo = users_repo
        self._settings = settings

    async def login(self, user_login: UserInLogin) -> UserWithToken:
        try:
            user = await self._users_repo.get_user_by_email(email=user_login.email)
        except EntityDoesNotExist as existence_error:
            raise InvalidCredentialsError() from existence_error

        if not user.check_password(user_login.password):
            raise InvalidCredentialsError()

        token = jwt.create_access_token_for_user(
            user,
            str(self._settings.secret_key.get_secret_value()),
        )
        return UserWithToken(
            username=user.username,
            email=user.email,
            bio=user.bio,
            image=user.image,
            token=token,
        )

    async def register(self, user_create: UserInCreate) -> UserWithToken:
        if await check_username_is_taken(self._users_repo, user_create.username):
            raise UsernameTakenError()

        if await check_email_is_taken(self._users_repo, user_create.email):
            raise EmailTakenError()

        user = await self._users_repo.create_user(**user_create.dict())

        token = jwt.create_access_token_for_user(
            user,
            str(self._settings.secret_key.get_secret_value()),
        )
        return UserWithToken(
            username=user.username,
            email=user.email,
            bio=user.bio,
            image=user.image,
            token=token,
        )


class InvalidCredentialsError(Exception):
    pass


class UsernameTakenError(Exception):
    pass


class EmailTakenError(Exception):
    pass
