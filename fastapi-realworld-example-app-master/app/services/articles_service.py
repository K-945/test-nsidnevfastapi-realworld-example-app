from typing import List, Optional

from slugify import slugify

from app.db.errors import EntityDoesNotExist
from app.db.repositories.articles import ArticlesRepository
from app.models.domain.articles import Article
from app.models.domain.users import User
from app.models.schemas.articles import ArticleForResponse, ArticleInCreate, ArticleInUpdate


async def check_article_exists(articles_repo: ArticlesRepository, slug: str) -> bool:
    try:
        await articles_repo.get_article_by_slug(slug=slug)
    except EntityDoesNotExist:
        return False

    return True


def get_slug_for_article(title: str) -> str:
    return slugify(title)


def check_user_can_modify_article(article: Article, user: User) -> bool:
    return article.author.username == user.username


class ArticlesService:
    def __init__(self, articles_repo: ArticlesRepository):
        self._articles_repo = articles_repo

    async def list_articles(
        self,
        tag: Optional[str],
        author: Optional[str],
        favorited: Optional[str],
        limit: int,
        offset: int,
        requested_user: Optional[User],
    ) -> List[ArticleForResponse]:
        articles = await self._articles_repo.filter_articles(
            tag=tag,
            author=author,
            favorited=favorited,
            limit=limit,
            offset=offset,
            requested_user=requested_user,
        )
        return [ArticleForResponse.from_orm(article) for article in articles]

    async def get_user_feed(
        self,
        user: User,
        limit: int,
        offset: int,
    ) -> List[ArticleForResponse]:
        articles = await self._articles_repo.get_articles_for_user_feed(
            user=user,
            limit=limit,
            offset=offset,
        )
        return [ArticleForResponse(**article.dict()) for article in articles]

    async def create_article(
        self,
        article_create: ArticleInCreate,
        author: User,
    ) -> ArticleForResponse:
        slug = get_slug_for_article(article_create.title)
        if await check_article_exists(self._articles_repo, slug):
            raise ArticleAlreadyExistsError()

        article = await self._articles_repo.create_article(
            slug=slug,
            title=article_create.title,
            description=article_create.description,
            body=article_create.body,
            author=author,
            tags=article_create.tags,
        )
        return ArticleForResponse.from_orm(article)

    async def update_article(
        self,
        current_article: Article,
        article_update: ArticleInUpdate,
    ) -> ArticleForResponse:
        slug = get_slug_for_article(article_update.title) if article_update.title else None
        article = await self._articles_repo.update_article(
            article=current_article,
            slug=slug,
            **article_update.dict(),
        )
        return ArticleForResponse.from_orm(article)

    async def delete_article(self, article: Article) -> None:
        await self._articles_repo.delete_article(article=article)

    async def favorite_article(self, article: Article, user: User) -> ArticleForResponse:
        if article.favorited:
            raise ArticleAlreadyFavoritedError()

        await self._articles_repo.add_article_into_favorites(article=article, user=user)

        return ArticleForResponse.from_orm(
            article.copy(
                update={
                    "favorited": True,
                    "favorites_count": article.favorites_count + 1,
                },
            ),
        )

    async def unfavorite_article(self, article: Article, user: User) -> ArticleForResponse:
        if not article.favorited:
            raise ArticleNotFavoritedError()

        await self._articles_repo.remove_article_from_favorites(article=article, user=user)

        return ArticleForResponse.from_orm(
            article.copy(
                update={
                    "favorited": False,
                    "favorites_count": article.favorites_count - 1,
                },
            ),
        )


class ArticleAlreadyExistsError(Exception):
    pass


class ArticleAlreadyFavoritedError(Exception):
    pass


class ArticleNotFavoritedError(Exception):
    pass
