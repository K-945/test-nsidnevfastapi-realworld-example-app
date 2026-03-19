from typing import List, Optional
from slugify import slugify

from fastapi import HTTPException
from starlette import status

from app.db.errors import EntityDoesNotExist
from app.db.repositories.articles import ArticlesRepository
from app.models.domain.articles import Article
from app.models.domain.users import User
from app.models.schemas.articles import (
    ArticleForResponse,
    ArticleInCreate,
    ArticleInUpdate,
    ArticlesFilters,
    ListOfArticlesInResponse,
)
from app.resources import strings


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


async def list_articles(
    articles_repo: ArticlesRepository,
    *,
    tag: Optional[str] = None,
    author: Optional[str] = None,
    favorited: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    requested_user: Optional[User] = None,
) -> ListOfArticlesInResponse:
    articles = await articles_repo.filter_articles(
        tag=tag,
        author=author,
        favorited=favorited,
        limit=limit,
        offset=offset,
        requested_user=requested_user,
    )
    articles_for_response = [
        ArticleForResponse.from_orm(article) for article in articles
    ]
    return ListOfArticlesInResponse(
        articles=articles_for_response,
        articles_count=len(articles),
    )


async def create_new_article(
    articles_repo: ArticlesRepository,
    *,
    article_create: ArticleInCreate,
    author: User,
) -> Article:
    slug = get_slug_for_article(article_create.title)
    if await check_article_exists(articles_repo, slug):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=strings.ARTICLE_ALREADY_EXISTS,
        )

    article = await articles_repo.create_article(
        slug=slug,
        title=article_create.title,
        description=article_create.description,
        body=article_create.body,
        author=author,
        tags=article_create.tags,
    )
    return article


async def update_article(
    articles_repo: ArticlesRepository,
    *,
    current_article: Article,
    article_update: ArticleInUpdate,
) -> Article:
    slug = get_slug_for_article(article_update.title) if article_update.title else None
    article = await articles_repo.update_article(
        article=current_article,
        slug=slug,
        **article_update.dict(),
    )
    return article


async def get_user_feed(
    articles_repo: ArticlesRepository,
    *,
    user: User,
    limit: int = 20,
    offset: int = 0,
) -> ListOfArticlesInResponse:
    articles = await articles_repo.get_articles_for_user_feed(
        user=user,
        limit=limit,
        offset=offset,
    )
    articles_for_response = [
        ArticleForResponse(**article.dict()) for article in articles
    ]
    return ListOfArticlesInResponse(
        articles=articles_for_response,
        articles_count=len(articles),
    )


async def favorite_article(
    articles_repo: ArticlesRepository,
    *,
    article: Article,
    user: User,
) -> Article:
    if article.favorited:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=strings.ARTICLE_IS_ALREADY_FAVORITED,
        )

    await articles_repo.add_article_into_favorites(article=article, user=user)
    return article.copy(
        update={
            "favorited": True,
            "favorites_count": article.favorites_count + 1,
        },
    )


async def unfavorite_article(
    articles_repo: ArticlesRepository,
    *,
    article: Article,
    user: User,
) -> Article:
    if not article.favorited:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=strings.ARTICLE_IS_NOT_FAVORITED,
        )

    await articles_repo.remove_article_from_favorites(article=article, user=user)
    return article.copy(
        update={
            "favorited": False,
            "favorites_count": article.favorites_count - 1,
        },
    )
