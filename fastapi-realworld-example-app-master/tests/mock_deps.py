from typing import AsyncGenerator

from asyncpg import Connection

from app.api.deps.database import DatabasePool


class MockDatabasePool(DatabasePool):
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    async def acquire(self) -> AsyncGenerator[Connection, None]:
        yield self._connection
