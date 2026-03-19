from typing import Optional

from app.core.settings.app import AppSettings
from app.db.errors import EntityDoesNotExist
from app.db.repositories.users import UsersRepository
from app.models.domain.users import User, UserInDB
from app.models.schemas.users import UserInCreate, UserInLogin, UserInUpdate
from app.services import jwt


class UsersService:
    def __init__(self, users_repo: UsersRepository, settings: AppSettings) -> None:
        self._users_repo = users_repo
        self._settings = settings

    async def login(self, user_login: UserInLogin) -> Optional[UserInDB]:
        try:
            user = await self._users_repo.get_user_by_email(email=user_login.email)
        except EntityDoesNotExist:
            return None

        if not user.check_password(user_login.password):
            return None

        return user

    async def register(self, user_create: UserInCreate) -> UserInDB:
        user = await self._users_repo.create_user(
            username=user_create.username,
            email=user_create.email,
            password=user_create.password,
        )
        return user

    async def update_user(
        self,
        current_user: User,
        user_update: UserInUpdate,
    ) -> UserInDB:
        user = await self._users_repo.update_user(
            user=current_user,
            username=user_update.username,
            email=user_update.email,
            password=user_update.password,
            bio=user_update.bio,
            image=user_update.image,
        )
        return user

    async def check_username_is_taken(self, username: str) -> bool:
        try:
            await self._users_repo.get_user_by_username(username=username)
        except EntityDoesNotExist:
            return False
        return True

    async def check_email_is_taken(self, email: str) -> bool:
        try:
            await self._users_repo.get_user_by_email(email=email)
        except EntityDoesNotExist:
            return False
        return True

    def create_access_token(self, user: User) -> str:
        return jwt.create_access_token_for_user(
            user,
            str(self._settings.secret_key.get_secret_value()),
        )
