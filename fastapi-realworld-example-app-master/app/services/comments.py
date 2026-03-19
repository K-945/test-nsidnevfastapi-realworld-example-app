from typing import List, Optional

from app.db.repositories.comments import CommentsRepository
from app.models.domain.articles import Article
from app.models.domain.comments import Comment
from app.models.domain.users import User
from app.models.schemas.comments import CommentInCreate


def check_user_can_modify_comment(comment: Comment, user: User) -> bool:
    return comment.author.username == user.username


class CommentsService:
    def __init__(self, comments_repo: CommentsRepository) -> None:
        self._comments_repo = comments_repo

    async def list_comments_for_article(
        self,
        article: Article,
        user: Optional[User] = None,
    ) -> List[Comment]:
        return await self._comments_repo.get_comments_for_article(
            article=article,
            user=user,
        )

    async def create_comment(
        self,
        comment_create: CommentInCreate,
        article: Article,
        user: User,
    ) -> Comment:
        return await self._comments_repo.create_comment_for_article(
            body=comment_create.body,
            article=article,
            user=user,
        )

    async def delete_comment(self, comment: Comment) -> None:
        await self._comments_repo.delete_comment(comment=comment)
