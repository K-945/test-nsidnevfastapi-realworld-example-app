from typing import AsyncGenerator, Callable, Type

from asyncpg.connection import Connection
from asyncpg.pool import Pool
from fastapi import Depends
from starlette.requests import Request

from app.db.repositories.base import BaseRepository


def get_db_pool(request: Request) -> Pool:
    return request.app.state.pool


async def get_db_connection(
    pool: Pool = Depends(get_db_pool),
) -> AsyncGenerator[Connection, None]:
    async with pool.acquire() as conn:
        yield conn


def get_repository(
    repo_type: Type[BaseRepository],
) -> Callable[[Connection], BaseRepository]:
    def _get_repo(
        conn: Connection = Depends(get_db_connection),
    ) -> BaseRepository:
        return repo_type(conn)

    return _get_repo
