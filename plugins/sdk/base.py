"""
NEXORA — Plugin SDK
Framework untuk membangun plugins ecosystem NEXORA.
Created by: Iwa Permana | Trustora Digital
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
import hashlib
import json

logger = logging.getLogger("nexora.plugin.sdk")


# ─── Plugin Categories ────────────────────────────────────────
class PluginCategory(str, Enum):
    AI_AGENT      = "ai_agent"
    AUTOMATION    = "automation"
    SEO           = "seo"
    CYBERSECURITY = "cybersecurity"
    DEPLOYMENT    = "deployment"
    MONITORING    = "monitoring"
    SOCIAL_MEDIA  = "social_media"
    DATA          = "data"
    INTEGRATION   = "integration"
    UTILITY       = "utility"


# ─── Plugin Permissions ───────────────────────────────────────
class Permission(str, Enum):
    NETWORK       = "network"        # HTTP/WebSocket access
    FILESYSTEM    = "filesystem"     # Local file read/write
    SHELL         = "shell"          # Execute shell commands
    DATABASE      = "database"       # Database read/write
    AGENTS        = "agents"         # Call other agents
    MEMORY        = "memory"         # Read/write memory
    SOCIAL        = "social"         # Social media APIs
    NOTIFICATIONS = "notifications"  # Send notifications
    CLOUD         = "cloud"          # Cloud platform APIs


@dataclass
class PluginManifest:
    """Plugin metadata and configuration."""
    id: str                                  # Unique plugin ID: "vendor/plugin-name"
    name: str                                # Human-readable name
    version: str                             # Semantic version: "1.2.3"
    description: str
    author: str
    author_url: str = ""
    category: PluginCategory = PluginCategory.UTILITY
    permissions: List[Permission] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)  # Other plugin IDs
    min_nexora_version: str = "1.0.0"
    license: str = "MIT"
    homepage: str = ""
    repository: str = ""
    tags: List[str] = field(default_factory=list)
    paid: bool = False
    price_usd: float = 0.0
    verified: bool = False                   # Verified by Trustora Digital

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "author": self.author,
            "category": self.category.value,
            "permissions": [p.value for p in self.permissions],
            "min_nexora_version": self.min_nexora_version,
            "verified": self.verified,
            "paid": self.paid,
        }


@dataclass
class PluginContext:
    """Runtime context provided to plugin during execution."""
    plugin_id: str
    instance_id: str
    user_id: Optional[str]
    workspace_id: Optional[str]
    granted_permissions: List[Permission]
    config: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def has_permission(self, permission: Permission) -> bool:
        return permission in self.granted_permissions


class NexoraPlugin(ABC):
    """
    Base class for all NEXORA plugins.

    Every plugin MUST:
    1. Define a `manifest` class attribute
    2. Implement `on_install()`, `on_uninstall()`, `execute()`
    3. Declare all permissions it needs in manifest.permissions
    4. NEVER access resources not listed in permissions

    Example plugin:
    ---------------
    class MyPlugin(NexoraPlugin):
        manifest = PluginManifest(
            id="mycompany/my-plugin",
            name="My Plugin",
            version="1.0.0",
            description="Does something cool",
            author="Your Name",
            category=PluginCategory.UTILITY,
            permissions=[Permission.NETWORK],
        )

        async def on_install(self, ctx): pass
        async def on_uninstall(self, ctx): pass

        async def execute(self, action, payload, ctx):
            if action == "do_something":
                return {"result": "done"}
    """

    manifest: PluginManifest  # Must be defined as class attribute

    def __init__(self):
        self._hooks: Dict[str, List[Callable]] = {}
        self._logger = logging.getLogger(f"nexora.plugin.{self.__class__.__name__}")

    # ─── Lifecycle ────────────────────────────────────────────

    @abstractmethod
    async def on_install(self, ctx: PluginContext) -> None:
        """Called when plugin is installed."""
        pass

    @abstractmethod
    async def on_uninstall(self, ctx: PluginContext) -> None:
        """Called when plugin is uninstalled."""
        pass

    async def on_enable(self, ctx: PluginContext) -> None:
        """Called when plugin is enabled."""
        pass

    async def on_disable(self, ctx: PluginContext) -> None:
        """Called when plugin is disabled."""
        pass

    async def on_update(self, ctx: PluginContext, previous_version: str) -> None:
        """Called when plugin is updated."""
        pass

    # ─── Execution ────────────────────────────────────────────

    @abstractmethod
    async def execute(
        self,
        action: str,
        payload: Dict[str, Any],
        ctx: PluginContext,
    ) -> Dict[str, Any]:
        """Execute a plugin action."""
        pass

    def get_actions(self) -> List[Dict[str, Any]]:
        """Return list of actions this plugin supports."""
        return []

    def get_config_schema(self) -> Dict[str, Any]:
        """Return JSON Schema for plugin configuration."""
        return {}

    # ─── Event Hooks ──────────────────────────────────────────

    def on(self, event: str, handler: Callable) -> None:
        """Register an event hook."""
        if event not in self._hooks:
            self._hooks[event] = []
        self._hooks[event].append(handler)

    async def emit(self, event: str, data: Dict[str, Any]) -> None:
        """Emit an event to registered handlers."""
        handlers = self._hooks.get(event, [])
        for handler in handlers:
            try:
                await handler(data)
            except Exception as e:
                self._logger.error(f"Hook error on {event}: {e}")

    # ─── Safe helpers (permission-checked) ───────────────────

    async def http_get(self, ctx: PluginContext, url: str, **kwargs) -> Dict:
        """Permission-checked HTTP GET."""
        if not ctx.has_permission(Permission.NETWORK):
            raise PermissionError("Plugin does not have NETWORK permission")
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, **kwargs)
            return {"status": resp.status_code, "data": resp.text}

    async def http_post(self, ctx: PluginContext, url: str, **kwargs) -> Dict:
        """Permission-checked HTTP POST."""
        if not ctx.has_permission(Permission.NETWORK):
            raise PermissionError("Plugin does not have NETWORK permission")
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, **kwargs)
            return {"status": resp.status_code, "data": resp.json()}

    async def store_data(self, ctx: PluginContext, key: str, value: Any) -> None:
        """Permission-checked plugin data storage."""
        if not ctx.has_permission(Permission.DATABASE):
            raise PermissionError("Plugin does not have DATABASE permission")
        # Store in plugin-scoped namespace
        namespaced_key = f"plugin:{ctx.plugin_id}:{key}"
        logger.debug(f"Plugin storage: {namespaced_key}")

    async def read_data(self, ctx: PluginContext, key: str) -> Any:
        """Permission-checked plugin data read."""
        if not ctx.has_permission(Permission.DATABASE):
            raise PermissionError("Plugin does not have DATABASE permission")
        namespaced_key = f"plugin:{ctx.plugin_id}:{key}"
        return None  # Would fetch from DB

    async def call_agent(
        self, ctx: PluginContext, agent: str, action: str, payload: Dict
    ) -> Dict:
        """Permission-checked agent call."""
        if not ctx.has_permission(Permission.AGENTS):
            raise PermissionError("Plugin does not have AGENTS permission")
        import importlib
        module = importlib.import_module(f"agents.{agent}.agent")
        agent_obj = module.Agent()
        return await agent_obj.execute(action, payload)

    async def send_notification(
        self, ctx: PluginContext, message: str, level: str = "info"
    ) -> None:
        """Permission-checked notification."""
        if not ctx.has_permission(Permission.NOTIFICATIONS):
            raise PermissionError("Plugin does not have NOTIFICATIONS permission")
        logger.info(f"[Plugin Notification] {level.upper()}: {message}")


# ─── Plugin Registry ──────────────────────────────────────────

class PluginRegistry:
    """
    Central registry for installed NEXORA plugins.
    Handles installation, sandboxing, and lifecycle.
    """

    def __init__(self):
        self._plugins: Dict[str, NexoraPlugin] = {}
        self._manifests: Dict[str, PluginManifest] = {}
        self._enabled: set = set()

    async def install(
        self,
        plugin: NexoraPlugin,
        ctx: PluginContext,
        granted_permissions: List[Permission] = None,
    ) -> bool:
        """Install a plugin with permission grants."""
        manifest = plugin.manifest
        plugin_id = manifest.id

        # Validate permissions — only grant what's requested
        requested = set(manifest.permissions)
        granted = set(granted_permissions or [])
        effective = requested & granted  # Intersection

        denied = requested - effective
        if denied:
            logger.warning(
                f"Plugin {plugin_id}: permissions denied: {[p.value for p in denied]}"
            )

        # Update context with effective permissions
        ctx.granted_permissions = list(effective)

        # Verify plugin integrity
        if not self._verify_plugin(plugin):
            raise ValueError(f"Plugin {plugin_id} failed integrity check")

        # Run install hook in sandbox
        try:
            await self._sandbox_execute(plugin.on_install, ctx)
            self._plugins[plugin_id] = plugin
            self._manifests[plugin_id] = manifest
            self._enabled.add(plugin_id)
            logger.info(f"Plugin installed: {plugin_id} v{manifest.version}")
            return True
        except Exception as e:
            logger.error(f"Plugin install failed: {plugin_id}: {e}")
            return False

    async def execute(
        self,
        plugin_id: str,
        action: str,
        payload: Dict[str, Any],
        ctx: PluginContext,
    ) -> Dict[str, Any]:
        """Execute a plugin action in sandbox."""
        if plugin_id not in self._plugins:
            return {"status": "error", "error": f"Plugin not found: {plugin_id}"}

        if plugin_id not in self._enabled:
            return {"status": "error", "error": f"Plugin disabled: {plugin_id}"}

        plugin = self._plugins[plugin_id]

        try:
            result = await self._sandbox_execute(
                plugin.execute, action, payload, ctx
            )
            return result
        except PermissionError as e:
            return {"status": "permission_denied", "error": str(e)}
        except Exception as e:
            logger.error(f"Plugin {plugin_id} execution error: {e}")
            return {"status": "error", "error": str(e)}

    async def uninstall(self, plugin_id: str, ctx: PluginContext) -> bool:
        """Uninstall a plugin."""
        if plugin_id not in self._plugins:
            return False

        plugin = self._plugins[plugin_id]
        try:
            await plugin.on_uninstall(ctx)
        except Exception as e:
            logger.error(f"Plugin {plugin_id} uninstall hook error: {e}")

        del self._plugins[plugin_id]
        del self._manifests[plugin_id]
        self._enabled.discard(plugin_id)
        logger.info(f"Plugin uninstalled: {plugin_id}")
        return True

    def list_plugins(self) -> List[Dict[str, Any]]:
        """List all installed plugins."""
        return [
            {**m.to_dict(), "enabled": pid in self._enabled}
            for pid, m in self._manifests.items()
        ]

    def get_manifest(self, plugin_id: str) -> Optional[PluginManifest]:
        return self._manifests.get(plugin_id)

    def _verify_plugin(self, plugin: NexoraPlugin) -> bool:
        """Basic plugin integrity verification."""
        try:
            assert hasattr(plugin, "manifest"), "No manifest"
            assert hasattr(plugin, "execute"), "No execute method"
            assert plugin.manifest.id, "Empty plugin ID"
            assert "/" in plugin.manifest.id, "Plugin ID must be vendor/name"
            return True
        except AssertionError as e:
            logger.error(f"Plugin verification failed: {e}")
            return False

    async def _sandbox_execute(self, fn: Callable, *args, **kwargs):
        """Execute function in a safe context (future: Docker sandbox)."""
        import asyncio
        # Set timeout to prevent hung plugins
        return await asyncio.wait_for(fn(*args, **kwargs), timeout=60.0)


# ─── Built-in Example Plugin ──────────────────────────────────

class WebhookPlugin(NexoraPlugin):
    """
    Example built-in plugin: Webhook sender.
    Demonstrates the plugin SDK pattern.
    """

    manifest = PluginManifest(
        id="nexora/webhook",
        name="Webhook Sender",
        version="1.0.0",
        description="Send data to any webhook URL when events occur",
        author="Trustora Digital",
        author_url="https://trustora.digital",
        category=PluginCategory.INTEGRATION,
        permissions=[Permission.NETWORK],
        tags=["webhook", "integration", "automation"],
        verified=True,
    )

    async def on_install(self, ctx: PluginContext) -> None:
        self._logger.info(f"Webhook plugin installed for workspace {ctx.workspace_id}")

    async def on_uninstall(self, ctx: PluginContext) -> None:
        self._logger.info("Webhook plugin uninstalled")

    async def execute(
        self, action: str, payload: Dict[str, Any], ctx: PluginContext
    ) -> Dict[str, Any]:
        if action == "send":
            return await self._send_webhook(payload, ctx)
        elif action == "test":
            return await self._test_webhook(payload, ctx)
        return {"status": "error", "error": f"Unknown action: {action}"}

    async def _send_webhook(self, payload: Dict, ctx: PluginContext) -> Dict:
        url = payload.get("url", "")
        data = payload.get("data", {})
        headers = payload.get("headers", {"Content-Type": "application/json"})

        if not url:
            return {"status": "error", "error": "Webhook URL required"}

        result = await self.http_post(ctx, url, json=data, headers=headers)
        return {"status": "success", "webhook_response": result}

    async def _test_webhook(self, payload: Dict, ctx: PluginContext) -> Dict:
        url = payload.get("url", "")
        return await self.http_post(ctx, url, json={
            "test": True,
            "source": "nexora",
            "message": "NEXORA webhook test — Trustora Digital",
        })

    def get_actions(self) -> List[Dict]:
        return [
            {"name": "send", "description": "Send data to webhook URL"},
            {"name": "test", "description": "Test webhook connectivity"},
        ]


# ─── Global registry instance ─────────────────────────────────
registry = PluginRegistry()
