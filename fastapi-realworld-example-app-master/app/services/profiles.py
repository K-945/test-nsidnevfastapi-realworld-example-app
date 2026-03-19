from typing import Optional

from app.db.errors import EntityDoesNotExist
from app.db.repositories.profiles import ProfilesRepository
from app.models.domain.profiles import Profile
from app.models.domain.users import User


class ProfilesService:
    def __init__(self, profiles_repo: ProfilesRepository) -> None:
        self._profiles_repo = profiles_repo

    async def get_profile_by_username(
        self,
        username: str,
        requested_user: Optional[User] = None,
    ) -> Optional[Profile]:
        try:
            return await self._profiles_repo.get_profile_by_username(
                username=username,
                requested_user=requested_user,
            )
        except EntityDoesNotExist:
            return None

    async def follow_user(
        self,
        target_profile: Profile,
        current_user: User,
    ) -> Profile:
        await self._profiles_repo.add_user_into_followers(
            target_user=target_profile,
            requested_user=current_user,
        )
        return target_profile.copy(update={"following": True})

    async def unfollow_user(
        self,
        target_profile: Profile,
        current_user: User,
    ) -> Profile:
        await self._profiles_repo.remove_user_from_followers(
            target_user=target_profile,
            requested_user=current_user,
        )
        return target_profile.copy(update={"following": False})

    def can_follow(self, profile: Profile, current_user: User) -> bool:
        return current_user.username != profile.username

    def is_following(self, profile: Profile) -> bool:
        return profile.following
