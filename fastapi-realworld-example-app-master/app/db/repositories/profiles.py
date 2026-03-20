from typing import Dict, List, Optional, Union

from asyncpg import Connection

from app.db.queries.queries import queries
from app.db.repositories.base import BaseRepository
from app.db.repositories.users import UsersRepository
from app.models.domain.profiles import Profile
from app.models.domain.users import User

UserLike = Union[User, Profile]


class ProfilesRepository(BaseRepository):
    def __init__(self, conn: Connection):
        super().__init__(conn)
        self._users_repo = UsersRepository(conn)

    async def get_profile_by_username(
        self,
        *,
        username: str,
        requested_user: Optional[UserLike],
    ) -> Profile:
        user = await self._users_repo.get_user_by_username(username=username)

        profile = Profile(username=user.username, bio=user.bio, image=user.image)
        if requested_user:
            profile.following = await self.is_user_following_for_another_user(
                target_user=user,
                requested_user=requested_user,
            )

        return profile

    async def get_profiles_by_usernames(
        self,
        *,
        usernames: List[str],
        requested_user: Optional[UserLike],
    ) -> Dict[str, Profile]:
        if not usernames:
            return {}

        users_rows = await queries.get_users_by_usernames(
            self.connection,
            usernames=usernames,
        )

        profiles = {
            row["username"]: Profile(
                username=row["username"],
                bio=row["bio"] or "",
                image=row["image"],
            )
            for row in users_rows
        }

        if requested_user:
            following_rows = await queries.get_following_status_for_usernames(
                self.connection,
                follower_username=requested_user.username,
                following_usernames=usernames,
            )
            for row in following_rows:
                username = row["following_username"]
                if username in profiles:
                    profiles[username].following = row["is_following"]

        return profiles

    async def is_user_following_for_another_user(
        self,
        *,
        target_user: UserLike,
        requested_user: UserLike,
    ) -> bool:
        return (
            await queries.is_user_following_for_another(
                self.connection,
                follower_username=requested_user.username,
                following_username=target_user.username,
            )
        )["is_following"]

    async def add_user_into_followers(
        self,
        *,
        target_user: UserLike,
        requested_user: UserLike,
    ) -> None:
        async with self.connection.transaction():
            await queries.subscribe_user_to_another(
                self.connection,
                follower_username=requested_user.username,
                following_username=target_user.username,
            )

    async def remove_user_from_followers(
        self,
        *,
        target_user: UserLike,
        requested_user: UserLike,
    ) -> None:
        async with self.connection.transaction():
            await queries.unsubscribe_user_from_another(
                self.connection,
                follower_username=requested_user.username,
                following_username=target_user.username,
            )
