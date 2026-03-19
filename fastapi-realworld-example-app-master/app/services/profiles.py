from fastapi import HTTPException
from starlette.status import HTTP_400_BAD_REQUEST

from app.db.repositories.profiles import ProfilesRepository
from app.models.domain.profiles import Profile
from app.models.domain.users import User
from app.resources import strings


async def follow_user(
    profiles_repo: ProfilesRepository,
    *,
    target_profile: Profile,
    current_user: User,
) -> Profile:
    if current_user.username == target_profile.username:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=strings.UNABLE_TO_FOLLOW_YOURSELF,
        )

    if target_profile.following:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=strings.USER_IS_ALREADY_FOLLOWED,
        )

    await profiles_repo.add_user_into_followers(
        target_user=target_profile,
        requested_user=current_user,
    )

    return target_profile.copy(update={"following": True})


async def unfollow_user(
    profiles_repo: ProfilesRepository,
    *,
    target_profile: Profile,
    current_user: User,
) -> Profile:
    if current_user.username == target_profile.username:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=strings.UNABLE_TO_UNSUBSCRIBE_FROM_YOURSELF,
        )

    if not target_profile.following:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=strings.USER_IS_NOT_FOLLOWED,
        )

    await profiles_repo.remove_user_from_followers(
        target_user=target_profile,
        requested_user=current_user,
    )

    return target_profile.copy(update={"following": False})