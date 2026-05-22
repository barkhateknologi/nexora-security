"""
NEXORA — HashiCorp Vault Integration
Secure secrets management for API keys, credentials, and tokens.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger("nexora.security.vault")


class VaultClient:
    """
    HashiCorp Vault client for NEXORA.

    Stores and retrieves:
    - AI provider API keys
    - Social media tokens (encrypted)
    - Database credentials
    - SSL/TLS certificates
    - Signing keys

    NEVER stores in plain .env for production.
    """

    def __init__(self, addr: str = "http://vault:8200", token: str = None):
        self.addr = addr
        self.token = token
        self._client = None
        self._cache: Dict[str, tuple] = {}   # (value, expires_at)
        self.CACHE_TTL = 300  # 5 minutes

    async def initialize(self) -> bool:
        """Connect to Vault and verify authentication."""
        try:
            import hvac
            self._client = hvac.Client(url=self.addr, token=self.token)
            is_auth = self._client.is_authenticated()
            if is_auth:
                logger.info(f"Vault connected: {self.addr}")
            else:
                logger.warning("Vault authentication failed")
            return is_auth
        except ImportError:
            logger.warning("hvac not installed — Vault disabled (pip install hvac)")
            return False
        except Exception as e:
            logger.warning(f"Vault connection failed: {e}")
            return False

    async def get_secret(self, path: str, key: str = None) -> Optional[str]:
        """
        Read a secret from Vault.
        path: e.g. "nexora/ai-providers"
        key: e.g. "anthropic_api_key"
        """
        # Check cache first
        cache_key = f"{path}:{key}"
        if cache_key in self._cache:
            value, expires_at = self._cache[cache_key]
            if datetime.utcnow().timestamp() < expires_at:
                return value

        try:
            if not self._client:
                return None

            secret = self._client.secrets.kv.v2.read_secret_version(
                path=path,
                mount_point="secret",
            )
            data = secret["data"]["data"]

            # Cache all keys from this path
            expires_at = datetime.utcnow().timestamp() + self.CACHE_TTL
            for k, v in data.items():
                self._cache[f"{path}:{k}"] = (v, expires_at)

            return data.get(key) if key else data

        except Exception as e:
            logger.error(f"Vault get_secret failed ({path}/{key}): {e}")
            return None

    async def set_secret(self, path: str, data: Dict[str, Any]) -> bool:
        """Write a secret to Vault."""
        try:
            if not self._client:
                return False

            self._client.secrets.kv.v2.create_or_update_secret(
                path=path,
                secret=data,
                mount_point="secret",
            )

            # Invalidate cache
            for key in list(self._cache.keys()):
                if key.startswith(f"{path}:"):
                    del self._cache[key]

            logger.info(f"Secret stored: {path}")
            return True

        except Exception as e:
            logger.error(f"Vault set_secret failed ({path}): {e}")
            return False

    async def delete_secret(self, path: str) -> bool:
        """Delete a secret from Vault."""
        try:
            if not self._client:
                return False

            self._client.secrets.kv.v2.delete_metadata_and_all_versions(
                path=path,
                mount_point="secret",
            )

            # Invalidate cache
            for key in list(self._cache.keys()):
                if key.startswith(f"{path}:"):
                    del self._cache[key]

            logger.info(f"Secret deleted: {path}")
            return True

        except Exception as e:
            logger.error(f"Vault delete_secret failed ({path}): {e}")
            return False

    async def rotate_secret(self, path: str, key: str, new_value: str) -> bool:
        """Rotate a secret value."""
        current = await self.get_secret(path)
        if current and isinstance(current, dict):
            current[key] = new_value
            return await self.set_secret(path, current)
        return await self.set_secret(path, {key: new_value})

    async def list_secrets(self, path: str = "") -> list:
        """List secret paths."""
        try:
            if not self._client:
                return []
            result = self._client.secrets.kv.v2.list_secrets(
                path=path,
                mount_point="secret",
            )
            return result["data"].get("keys", [])
        except Exception as e:
            logger.debug(f"Vault list failed: {e}")
            return []

    # ─── NEXORA-specific helpers ──────────────────────────────

    async def get_ai_api_key(self, provider: str) -> Optional[str]:
        """Get AI provider API key from Vault."""
        key_map = {
            "anthropic": "anthropic_api_key",
            "openai":    "openai_api_key",
            "google":    "google_api_key",
        }
        key = key_map.get(provider)
        if not key:
            return None
        return await self.get_secret("nexora/ai-providers", key)

    async def get_social_token(self, platform: str, account_id: str) -> Optional[Dict]:
        """Get social media access token from Vault."""
        path = f"nexora/social/{platform}/{account_id}"
        return await self.get_secret(path)

    async def store_social_token(
        self, platform: str, account_id: str, tokens: Dict
    ) -> bool:
        """Store social media token in Vault."""
        path = f"nexora/social/{platform}/{account_id}"
        return await self.set_secret(path, tokens)

    async def get_db_credentials(self) -> Optional[Dict]:
        """Get database credentials from Vault."""
        return await self.get_secret("nexora/database")

    async def store_encryption_key(self, key_id: str, key_bytes: bytes) -> bool:
        """Store an encryption key in Vault."""
        import base64
        return await self.set_secret(f"nexora/keys/{key_id}", {
            "key": base64.b64encode(key_bytes).decode(),
            "created_at": datetime.utcnow().isoformat(),
        })

    async def get_encryption_key(self, key_id: str) -> Optional[bytes]:
        """Retrieve an encryption key from Vault."""
        import base64
        data = await self.get_secret(f"nexora/keys/{key_id}", "key")
        if data:
            return base64.b64decode(data)
        return None


class SecretsFallback:
    """
    Fallback secrets manager when Vault is not available.
    Uses environment variables (less secure, for development).
    """

    async def get_secret(self, path: str, key: str = None) -> Optional[str]:
        """Read from environment variables as fallback."""
        import os
        if key:
            env_key = key.upper()
            return os.environ.get(env_key)
        return None

    async def set_secret(self, path: str, data: Dict) -> bool:
        logger.warning("Vault not available — secrets not persisted securely")
        return False


class SecretsManager:
    """
    Unified secrets manager: tries Vault first, falls back to env vars.
    """

    def __init__(self):
        self._vault: Optional[VaultClient] = None
        self._fallback = SecretsFallback()
        self._vault_available = False

    async def initialize(self) -> None:
        """Initialize secrets manager."""
        from app.core.config import settings

        if settings.VAULT_ADDR and settings.VAULT_TOKEN:
            self._vault = VaultClient(
                addr=settings.VAULT_ADDR,
                token=settings.VAULT_TOKEN,
            )
            self._vault_available = await self._vault.initialize()
        else:
            logger.info("Vault not configured — using environment variable fallback")

    async def get(self, path: str, key: str = None) -> Optional[str]:
        if self._vault_available and self._vault:
            return await self._vault.get_secret(path, key)
        return await self._fallback.get_secret(path, key)

    async def set(self, path: str, data: Dict) -> bool:
        if self._vault_available and self._vault:
            return await self._vault.set_secret(path, data)
        return await self._fallback.set_secret(path, data)

    @property
    def vault(self) -> Optional[VaultClient]:
        return self._vault if self._vault_available else None


# ─── Singleton ────────────────────────────────────────────────
secrets_manager = SecretsManager()
