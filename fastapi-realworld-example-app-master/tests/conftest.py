from os import environ
from datetime import datetime
from typing import Optional

import pytest
from asyncpg.pool import Pool
from fastapi import FastAPI
from httpx import AsyncClient

from app.models.domain.articles import Article
from app.models.domain.profiles import Profile
from app.models.domain.users import UserInDB
from app.services import jwt

environ["APP_ENV"] = "test"
environ["SECRET_KEY"] = "test_secret_key"


class MockRecord(dict):
    """Mock asyncpg Record"""
    def __getattr__(self, key):
        return self.get(key)
    
    def __getitem__(self, key):
        return self.get(key)


class MockConnection:
    def __init__(self):
        self._mock_data = self._get_initial_mock_data()
        
    def _get_initial_mock_data(self):
        dt = datetime.now()
        return {
            "users": {
                "test@test.com": MockRecord({
                    "id": 1,
                    "username": "testuser",
                    "email": "test@test.com",
                    "bio": "Test bio",
                    "image": "http://test.com/image.jpg",
                    "salt": "test_salt",
                    "hashed_password": "test_hashed_password",
                    "is_active": True,
                    "created_at": dt,
                    "updated_at": dt,
                }),
                "user@example.com": MockRecord({
                    "id": 2,
                    "username": "user123",
                    "email": "user@example.com",
                    "bio": None,
                    "image": None,
                    "salt": "salt123",
                    "hashed_password": "hashed123",
                    "is_active": True,
                    "created_at": dt,
                    "updated_at": dt,
                })
            },
            "usernames": {
                "testuser": MockRecord({
                    "id": 1,
                    "username": "testuser",
                    "email": "test@test.com",
                    "bio": "Test bio",
                    "image": "http://test.com/image.jpg",
                    "salt": "test_salt",
                    "hashed_password": "test_hashed_password",
                    "is_active": True,
                    "created_at": dt,
                    "updated_at": dt,
                }),
                "user123": MockRecord({
                    "id": 2,
                    "username": "user123",
                    "email": "user@example.com",
                    "bio": None,
                    "image": None,
                    "salt": "salt123",
                    "hashed_password": "hashed123",
                    "is_active": True,
                    "created_at": dt,
                    "updated_at": dt,
                })
            },
            "articles": {
                "test-article": MockRecord({
                    "id": 1,
                    "slug": "test-article",
                    "title": "Test Article",
                    "description": "Test description",
                    "body": "Test body content",
                    "created_at": dt,
                    "updated_at": dt,
                    "author_username": "testuser",
                })
            },
            "comments": []
        }
    
    async def fetch(self, query, *args):
        query_lower = query.lower().strip()
        
        if "select" in query_lower and "articles" in query_lower:
            return [self._mock_data["articles"]["test-article"]]
            
        if "select" in query_lower and "tags" in query_lower:
            return [MockRecord({"tag": "test"}), MockRecord({"tag": "pytest"})]
            
        if "select" in query_lower and "commentaries" in query_lower:
            return []
            
        return []
    
    async def fetchrow(self, query, *args):
        query_lower = query.lower().strip()
        
        if "get_user_by_email" in query_lower or ("select" in query_lower and "users" in query_lower and "email" in query_lower):
            email = args[0] if args else "test@test.com"
            return self._mock_data["users"].get(email, self._mock_data["users"]["test@test.com"])
            
        if "get_user_by_username" in query_lower or ("select" in query_lower and "users" in query_lower and "username" in query_lower):
            username = args[0] if args else "testuser"
            return self._mock_data["usernames"].get(username, self._mock_data["usernames"]["testuser"])
            
        if "get_article_by_slug" in query_lower or ("select" in query_lower and "articles" in query_lower and "slug" in query_lower):
            return self._mock_data["articles"]["test-article"]
            
        if "count" in query_lower and "favorites" in query_lower:
            return MockRecord({"favorites_count": 5})
            
        if "favorites" in query_lower:
            return MockRecord({"favorited": False})
            
        if "is_user_following" in query_lower:
            return MockRecord({"is_following": False})
            
        if "insert" in query_lower and "users" in query_lower:
            from app.models.domain.rwmodel import RWModel
            dt = RWModel._default_dt(datetime.now())
            return MockRecord({
                "id": 3,
                "username": args[0] if len(args) > 0 else "newuser",
                "email": args[1] if len(args) > 1 else "new@test.com",
                "bio": None,
                "image": None,
                "created_at": dt,
                "updated_at": dt,
            })
            
        return None
    
    async def fetchval(self, query, *args):
        return 0
    
    async def execute(self, query, *args):
        return "OK"
    
    async def executemany(self, query, *args):
        return "OK"
    
    def transaction(self):
        return self
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc, tb):
        pass
    
    async def start(self):
        pass
    
    async def rollback(self):
        pass
    
    async def commit(self):
        pass


