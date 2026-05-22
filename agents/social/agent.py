"""
NEXORA — Social Media Agent
AI-powered social media automation: posting, analytics, engagement.
Platforms: Instagram, TikTok, Facebook, X, LinkedIn, Telegram, WhatsApp, Discord, YouTube
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger("nexora.agent.social")


class Platform(str, Enum):
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"
    FACEBOOK = "facebook"
    TWITTER = "twitter"
    LINKEDIN = "linkedin"
    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    DISCORD = "discord"
    YOUTUBE = "youtube"


@dataclass
class SocialPost:
    platform: Platform
    content: str
    media_urls: List[str]
    hashtags: List[str]
    scheduled_at: Optional[datetime]
    status: str = "draft"


class SocialMediaAgent:
    """
    Social Media Agent — autonomous multi-platform content management.

    Capabilities:
    - AI content generation (captions, hashtags, descriptions)
    - Multi-platform scheduling and auto-posting
    - Engagement analytics and trend monitoring
    - Auto-reply and DM management
    - Hashtag research and optimization
    - Cross-platform campaign management
    """

    PLATFORM_CHAR_LIMITS = {
        Platform.TWITTER: 280,
        Platform.INSTAGRAM: 2200,
        Platform.LINKEDIN: 3000,
        Platform.FACEBOOK: 63206,
        Platform.TIKTOK: 2200,
    }

    BEST_POSTING_TIMES = {
        Platform.INSTAGRAM: ["08:00", "12:00", "17:00", "19:00"],
        Platform.TWITTER: ["09:00", "12:00", "15:00", "18:00"],
        Platform.LINKEDIN: ["07:30", "12:00", "17:30"],
        Platform.TIKTOK: ["06:00", "10:00", "19:00", "21:00"],
        Platform.YOUTUBE: ["14:00", "15:00", "16:00"],
    }

    def __init__(self):
        self._llm_client = None

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "post_content": self.post_content,
            "schedule_post": self.schedule_post,
            "generate_content": self.generate_content,
            "analyze_engagement": self.analyze_engagement,
            "auto_reply": self.setup_auto_reply,
            "trend_monitor": self.monitor_trends,
            "hashtag_research": self.research_hashtags,
            "bulk_schedule": self.bulk_schedule,
            "cross_post": self.cross_post,
        }
        handler = actions.get(action, self.generate_content)
        return await handler(payload)

    async def generate_content(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """AI-generate social media content."""
        topic = payload.get("topic", "")
        platforms = payload.get("platforms", [Platform.INSTAGRAM])
        tone = payload.get("tone", "professional")
        include_hashtags = payload.get("include_hashtags", True)
        language = payload.get("language", "id")  # Default: Indonesian

        logger.info(f"Generating content for {len(platforms)} platforms: {topic[:60]}")

        results = {}
        for platform in platforms:
            char_limit = self.PLATFORM_CHAR_LIMITS.get(Platform(platform), 500)

            prompt = self._build_content_prompt(
                topic, platform, char_limit, tone, language, include_hashtags
            )
            content = await self._call_llm(prompt)
            hashtags = await self._generate_hashtags(topic, platform) if include_hashtags else []

            results[platform] = {
                "content": content,
                "hashtags": hashtags,
                "char_count": len(content),
                "char_limit": char_limit,
                "best_times": self.BEST_POSTING_TIMES.get(Platform(platform), []),
            }

        return {
            "status": "success",
            "topic": topic,
            "platforms": results,
        }

    async def post_content(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Post content to specified platforms."""
        platform = Platform(payload.get("platform", "instagram"))
        content = payload.get("content", "")
        media_urls = payload.get("media_urls", [])
        hashtags = payload.get("hashtags", [])

        full_content = content
        if hashtags:
            full_content += "\n\n" + " ".join(f"#{tag}" for tag in hashtags)

        logger.info(f"Posting to {platform.value}: {content[:60]}")

        # Route to platform-specific poster
        poster_map = {
            Platform.TELEGRAM: self._post_telegram,
            Platform.DISCORD: self._post_discord,
            Platform.TWITTER: self._post_twitter,
            Platform.INSTAGRAM: self._post_instagram,
            Platform.WHATSAPP: self._post_whatsapp,
        }

        poster = poster_map.get(platform, self._post_generic)
        result = await poster(full_content, media_urls, payload)

        return {
            "status": result.get("status", "error"),
            "platform": platform.value,
            "post_id": result.get("post_id"),
            "url": result.get("url"),
            "content_preview": content[:100],
        }

    async def schedule_post(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Schedule a post for future publication."""
        platform = payload.get("platform", "instagram")
        content = payload.get("content", "")
        scheduled_at = payload.get("scheduled_at")
        use_best_time = payload.get("use_best_time", False)

        if use_best_time:
            # Find next best posting time
            best_times = self.BEST_POSTING_TIMES.get(Platform(platform), ["12:00"])
            scheduled_at = self._next_best_time(best_times)

        post = SocialPost(
            platform=Platform(platform),
            content=content,
            media_urls=payload.get("media_urls", []),
            hashtags=payload.get("hashtags", []),
            scheduled_at=scheduled_at,
            status="scheduled",
        )

        # TODO: persist to database for scheduler pickup
        logger.info(f"Scheduled post for {platform} at {scheduled_at}")

        return {
            "status": "scheduled",
            "platform": platform,
            "scheduled_at": str(scheduled_at),
            "content_preview": content[:100],
        }

    async def bulk_schedule(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Schedule multiple posts across platforms."""
        posts = payload.get("posts", [])
        results = []

        for post in posts:
            result = await self.schedule_post(post)
            results.append(result)

        return {
            "status": "success",
            "total_scheduled": len(results),
            "posts": results,
        }

    async def cross_post(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Post same content to multiple platforms simultaneously."""
        content = payload.get("content", "")
        platforms = payload.get("platforms", ["instagram", "twitter", "linkedin"])
        media_urls = payload.get("media_urls", [])

        tasks = []
        for platform in platforms:
            adapted_content = await self._adapt_content_for_platform(
                content, Platform(platform)
            )
            tasks.append(
                self.post_content({
                    "platform": platform,
                    "content": adapted_content,
                    "media_urls": media_urls,
                })
            )

        results = await asyncio.gather(*tasks, return_exceptions=True)

        return {
            "status": "success",
            "platforms": platforms,
            "results": [
                r if not isinstance(r, Exception) else {"status": "error", "error": str(r)}
                for r in results
            ],
        }

    async def analyze_engagement(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze engagement metrics for posts."""
        platform = payload.get("platform", "instagram")
        period_days = payload.get("period_days", 30)

        # Simulated analytics (would connect to real API)
        analytics = {
            "platform": platform,
            "period_days": period_days,
            "metrics": {
                "total_reach": 12450,
                "total_impressions": 28300,
                "engagement_rate": 4.2,
                "follower_growth": 234,
                "top_performing_post": {
                    "content_preview": "...",
                    "reach": 3200,
                    "likes": 189,
                    "comments": 34,
                },
                "best_posting_time": "19:00",
                "audience_demographics": {
                    "age_18_24": 32,
                    "age_25_34": 41,
                    "age_35_44": 18,
                    "age_45_plus": 9,
                },
            },
            "recommendations": [
                "Post at 19:00 for maximum reach",
                "Use 5-10 relevant hashtags",
                "Video content gets 2x more engagement",
                "Reply to comments within 1 hour",
            ],
        }

        return {"status": "success", "analytics": analytics}

    async def monitor_trends(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor trending topics and hashtags."""
        platform = payload.get("platform", "twitter")
        location = payload.get("location", "Indonesia")
        niche = payload.get("niche", "technology")

        # Would connect to real platform trending APIs
        trends = {
            "platform": platform,
            "location": location,
            "trending_hashtags": [
                "#AIIndonesia", "#TechNews", "#Startup",
                "#DigitalIndonesia", "#MachineLearning",
            ],
            "trending_topics": [
                "AI automation tools",
                "Open source platforms",
                "Tech startup ecosystem",
            ],
            "opportunity_score": 78,
            "recommended_content_type": "educational thread",
        }

        return {"status": "success", "trends": trends}

    async def research_hashtags(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Research and recommend optimal hashtags."""
        topic = payload.get("topic", "")
        platform = payload.get("platform", "instagram")
        count = payload.get("count", 30)

        prompt = f"""Generate {count} relevant hashtags for the topic '{topic}' 
on {platform}. Mix high-volume (>1M), medium (100K-1M), and niche (<100K) hashtags.
Return as JSON: {{"hashtags": [...], "categories": {{"high": [...], "medium": [...], "niche": [...]}}}}"""

        result = await self._call_llm(prompt)

        return {
            "status": "success",
            "topic": topic,
            "platform": platform,
            "hashtags_raw": result,
        }

    async def setup_auto_reply(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Configure AI-powered auto-reply rules."""
        platform = payload.get("platform", "telegram")
        rules = payload.get("rules", [])
        ai_mode = payload.get("ai_mode", True)

        config = {
            "platform": platform,
            "ai_mode": ai_mode,
            "rules_count": len(rules),
            "status": "configured",
        }

        logger.info(f"Auto-reply configured for {platform}")
        return {"status": "success", "config": config}

    # ─── Platform-specific posters ────────────────────────────

    async def _post_telegram(
        self, content: str, media_urls: List[str], payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Post to Telegram via Bot API."""
        try:
            from app.core.config import settings
            import httpx

            if not settings.TELEGRAM_BOT_TOKEN:
                return {"status": "error", "error": "TELEGRAM_BOT_TOKEN not configured"}

            chat_id = payload.get("chat_id", "")
            url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"

            async with httpx.AsyncClient() as client:
                response = await client.post(url, json={
                    "chat_id": chat_id,
                    "text": content,
                    "parse_mode": "HTML",
                })
                data = response.json()

                if data.get("ok"):
                    return {
                        "status": "success",
                        "post_id": str(data["result"]["message_id"]),
                    }
                else:
                    return {"status": "error", "error": data.get("description")}

        except Exception as e:
            logger.error(f"Telegram post error: {e}")
            return {"status": "error", "error": str(e)}

    async def _post_discord(
        self, content: str, media_urls: List[str], payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Post to Discord channel via webhook or bot."""
        try:
            from app.core.config import settings
            import httpx

            webhook_url = payload.get("webhook_url", "")
            if not webhook_url:
                return {"status": "error", "error": "Discord webhook_url required"}

            async with httpx.AsyncClient() as client:
                response = await client.post(webhook_url, json={"content": content})
                return {
                    "status": "success" if response.status_code == 204 else "error",
                    "status_code": response.status_code,
                }

        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def _post_twitter(
        self, content: str, media_urls: List[str], payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Post to X/Twitter via API v2."""
        # Would use tweepy or direct API call
        return {"status": "pending", "message": "Twitter API key required"}

    async def _post_instagram(
        self, content: str, media_urls: List[str], payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Post to Instagram via Graph API."""
        return {"status": "pending", "message": "Instagram API credentials required"}

    async def _post_whatsapp(
        self, content: str, media_urls: List[str], payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Post to WhatsApp Business via Cloud API."""
        try:
            from app.core.config import settings
            import httpx

            if not settings.WHATSAPP_ACCESS_TOKEN:
                return {"status": "error", "error": "WHATSAPP_ACCESS_TOKEN not configured"}

            phone_number_id = settings.WHATSAPP_PHONE_NUMBER_ID
            to = payload.get("to", "")

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"https://graph.facebook.com/v18.0/{phone_number_id}/messages",
                    headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"},
                    json={
                        "messaging_product": "whatsapp",
                        "to": to,
                        "type": "text",
                        "text": {"body": content},
                    }
                )
                return {
                    "status": "success" if response.status_code == 200 else "error",
                    "data": response.json(),
                }

        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def _post_generic(
        self, content: str, media_urls: List[str], payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {"status": "error", "error": "Platform not yet implemented"}

    # ─── Helpers ──────────────────────────────────────────────

    def _build_content_prompt(
        self, topic: str, platform: str, char_limit: int,
        tone: str, language: str, include_hashtags: bool
    ) -> str:
        lang_map = {"id": "Indonesian", "en": "English"}
        lang_name = lang_map.get(language, language)

        return f"""Write a {tone} social media post for {platform} about: {topic}

Requirements:
- Language: {lang_name}
- Maximum {char_limit} characters
- Optimized for {platform} engagement
- {"Include relevant hashtags" if include_hashtags else "No hashtags"}
- Hook in first sentence
- Call to action at end

Return ONLY the post content, no explanation."""

    async def _generate_hashtags(self, topic: str, platform: str) -> List[str]:
        prompt = f"Generate 10 relevant hashtags (no #) for '{topic}' on {platform}. Return as comma-separated list."
        result = await self._call_llm(prompt)
        return [tag.strip().replace("#", "") for tag in result.split(",")][:10]

    async def _adapt_content_for_platform(
        self, content: str, platform: Platform
    ) -> str:
        char_limit = self.PLATFORM_CHAR_LIMITS.get(platform, 500)
        if len(content) <= char_limit:
            return content

        # Truncate intelligently
        return content[:char_limit - 3] + "..."

    def _next_best_time(self, best_times: List[str]) -> datetime:
        """Get the next upcoming best posting time."""
        now = datetime.now()
        for time_str in best_times:
            hour, minute = map(int, time_str.split(":"))
            candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if candidate > now:
                return candidate
        # Next day, first best time
        hour, minute = map(int, best_times[0].split(":"))
        return (now + timedelta(days=1)).replace(hour=hour, minute=minute, second=0)

    async def _call_llm(self, prompt: str) -> str:
        """Call LLM for content generation."""
        try:
            import anthropic
            from app.core.config import settings

            if settings.ANTHROPIC_API_KEY:
                client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                message = await client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=1024,
                    messages=[{"role": "user", "content": prompt}],
                )
                return message.content[0].text
        except Exception:
            pass

        try:
            import httpx
            from app.core.config import settings
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{settings.OLLAMA_URL}/api/generate",
                    json={"model": settings.OLLAMA_DEFAULT_MODEL, "prompt": prompt, "stream": False},
                    timeout=30.0,
                )
                return resp.json().get("response", "")
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return ""


class Agent:
    def __init__(self):
        self._agent = SocialMediaAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
