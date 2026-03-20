from typing import List, Optional

from asyncpg import Connection, Record

from app.db.errors import EntityDoesNotExist
from app.db.queries.queries import queries
from app.db.repositories.base import BaseRepository
from app.db.repositories.profiles import ProfilesRepository
from app.models.domain.articles import Article
from app.models.domain.comments import Comment
from app.models.domain.profiles import Profile
from app.models.domain.users import User


class CommentsRepository(BaseRepository):
    def __init__(self, conn: Connection) -> None:
        super().__init__(conn)
        self._profiles_repo = ProfilesRepository(conn)

    async def get_comment_by_id(
        self,
        *,
        comment_id: int,
        article: Article,
        user: Optional[User] = None,
    ) -> Comment:
        comment_row = await queries.get_comment_by_id_and_slug(
            self.connection,
            comment_id=comment_id,
            article_slug=article.slug,
        )
        if comment_row:
            return await self._get_comment_from_db_record(
                comment_row=comment_row,
                author_username=comment_row["author_username"],
                requested_user=user,
            )

        raise EntityDoesNotExist(
            "comment with id {0} does not exist".format(comment_id),
        )

    async def get_comments_for_article(
        self,
        *,
        article: Article,
        user: Optional[User] = None,
    ) -> List[Comment]:
        comments_rows = await queries.get_comments_for_article_by_slug(
            self.connection,
            slug=article.slug,
        )

        if not comments_rows:
            return []

        author_usernames = [row["author_username"] for row in comments_rows]
        profiles_map = await self._bulk_get_profiles_by_usernames(
            usernames=author_usernames,
            requested_user=user,
        )

        return [
            Comment(
                id_=comment_row["id"],
                body=comment_row["body"],
                author=profiles_map.get(comment_row["author_username"]),
                created_at=comment_row["created_at"],
                updated_at=comment_row["updated_at"],
            )
            for comment_row in comments_rows
        ]

    async def create_comment_for_article(
        self,
        *,
        body: str,
        article: Article,
        user: User,
    ) -> Comment:
        comment_row = await queries.create_new_comment(
            self.connection,
            body=body,
            article_slug=article.slug,
            author_username=user.username,
        )
        return await self._get_comment_from_db_record(
            comment_row=comment_row,
            author_username=comment_row["author_username"],
            requested_user=user,
        )

    async def delete_comment(self, *, comment: Comment) -> None:
        await queries.delete_comment_by_id(
            self.connection,
            comment_id=comment.id_,
            author_username=comment.author.username,
        )

    async def _get_comment_from_db_record(
        self,
        *,
        comment_row: Record,
        author_username: str,
        requested_user: Optional[User],
    ) -> Comment:
        return Comment(
            id_=comment_row["id"],
            body=comment_row["body"],
            author=await self._profiles_repo.get_profile_by_username(
                username=author_username,
                requested_user=requested_user,
            ),
            created_at=comment_row["created_at"],
            updated_at=comment_row["updated_at"],
        )

    async def _bulk_get_profiles_by_usernames(
        self,
        *,
        usernames: List[str],
        requested_user: Optional[User],
    ) -> dict:
        if not usernames:
            return {}

        unique_usernames = list(set(usernames))
        placeholders = ", ".join(f"${i+1}" for i in range(len(unique_usernames)))

        if requested_user:
            query = f"""
                SELECT 
                    u.username,
                    u.bio,
                    u.image,
                    CASE WHEN f.following_id IS NOT NULL THEN TRUE ELSE FALSE END as following
                FROM users u
                LEFT JOIN followers_to_followings f ON 
                    f.follower_id = (SELECT id FROM users WHERE username = ${len(unique_usernames) + 1})
                    AND f.following_id = u.id
                WHERE u.username IN ({placeholders})
            """
            rows = await self.connection.fetch(
                query, *unique_usernames, requested_user.username
            )
            return {
                row["username"]: Profile(
                    username=row["username"],
                    bio=row["bio"],
                    image=row["image"],
                    following=row["following"],
                )
                for row in rows
            }
        else:
            query = f"""
                SELECT username, bio, image
                FROM users
                WHERE username IN ({placeholders})
            """
            rows = await self.connection.fetch(query, *unique_usernames)
            return {
                row["username"]: Profile(
                    username=row["username"],
                    bio=row["bio"],
                    image=row["image"],
                )
                for row in rows
            }
