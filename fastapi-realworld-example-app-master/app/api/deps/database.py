from typing import AsyncGenerator, Callable, Protocol, Type, runtime_checkable

from asyncpg import Connection
from asyncpg.pool import Pool
from fastapi import Depends
from starlette.requests import Request


@runtime_checkable
class DatabasePool(Protocol):
    async def acquire(self) -> AsyncGenerator[Connection, None]:
        ...


class PoolAdapter:
    def __init__(self, pool: Pool) -> None:
        self._pool = pool

    async def acquire(self) -> AsyncGenerator[Connection, None]:
        async with self._pool.acquire() as conn:
            yield conn


def _get_db_pool(request: Request) -> DatabasePool:
    pool = request.app.state.pool
    return PoolAdapter(pool)


async def get_connection(
    pool: DatabasePool = Depends(_get_db_pool),
) -> AsyncGenerator[Connection, None]:
    async for conn in pool.acquire():
        yield conn


def get_repository(
    repo_type: Type["BaseRepository"],
) -> Callable[[Connection], "BaseRepository"]:
    from app.db.repositories.base import BaseRepository

    def _get_repo(conn: Connection = Depends(get_connection)) -> BaseRepository:
        return repo_type(conn)

    return _get_repo
