from app.core.settings.app import AppSettings
from app.db.repositories.users import UsersRepository
from app.models.domain.users import User
from app.models.schemas.users import UserInUpdate, UserWithToken
from app.services import jwt
from app.services.authentication import check_email_is_taken, check_username_is_taken


class UsersService:
    def __init__(self, users_repo: UsersRepository, settings: AppSettings):
        self._users_repo = users_repo
        self._settings = settings

    async def get_current_user(self, user: User) -> UserWithToken:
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

    async def update_user(self, current_user: User, user_update: UserInUpdate) -> UserWithToken:
        if user_update.username and user_update.username != current_user.username:
            if await check_username_is_taken(self._users_repo, user_update.username):
                raise UsernameTakenError()

        if user_update.email and user_update.email != current_user.email:
            if await check_email_is_taken(self._users_repo, user_update.email):
                raise EmailTakenError()

        user = await self._users_repo.update_user(user=current_user, **user_update.dict())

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


class UsernameTakenError(Exception):
    pass


class EmailTakenError(Exception):
    pass
