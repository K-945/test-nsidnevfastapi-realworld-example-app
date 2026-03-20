import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.api.deps.auth import JWTTokenDecoder, DatabaseUserProvider
from app.api.deps.database import PoolAdapter
from app.models.domain.users import User


class TestJWTTokenDecoder:
    def test_decode_valid_token(self):
        from app.services import jwt
        from app.models.domain.users import User

        user = User(username="testuser", email="test@test.com")
        token = jwt.create_access_token_for_user(user, "test_secret")

        decoder = JWTTokenDecoder("test_secret")
        username = decoder.decode(token)

        assert username == "testuser"

    def test_decode_invalid_token_raises_error(self):
        decoder = JWTTokenDecoder("test_secret")

        with pytest.raises(ValueError):
            decoder.decode("invalid_token")


class TestDatabaseUserProvider:
    @pytest.mark.asyncio
    async def test_get_user_by_username(self):
        mock_repo = MagicMock()
        mock_user = User(username="testuser", email="test@test.com")
        mock_repo.get_user_by_username = AsyncMock(return_value=mock_user)

        provider = DatabaseUserProvider(mock_repo)
        result = await provider.get_user_by_username("testuser")

        assert result == mock_user
        mock_repo.get_user_by_username.assert_called_once_with(username="testuser")


class TestPoolAdapter:
    @pytest.mark.asyncio
    async def test_acquire_returns_connection(self):
        mock_pool = MagicMock()
        mock_conn = MagicMock()

        async def mock_acquire():
            return mock_conn

        mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=None)

        adapter = PoolAdapter(mock_pool)

        async for conn in adapter.acquire():
            assert conn == mock_conn
