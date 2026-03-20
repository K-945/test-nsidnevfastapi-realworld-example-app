from typing import List, Optional, Sequence, Union

from asyncpg import Connection, Record
from pypika import Query

from app.db.errors import EntityDoesNotExist
from app.db.queries.queries import queries
from app.db.queries.tables import (
    Parameter,
    articles,
    articles_to_tags,
    favorites,
    tags as tags_table,
    users,
)
from app.db.repositories.base import BaseRepository
from app.db.repositories.profiles import ProfilesRepository
from app.db.repositories.tags import TagsRepository
from app.models.domain.articles import Article
from app.models.domain.profiles import Profile
from app.models.domain.users import User

AUTHOR_USERNAME_ALIAS = "author_username"
SLUG_ALIAS = "slug"

CAMEL_OR_SNAKE_CASE_TO_WORDS = r"^[a-z\d_\-]+|[A-Z\d_\-][^A-Z\d_\-]*"


class ArticlesRepository(BaseRepository):  # noqa: WPS214
    def __init__(self, conn: Connection) -> None:
        super().__init__(conn)
        self._profiles_repo = ProfilesRepository(conn)
        self._tags_repo = TagsRepository(conn)

    async def create_article(  # noqa: WPS211
        self,
        *,
        slug: str,
        title: str,
        description: str,
        body: str,
        author: User,
        tags: Optional[Sequence[str]] = None,
    ) -> Article:
        async with self.connection.transaction():
            article_row = await queries.create_new_article(
                self.connection,
                slug=slug,
                title=title,
                description=description,
                body=body,
                author_username=author.username,
            )

            if tags:
                await self._tags_repo.create_tags_that_dont_exist(tags=tags)
                await self._link_article_with_tags(slug=slug, tags=tags)

        return await self._get_article_from_db_record(
            article_row=article_row,
            slug=slug,
            author_username=article_row[AUTHOR_USERNAME_ALIAS],
            requested_user=author,
        )

    async def update_article(  # noqa: WPS211
        self,
        *,
        article: Article,
        slug: Optional[str] = None,
        title: Optional[str] = None,
        body: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Article:
        updated_article = article.copy(deep=True)
        updated_article.slug = slug or updated_article.slug
        updated_article.title = title or article.title
        updated_article.body = body or article.body
        updated_article.description = description or article.description

        async with self.connection.transaction():
            updated_article.updated_at = await queries.update_article(
                self.connection,
                slug=article.slug,
                author_username=article.author.username,
                new_slug=updated_article.slug,
                new_title=updated_article.title,
                new_body=updated_article.body,
                new_description=updated_article.description,
            )

        return updated_article

    async def delete_article(self, *, article: Article) -> None:
        async with self.connection.transaction():
            await queries.delete_article(
                self.connection,
                slug=article.slug,
                author_username=article.author.username,
            )

    async def _build_filter_query(
        self,
        *,
        tag: Optional[str] = None,
        author: Optional[str] = None,
        favorited: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple:
        query_params: List[Union[str, int]] = []
        query_params_count = 0

        # fmt: off
        query = Query.from_(
            articles,
        ).select(
            articles.id,
            articles.slug,
            articles.title,
            articles.description,
            articles.body,
            articles.created_at,
            articles.updated_at,
            Query.from_(
                users,
            ).where(
                users.id == articles.author_id,
            ).select(
                users.username,
            ).as_(
                AUTHOR_USERNAME_ALIAS,
            ),
        )
        # fmt: on

        if tag:
            query_params.append(tag)
            query_params_count += 1

            # fmt: off
            query = query.join(
                articles_to_tags,
            ).on(
                (articles.id == articles_to_tags.article_id) & (
                    articles_to_tags.tag == Query.from_(
                        tags_table,
                    ).where(
                        tags_table.tag == Parameter(query_params_count),
                    ).select(
                        tags_table.tag,
                    )
                ),
            )
            # fmt: on

        if author:
            query_params.append(author)
            query_params_count += 1

            # fmt: off
            query = query.join(
                users,
            ).on(
                (articles.author_id == users.id) & (
                    users.id == Query.from_(
                        users,
                    ).where(
                        users.username == Parameter(query_params_count),
                    ).select(
                        users.id,
                    )
                ),
            )
            # fmt: on

        if favorited:
            query_params.append(favorited)
            query_params_count += 1

            # fmt: off
            query = query.join(
                favorites,
            ).on(
                (articles.id == favorites.article_id) & (
                    favorites.user_id == Query.from_(
                        users,
                    ).where(
                        users.username == Parameter(query_params_count),
                    ).select(
                        users.id,
                    )
                ),
            )
            # fmt: on

        query = query.limit(Parameter(query_params_count + 1)).offset(
            Parameter(query_params_count + 2),
        )
        query_params.extend([limit, offset])

        return query, query_params

    async def filter_articles(  # noqa: WPS211
        self,
        *,
        tag: Optional[str] = None,
        author: Optional[str] = None,
        favorited: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        requested_user: Optional[User] = None,
    ) -> List[Article]:
        query, query_params = await self._build_filter_query(
            tag=tag,
            author=author,
            favorited=favorited,
            limit=limit,
            offset=offset,
        )

        articles_rows = await self.connection.fetch(query.get_sql(), *query_params)

        if not articles_rows:
            return []

        slugs = [row[SLUG_ALIAS] for row in articles_rows]
        author_usernames = [row[AUTHOR_USERNAME_ALIAS] for row in articles_rows]

        tags_map = await self._bulk_get_tags_for_articles(slugs)
        favorites_count_map = await self._bulk_get_favorites_count_for_articles(slugs)
        profiles_map = await self._bulk_get_profiles_by_usernames(
            usernames=author_usernames,
            requested_user=requested_user,
        )

        favorited_map = {}
        if requested_user:
            favorited_map = await self._bulk_is_articles_favorited_by_user(
                slugs=slugs,
                user=requested_user,
            )

        return [
            Article(
                id_=article_row["id"],
                slug=article_row[SLUG_ALIAS],
                title=article_row["title"],
                description=article_row["description"],
                body=article_row["body"],
                author=profiles_map.get(article_row[AUTHOR_USERNAME_ALIAS]),
                tags=tags_map.get(article_row[SLUG_ALIAS], []),
                favorites_count=favorites_count_map.get(article_row[SLUG_ALIAS], 0),
                favorited=favorited_map.get(article_row[SLUG_ALIAS], False),
                created_at=article_row["created_at"],
                updated_at=article_row["updated_at"],
            )
            for article_row in articles_rows
        ]

    async def get_articles_for_user_feed(
        self,
        *,
        user: User,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Article]:
        articles_rows = await queries.get_articles_for_feed(
            self.connection,
            follower_username=user.username,
            limit=limit,
            offset=offset,
        )

        if not articles_rows:
            return []

        slugs = [row[SLUG_ALIAS] for row in articles_rows]
        author_usernames = [row[AUTHOR_USERNAME_ALIAS] for row in articles_rows]

        tags_map = await self._bulk_get_tags_for_articles(slugs)
        favorites_count_map = await self._bulk_get_favorites_count_for_articles(slugs)
        profiles_map = await self._bulk_get_profiles_by_usernames(
            usernames=author_usernames,
            requested_user=user,
        )
        favorited_map = await self._bulk_is_articles_favorited_by_user(
            slugs=slugs,
            user=user,
        )

        return [
            Article(
                id_=article_row["id"],
                slug=article_row[SLUG_ALIAS],
                title=article_row["title"],
                description=article_row["description"],
                body=article_row["body"],
                author=profiles_map.get(article_row[AUTHOR_USERNAME_ALIAS]),
                tags=tags_map.get(article_row[SLUG_ALIAS], []),
                favorites_count=favorites_count_map.get(article_row[SLUG_ALIAS], 0),
                favorited=favorited_map.get(article_row[SLUG_ALIAS], False),
                created_at=article_row["created_at"],
                updated_at=article_row["updated_at"],
            )
            for article_row in articles_rows
        ]

    async def get_article_by_slug(
        self,
        *,
        slug: str,
        requested_user: Optional[User] = None,
    ) -> Article:
        article_row = await queries.get_article_by_slug(self.connection, slug=slug)
        if article_row:
            author_username = article_row[AUTHOR_USERNAME_ALIAS]

            author_profile = await self._profiles_repo.get_profile_by_username(
                username=author_username,
                requested_user=requested_user,
            )

            tags = await self.get_tags_for_article_by_slug(slug=slug)
            favorites_count = await self.get_favorites_count_for_article_by_slug(slug=slug)
            favorited = False
            if requested_user:
                favorited = await self.is_article_favorited_by_user(
                    slug=slug,
                    user=requested_user,
                )

            return Article(
                id_=article_row["id"],
                slug=slug,
                title=article_row["title"],
                description=article_row["description"],
                body=article_row["body"],
                author=author_profile,
                tags=tags,
                favorites_count=favorites_count,
                favorited=favorited,
                created_at=article_row["created_at"],
                updated_at=article_row["updated_at"],
            )

        raise EntityDoesNotExist("article with slug {0} does not exist".format(slug))

    async def get_tags_for_article_by_slug(self, *, slug: str) -> List[str]:
        tag_rows = await queries.get_tags_for_article_by_slug(
            self.connection,
            slug=slug,
        )
        return [row["tag"] for row in tag_rows]

    async def get_favorites_count_for_article_by_slug(self, *, slug: str) -> int:
        return (
            await queries.get_favorites_count_for_article(self.connection, slug=slug)
        )["favorites_count"]

    async def is_article_favorited_by_user(self, *, slug: str, user: User) -> bool:
        return (
            await queries.is_article_in_favorites(
                self.connection,
                username=user.username,
                slug=slug,
            )
        )["favorited"]

    async def add_article_into_favorites(self, *, article: Article, user: User) -> None:
        await queries.add_article_to_favorites(
            self.connection,
            username=user.username,
            slug=article.slug,
        )

    async def remove_article_from_favorites(
        self,
        *,
        article: Article,
        user: User,
    ) -> None:
        await queries.remove_article_from_favorites(
            self.connection,
            username=user.username,
            slug=article.slug,
        )

    async def _get_article_from_db_record(
        self,
        *,
        article_row: Record,
        slug: str,
        author_username: str,
        requested_user: Optional[User],
    ) -> Article:
        return Article(
            id_=article_row["id"],
            slug=slug,
            title=article_row["title"],
            description=article_row["description"],
            body=article_row["body"],
            author=await self._profiles_repo.get_profile_by_username(
                username=author_username,
                requested_user=requested_user,
            ),
            tags=await self.get_tags_for_article_by_slug(slug=slug),
            favorites_count=await self.get_favorites_count_for_article_by_slug(
                slug=slug,
            ),
            favorited=await self.is_article_favorited_by_user(
                slug=slug,
                user=requested_user,
            )
            if requested_user
            else False,
            created_at=article_row["created_at"],
            updated_at=article_row["updated_at"],
        )

    async def _link_article_with_tags(self, *, slug: str, tags: Sequence[str]) -> None:
        await queries.add_tags_to_article(
            self.connection,
            [{SLUG_ALIAS: slug, "tag": tag} for tag in tags],
        )

    async def _bulk_get_tags_for_articles(self, slugs: List[str]) -> dict:
        if not slugs:
            return {}

        placeholders = ", ".join(f"${i+1}" for i in range(len(slugs)))
        query = f"""
            SELECT a.slug, ARRAY_AGG(t.tag) as tags
            FROM articles a
            LEFT JOIN articles_to_tags att ON a.id = att.article_id
            LEFT JOIN tags t ON att.tag = t.tag
            WHERE a.slug IN ({placeholders})
            GROUP BY a.slug
        """

        rows = await self.connection.fetch(query, *slugs)
        return {row["slug"]: row["tags"] or [] for row in rows}

    async def _bulk_get_favorites_count_for_articles(self, slugs: List[str]) -> dict:
        if not slugs:
            return {}

        placeholders = ", ".join(f"${i+1}" for i in range(len(slugs)))
        query = f"""
            SELECT a.slug, COUNT(f.article_id) as favorites_count
            FROM articles a
            LEFT JOIN favorites f ON a.id = f.article_id
            WHERE a.slug IN ({placeholders})
            GROUP BY a.slug
        """

        rows = await self.connection.fetch(query, *slugs)
        return {row["slug"]: row["favorites_count"] or 0 for row in rows}

    async def _bulk_is_articles_favorited_by_user(
        self,
        *,
        slugs: List[str],
        user: User,
    ) -> dict:
        if not slugs or not user:
            return {}

        placeholders = ", ".join(f"${i+2}" for i in range(len(slugs)))
        query = f"""
            SELECT a.slug, CASE WHEN f.article_id IS NOT NULL THEN TRUE ELSE FALSE END as favorited
            FROM articles a
            LEFT JOIN favorites f ON 
                a.id = f.article_id AND 
                f.user_id = (SELECT id FROM users WHERE username = $1)
            WHERE a.slug IN ({placeholders})
        """

        rows = await self.connection.fetch(query, user.username, *slugs)
        return {row["slug"]: row["favorited"] for row in rows}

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
