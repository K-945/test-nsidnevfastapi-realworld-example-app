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
        """批量获取用户 profiles，减少 N+1 查询问题"""
        if not usernames:
            return {}

        users = await self._users_repo.get_users_by_usernames(usernames=usernames)

        profiles_map: Dict[str, Profile] = {}
        for user in users:
            profiles_map[user.username] = Profile(
                username=user.username,
                bio=user.bio,
                image=user.image,
                following=False,
            )

        if requested_user and usernames:
            followings = await self._is_users_following_for_another_user(
                target_usernames=usernames,
                requested_user=requested_user,
            )
            for username, is_following in followings.items():
                if username in profiles_map:
                    profiles_map[username].following = is_following

        return profiles_map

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

    async def _is_users_following_for_another_user(
        self,
        *,
        target_usernames: List[str],
        requested_user: UserLike,
    ) -> Dict[str, bool]:
        """批量检查 requested_user 是否关注了多个用户"""
        if not target_usernames:
            return {}

        query = """
            SELECT u.username,
                   CASE WHEN f.following_id IS NOT NULL THEN TRUE ELSE FALSE END AS is_following
            FROM users u
            LEFT JOIN followers_to_followings f ON u.id = f.following_id
                AND f.follower_id = (SELECT id FROM users WHERE username = $1)
            WHERE u.username = ANY($2)
        """
        rows = await self.connection.fetch(
            query, requested_user.username, target_usernames
        )

        return {row["username"]: row["is_following"] for row in rows}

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
