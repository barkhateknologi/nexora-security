"""NEXORA — Plugins API"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional, List
from pydantic import BaseModel

router = APIRouter()


class PluginExecute(BaseModel):
    action: str
    payload: Dict[str, Any] = {}


@router.get("/marketplace")
async def list_marketplace():
    """List plugins in marketplace."""
    return {
        "plugins": [
            {"id": "nexora/webhook",       "name": "Webhook Sender",        "category": "integration", "verified": True,  "paid": False, "rating": 4.9},
            {"id": "nexora/slack-notify",  "name": "Slack Notifications",   "category": "integration", "verified": True,  "paid": False, "rating": 4.8},
            {"id": "nexora/html-report",   "name": "HTML Report Generator", "category": "utility",     "verified": True,  "paid": False, "rating": 4.7},
            {"id": "community/shopify",    "name": "Shopify Integration",   "category": "ecommerce",   "verified": True,  "paid": True,  "price_usd": 9.99,  "rating": 4.6},
            {"id": "community/gpt-vision", "name": "GPT Vision Analysis",   "category": "ai_agent",    "verified": True,  "paid": True,  "price_usd": 19.99, "rating": 4.5},
            {"id": "community/wp-seo",     "name": "WordPress SEO Sync",    "category": "seo",         "verified": False, "paid": False, "rating": 4.2},
        ],
        "total": 6,
        "categories": ["integration","utility","ecommerce","ai_agent","seo","automation"],
    }


@router.get("/installed")
async def list_installed():
    from plugins.sdk.base import registry
    return {"plugins": registry.list_plugins()}


@router.post("/{plugin_id}/execute")
async def execute_plugin(plugin_id: str, req: PluginExecute):
    from plugins.sdk.base import registry, PluginContext, Permission
    ctx = PluginContext(
        plugin_id=plugin_id,
        instance_id="local",
        user_id=None,
        workspace_id=None,
        granted_permissions=list(Permission),
    )
    result = await registry.execute(plugin_id, req.action, req.payload, ctx)
    return result


@router.get("/{plugin_id}")
async def get_plugin(plugin_id: str):
    from plugins.sdk.base import registry
    manifest = registry.get_manifest(plugin_id)
    if not manifest:
        raise HTTPException(status_code=404, detail="Plugin not found")
    return manifest.to_dict()