class FakeAsyncPGPool:
    def __init__(self) -> None:
        self._conn = MockConnection()
        
    @classmethod
    async def create_pool(cls, pool: Optional[Pool] = None) -> "FakeAsyncPGPool":
        return cls()

    async def close(self) -> None:
        pass

    def acquire(self, *, timeout: Optional[float] = None):
        class PoolAcquireContext:
            def __init__(self, pool):
                self._pool = pool
                
            async def __aenter__(self):
                return self._pool._conn
                
            async def __aexit__(self, exc_type, exc, tb):
                pass
                
        return PoolAcquireContext(self)


@pytest.fixture
def app() -> FastAPI:
    # Patch asyncpg.create_pool before importing app
    import asyncpg
    original_create_pool = asyncpg.create_pool
    
    async def mock_create_pool(*args, **kwargs):
        return await FakeAsyncPGPool.create_pool()
    
    asyncpg.create_pool = mock_create_pool
    
    try:
        from app.main import get_application
        return get_application()
    finally:
        asyncpg.create_pool = original_create_pool


@pytest.fixture
async def initialized_app(app: FastAPI) -> FastAPI:
    # Set our fake pool directly on the app
    app.state.pool = await FakeAsyncPGPool.create_pool()
    yield app


@pytest.fixture
def pool(initialized_app: FastAPI) -> Pool:
    return initialized_app.state.pool


@pytest.fixture
async def client(initialized_app: FastAPI) -> AsyncClient:
    async with AsyncClient(
        app=initialized_app,
        base_url="http://testserver",
        headers={"Content-Type": "application/json"},
    ) as client:
        yield client


@pytest.fixture
def authorization_prefix() -> str:
    from app.core.config import get_app_settings
    settings = get_app_settings()
    return settings.jwt_token_prefix


@pytest.fixture
async def test_user(pool) -> UserInDB:
    async with pool.acquire() as conn:
        from app.db.repositories.users import UsersRepository
        user = await UsersRepository(conn).get_user_by_email(email="test@test.com")
        return user


@pytest.fixture
async def test_article(test_user: UserInDB, pool) -> Article:
    async with pool.acquire() as connection:
        from app.db.repositories.articles import ArticlesRepository
        articles_repo = ArticlesRepository(connection)
        # We'll mock this at the connection level instead of creating
        return Article(
            id_=1,
            slug="test-article",
            title="Test Article",
            description="Test description",
            body="Test body",
            author=Profile(
                username=test_user.username,
                bio=test_user.bio,
                image=test_user.image,
            ),
            tags=["test", "pytest"],
            favorites_count=5,
            favorited=False,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )


@pytest.fixture
def token(test_user: UserInDB) -> str:
    return jwt.create_access_token_for_user(test_user, environ["SECRET_KEY"])


@pytest.fixture
def authorized_client(
    client: AsyncClient, token: str, authorization_prefix: str
) -> AsyncClient:
    client.headers = {
        "Authorization": f"{authorization_prefix} {token}",
        **client.headers,
    }
    return client
