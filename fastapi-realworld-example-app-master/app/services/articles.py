from typing import List, Optional, Sequence

from slugify import slugify

from app.db.errors import EntityDoesNotExist
from app.db.repositories.articles import ArticlesRepository
from app.models.domain.articles import Article
from app.models.domain.users import User
from app.models.schemas.articles import ArticleInCreate, ArticleInUpdate


def get_slug_for_article(title: str) -> str:
    return slugify(title)


def check_user_can_modify_article(article: Article, user: User) -> bool:
    return article.author.username == user.username


class ArticlesService:
    def __init__(self, articles_repo: ArticlesRepository) -> None:
        self._articles_repo = articles_repo

    async def get_article_by_slug(
        self,
        slug: str,
        requested_user: Optional[User] = None,
    ) -> Optional[Article]:
        try:
            return await self._articles_repo.get_article_by_slug(
                slug=slug,
                requested_user=requested_user,
            )
        except EntityDoesNotExist:
            return None

    async def check_article_exists(self, slug: str) -> bool:
        try:
            await self._articles_repo.get_article_by_slug(slug=slug)
        except EntityDoesNotExist:
            return False
        return True

    async def create_article(
        self,
        article_create: ArticleInCreate,
        author: User,
    ) -> Article:
        slug = get_slug_for_article(article_create.title)
        article = await self._articles_repo.create_article(
            slug=slug,
            title=article_create.title,
            description=article_create.description,
            body=article_create.body,
            author=author,
            tags=article_create.tags,
        )
        return article

    async def update_article(
        self,
        current_article: Article,
        article_update: ArticleInUpdate,
    ) -> Article:
        slug = get_slug_for_article(article_update.title) if article_update.title else None
        article = await self._articles_repo.update_article(
            article=current_article,
            slug=slug,
            title=article_update.title,
            body=article_update.body,
            description=article_update.description,
        )
        return article

    async def delete_article(self, article: Article) -> None:
        await self._articles_repo.delete_article(article=article)

    async def list_articles(
        self,
        *,
        tag: Optional[str] = None,
        author: Optional[str] = None,
        favorited: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        requested_user: Optional[User] = None,
    ) -> List[Article]:
        return await self._articles_repo.filter_articles(
            tag=tag,
            author=author,
            favorited=favorited,
            limit=limit,
            offset=offset,
            requested_user=requested_user,
        )

    async def get_articles_for_user_feed(
        self,
        user: User,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Article]:
        return await self._articles_repo.get_articles_for_user_feed(
            user=user,
            limit=limit,
            offset=offset,
        )

    async def mark_article_as_favorite(
        self,
        article: Article,
        user: User,
    ) -> Article:
        if not article.favorited:
            await self._articles_repo.add_article_into_favorites(
                article=article,
                user=user,
            )
            return article.copy(
                update={
                    "favorited": True,
                    "favorites_count": article.favorites_count + 1,
                },
            )
        return article

    async def remove_article_from_favorites(
        self,
        article: Article,
        user: User,
    ) -> Article:
        if article.favorited:
            await self._articles_repo.remove_article_from_favorites(
                article=article,
                user=user,
            )
            return article.copy(
                update={
                    "favorited": False,
                    "favorites_count": article.favorites_count - 1,
                },
            )
        return article

    def is_article_favorited(self, article: Article) -> bool:
        return article.favorited
