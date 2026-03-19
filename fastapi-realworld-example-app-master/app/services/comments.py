from typing import List, Optional

from app.db.repositories.comments import CommentsRepository
from app.models.domain.articles import Article
from app.models.domain.comments import Comment
from app.models.domain.users import User
from app.models.schemas.comments import CommentInCreate, ListOfCommentsInResponse


def check_user_can_modify_comment(comment: Comment, user: User) -> bool:
    return comment.author.username == user.username


async def list_comments_for_article(
    comments_repo: CommentsRepository,
    *,
    article: Article,
    user: Optional[User] = None,
) -> ListOfCommentsInResponse:
    comments = await comments_repo.get_comments_for_article(article=article, user=user)
    return ListOfCommentsInResponse(comments=comments)


async def create_comment_for_article(
    comments_repo: CommentsRepository,
    *,
    comment_create: CommentInCreate,
    article: Article,
    user: User,
) -> Comment:
    comment = await comments_repo.create_comment_for_article(
        body=comment_create.body,
        article=article,
        user=user,
    )
    return comment


async def delete_comment(
    comments_repo: CommentsRepository,
    *,
    comment: Comment,
) -> None:
    await comments_repo.delete_comment(comment=comment)