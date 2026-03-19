from app.db.repositories.profiles import ProfilesRepository
from app.models.domain.profiles import Profile
from app.models.domain.users import User


class ProfilesService:
    def __init__(self, profiles_repo: ProfilesRepository):
        self._profiles_repo = profiles_repo

    async def follow_user(self, profile: Profile, user: User) -> Profile:
        if user.username == profile.username:
            raise CannotFollowYourselfError()

        if profile.following:
            raise AlreadyFollowingError()

        await self._profiles_repo.add_user_into_followers(
            target_user=profile,
            requested_user=user,
        )

        return profile.copy(update={"following": True})

    async def unfollow_user(self, profile: Profile, user: User) -> Profile:
        if user.username == profile.username:
            raise CannotUnfollowYourselfError()

        if not profile.following:
            raise NotFollowingError()

        await self._profiles_repo.remove_user_from_followers(
            target_user=profile,
            requested_user=user,
        )

        return profile.copy(update={"following": False})


class CannotFollowYourselfError(Exception):
    pass


class AlreadyFollowingError(Exception):
    pass


class CannotUnfollowYourselfError(Exception):
    pass


class NotFollowingError(Exception):
    pass
