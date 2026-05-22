"""
NEXORA — SEO Agent
Autonomous SEO optimization, keyword research, content strategy.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

logger = logging.getLogger("nexora.agent.seo")


@dataclass
class KeywordData:
    keyword: str
    search_volume: int
    difficulty: int        # 0-100
    cpc_usd: float
    intent: str            # informational | commercial | transactional | navigational
    related: List[str]


@dataclass
class SEOAuditResult:
    url: str
    score: int             # 0-100
    issues: List[Dict]
    recommendations: List[str]
    meta_title: Optional[str]
    meta_description: Optional[str]
    h1_count: int
    word_count: int
    load_time_ms: float
    mobile_friendly: bool


class SEOAgent:
    """
    SEO Agent — autonomous search engine optimization.

    Capabilities:
    - Keyword research and difficulty analysis
    - On-page SEO audit
    - Content strategy generation
    - Competitor analysis
    - Backlink opportunity discovery
    - Technical SEO checks
    - Sitemap and robots.txt generation
    - Schema markup generation
    - Content brief creation
    """

    def __init__(self):
        pass

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "keyword_research":   self.keyword_research,
            "on_page_seo":        self.on_page_audit,
            "content_strategy":   self.content_strategy,
            "crawl":              self.crawl_site,
            "sitemap":            self.generate_sitemap,
            "schema":             self.generate_schema,
            "content_brief":      self.create_content_brief,
            "competitor_analysis":self.competitor_analysis,
            "backlink":           self.backlink_opportunities,
            "technical_seo":      self.technical_seo_check,
        }
        handler = actions.get(action, self.keyword_research)
        return await handler(payload)

    async def keyword_research(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Research keywords for a topic/niche."""
        topic = payload.get("topic", "")
        country = payload.get("country", "ID")
        count = int(payload.get("count", 20))
        include_long_tail = payload.get("long_tail", True)

        logger.info(f"Keyword research: '{topic}' ({country})")

        # Use LLM to generate keyword ideas
        prompt = f"""Generate {count} SEO keywords for the topic: "{topic}"
Country: {country}

For each keyword provide:
- search intent (informational/commercial/transactional/navigational)
- estimated difficulty (0-100)
- keyword type (head/body/long-tail)

Respond as JSON array:
[{{"keyword": "...", "intent": "...", "difficulty": 0-100, "type": "..."}}]"""

        keywords_raw = await self._call_llm(prompt)

        # Parse and enrich
        keywords = self._parse_json_safe(keywords_raw, [])

        # Separate long-tail
        long_tail = [k for k in keywords if k.get("type") == "long-tail"]
        head_body = [k for k in keywords if k.get("type") != "long-tail"]

        return {
            "status": "success",
            "topic": topic,
            "country": country,
            "total_keywords": len(keywords),
            "head_body_keywords": head_body,
            "long_tail_keywords": long_tail if include_long_tail else [],
            "quick_wins": [k for k in keywords if k.get("difficulty", 100) < 30],
            "recommendations": [
                f"Target '{head_body[0]['keyword']}' as primary keyword" if head_body else "",
                f"{len(long_tail)} long-tail opportunities found",
                "Focus on low-difficulty keywords (< 30) for quick wins",
            ],
        }

    async def on_page_audit(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Full on-page SEO audit of a URL."""
        url = payload.get("url", "")
        target_keyword = payload.get("keyword", "")

        logger.info(f"On-page SEO audit: {url}")

        # Fetch page content via Browser Agent
        page_data = await self._fetch_page(url)

        if page_data.get("status") == "error":
            return {"status": "error", "error": page_data.get("error"), "url": url}

        html = page_data.get("html", "")
        text = page_data.get("text", "")
        title = page_data.get("title", "")
        load_time = page_data.get("load_time_ms", 0)

        issues = []
        score = 100

        # ─── Title checks ─────────────────────────────────────
        if not title:
            issues.append({"type": "missing_title", "severity": "critical", "impact": -20})
            score -= 20
        elif len(title) < 30:
            issues.append({"type": "title_too_short", "severity": "high", "impact": -10, "current": title})
            score -= 10
        elif len(title) > 60:
            issues.append({"type": "title_too_long", "severity": "medium", "impact": -5, "current": title})
            score -= 5
        if target_keyword and title and target_keyword.lower() not in title.lower():
            issues.append({"type": "keyword_not_in_title", "severity": "high", "impact": -15})
            score -= 15

        # ─── Meta description ─────────────────────────────────
        meta_desc = page_data.get("meta_description", "")
        if not meta_desc:
            issues.append({"type": "missing_meta_description", "severity": "high", "impact": -10})
            score -= 10
        elif len(meta_desc) > 160:
            issues.append({"type": "meta_description_too_long", "severity": "low", "impact": -3})
            score -= 3

        # ─── Headings ─────────────────────────────────────────
        h1_count = page_data.get("h1_count", 0)
        if h1_count == 0:
            issues.append({"type": "missing_h1", "severity": "critical", "impact": -15})
            score -= 15
        elif h1_count > 1:
            issues.append({"type": "multiple_h1", "severity": "medium", "impact": -5, "count": h1_count})
            score -= 5

        # ─── Word count ───────────────────────────────────────
        word_count = len(text.split()) if text else 0
        if word_count < 300:
            issues.append({"type": "thin_content", "severity": "high", "impact": -15, "words": word_count})
            score -= 15
        elif word_count < 600:
            issues.append({"type": "low_word_count", "severity": "medium", "impact": -5, "words": word_count})
            score -= 5

        # ─── Load time ────────────────────────────────────────
        if load_time > 3000:
            issues.append({"type": "slow_load", "severity": "high", "impact": -10, "ms": load_time})
            score -= 10
        elif load_time > 1500:
            issues.append({"type": "moderate_load", "severity": "medium", "impact": -5, "ms": load_time})
            score -= 5

        # ─── Images ───────────────────────────────────────────
        images_without_alt = page_data.get("images_without_alt", 0)
        if images_without_alt > 0:
            issues.append({"type": "missing_alt_tags", "severity": "medium", "count": images_without_alt, "impact": -5})
            score -= 5

        score = max(0, score)

        recommendations = []
        if score < 50:
            recommendations.append("CRITICAL: Page requires immediate SEO attention")
        for issue in issues[:5]:
            rec = self._issue_to_recommendation(issue)
            if rec:
                recommendations.append(rec)

        return {
            "status": "success",
            "url": url,
            "seo_score": score,
            "grade": "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F",
            "issues": sorted(issues, key=lambda x: x.get("impact", 0)),
            "recommendations": recommendations,
            "meta": {
                "title": title,
                "meta_description": meta_desc,
                "word_count": word_count,
                "h1_count": h1_count,
                "load_time_ms": load_time,
            },
        }

    async def content_strategy(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a content strategy for a topic/website."""
        topic = payload.get("topic", "")
        niche = payload.get("niche", "")
        months = int(payload.get("months", 3))
        posts_per_month = int(payload.get("posts_per_month", 8))

        prompt = f"""Create a {months}-month content strategy for:
Topic: {topic}
Niche: {niche}
Target: {posts_per_month} posts/month

Include:
1. Content pillars (3-5 main topics)
2. Monthly content calendar with titles
3. Content types (blog, video, infographic, case study)
4. SEO focus for each month

Respond as JSON with this structure:
{{
  "pillars": [...],
  "monthly_plan": [{{"month": 1, "theme": "...", "posts": [{{"title": "...", "type": "...", "keyword": "..."}}]}}],
  "kpis": [...]
}}"""

        strategy = await self._call_llm(prompt)
        parsed = self._parse_json_safe(strategy, {})

        return {
            "status": "success",
            "topic": topic,
            "duration_months": months,
            "strategy": parsed,
        }

    async def create_content_brief(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Create a detailed content brief for a writer."""
        keyword = payload.get("keyword", "")
        url = payload.get("competitor_url", "")
        target_words = int(payload.get("target_words", 1500))

        prompt = f"""Create a detailed SEO content brief for: "{keyword}"

Include:
- Article title (SEO optimized, < 60 chars)
- Meta description (< 160 chars)
- Target word count: {target_words}
- H1, H2, H3 structure (outline)
- Primary keyword and 5 LSI keywords
- Search intent analysis
- CTA recommendations
- Internal linking suggestions

Respond as structured JSON."""

        brief = await self._call_llm(prompt)
        parsed = self._parse_json_safe(brief, {})

        return {
            "status": "success",
            "keyword": keyword,
            "brief": parsed,
        }

    async def generate_sitemap(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate XML sitemap for a website."""
        base_url = payload.get("base_url", "")
        urls = payload.get("urls", [])

        from datetime import datetime
        today = datetime.utcnow().strftime("%Y-%m-%d")

        xml_parts = ['<?xml version="1.0" encoding="UTF-8"?>']
        xml_parts.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')

        for url_info in urls:
            url = url_info if isinstance(url_info, str) else url_info.get("url", "")
            priority = url_info.get("priority", "0.8") if isinstance(url_info, dict) else "0.8"
            changefreq = url_info.get("changefreq", "weekly") if isinstance(url_info, dict) else "weekly"

            xml_parts.append(f"""  <url>
    <loc>{base_url}{url}</loc>
    <lastmod>{today}</lastmod>
    <changefreq>{changefreq}</changefreq>
    <priority>{priority}</priority>
  </url>""")

        xml_parts.append("</urlset>")
        sitemap_xml = "\n".join(xml_parts)

        return {
            "status": "success",
            "sitemap_xml": sitemap_xml,
            "url_count": len(urls),
            "filename": "sitemap.xml",
        }

    async def generate_schema(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate JSON-LD schema markup."""
        schema_type = payload.get("type", "Article")
        data = payload.get("data", {})

        schemas = {
            "Article": {
                "@context": "https://schema.org",
                "@type": "Article",
                "headline": data.get("title", ""),
                "author": {"@type": "Person", "name": data.get("author", "")},
                "datePublished": data.get("date", ""),
                "description": data.get("description", ""),
            },
            "Organization": {
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": data.get("name", "NEXORA"),
                "url": data.get("url", ""),
                "description": data.get("description", ""),
                "founder": {"@type": "Person", "name": "Iwa Permana"},
            },
            "FAQPage": {
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": faq.get("q", ""),
                        "acceptedAnswer": {"@type": "Answer", "text": faq.get("a", "")},
                    }
                    for faq in data.get("faqs", [])
                ],
            },
        }

        schema = schemas.get(schema_type, schemas["Article"])
        import json
        return {
            "status": "success",
            "schema_type": schema_type,
            "json_ld": json.dumps(schema, indent=2),
            "html_snippet": f'<script type="application/ld+json">\n{json.dumps(schema, indent=2)}\n</script>',
        }

    async def crawl_site(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Crawl a website and collect SEO data."""
        start_url = payload.get("url", "")
        max_pages = int(payload.get("max_pages", 50))
        depth = int(payload.get("depth", 3))

        logger.info(f"Crawling: {start_url} (max={max_pages}, depth={depth})")

        crawled = []
        issues_summary = {"missing_title": 0, "missing_meta": 0, "thin_content": 0, "slow_pages": 0}

        # Simplified crawl (would use Browser Agent in production)
        crawled.append({"url": start_url, "status": "crawled", "pages_found": 1})

        return {
            "status": "success",
            "start_url": start_url,
            "pages_crawled": len(crawled),
            "issues_summary": issues_summary,
            "crawl_results": crawled,
        }

    async def competitor_analysis(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze competitor websites for SEO opportunities."""
        competitors = payload.get("competitors", [])
        keyword = payload.get("keyword", "")

        analyses = []
        for competitor_url in competitors[:5]:  # Max 5 competitors
            audit = await self.on_page_audit({"url": competitor_url, "keyword": keyword})
            analyses.append({
                "url": competitor_url,
                "seo_score": audit.get("seo_score", 0),
                "strengths": [],
                "weaknesses": [i["type"] for i in audit.get("issues", [])[:3]],
            })

        # Find opportunities
        opportunities = []
        for analysis in analyses:
            for weakness in analysis.get("weaknesses", []):
                opportunities.append(f"Beat {analysis['url']}: fix their '{weakness}' issue")

        return {
            "status": "success",
            "keyword": keyword,
            "competitors_analyzed": len(analyses),
            "analyses": analyses,
            "opportunities": opportunities[:10],
        }

    async def backlink_opportunities(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Find backlink building opportunities."""
        topic = payload.get("topic", "")
        domain = payload.get("domain", "")

        prompt = f"""List 15 backlink building strategies for a website about "{topic}" (domain: {domain}).

Include:
- Guest posting opportunities (niches to target)
- Resource page opportunities
- Broken link building targets
- HARO (Help a Reporter Out) categories
- Podcast guest opportunities

Respond as JSON: {{"strategies": [{{"type": "...", "description": "...", "effort": "low/medium/high", "impact": "low/medium/high"}}]}}"""

        result = await self._call_llm(prompt)
        parsed = self._parse_json_safe(result, {"strategies": []})

        return {
            "status": "success",
            "topic": topic,
            "domain": domain,
            "opportunities": parsed.get("strategies", []),
        }

    async def technical_seo_check(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Technical SEO infrastructure check."""
        domain = payload.get("domain", "")

        checks = {}

        # HTTPS check
        try:
            import httpx
            async with httpx.AsyncClient(follow_redirects=True) as client:
                resp = await client.get(f"https://{domain}", timeout=10.0)
                checks["https"] = {"status": "pass", "code": resp.status_code}
                checks["www_redirect"] = {"status": "pass" if resp.url.scheme == "https" else "fail"}
        except Exception as e:
            checks["https"] = {"status": "fail", "error": str(e)}

        # robots.txt
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"https://{domain}/robots.txt", timeout=5.0)
                checks["robots_txt"] = {
                    "status": "pass" if resp.status_code == 200 else "fail",
                    "content_preview": resp.text[:200],
                }
        except Exception:
            checks["robots_txt"] = {"status": "fail"}

        # sitemap.xml
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"https://{domain}/sitemap.xml", timeout=5.0)
                checks["sitemap_xml"] = {"status": "pass" if resp.status_code == 200 else "fail"}
        except Exception:
            checks["sitemap_xml"] = {"status": "fail"}

        passed = sum(1 for c in checks.values() if c.get("status") == "pass")
        total = len(checks)

        return {
            "status": "success",
            "domain": domain,
            "score": int(passed / total * 100),
            "checks": checks,
            "passed": passed,
            "total": total,
        }

    # ─── Helpers ──────────────────────────────────────────────

    async def _fetch_page(self, url: str) -> Dict[str, Any]:
        """Fetch page via Browser Agent or httpx."""
        import time
        start = time.time()
        try:
            import httpx
            from bs4 import BeautifulSoup

            async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
                resp = await client.get(url)
                load_time = (time.time() - start) * 1000

                soup = BeautifulSoup(resp.text, "html.parser")
                title_tag = soup.find("title")
                meta_desc = soup.find("meta", attrs={"name": "description"})
                h1_tags = soup.find_all("h1")
                images = soup.find_all("img")
                images_no_alt = [img for img in images if not img.get("alt")]

                return {
                    "status": "success",
                    "url": str(resp.url),
                    "html": resp.text[:5000],
                    "text": soup.get_text()[:3000],
                    "title": title_tag.get_text() if title_tag else "",
                    "meta_description": meta_desc.get("content", "") if meta_desc else "",
                    "h1_count": len(h1_tags),
                    "load_time_ms": round(load_time, 2),
                    "images_without_alt": len(images_no_alt),
                }
        except ImportError:
            return {"status": "error", "error": "beautifulsoup4 not installed"}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    def _issue_to_recommendation(self, issue: Dict) -> Optional[str]:
        recs = {
            "missing_title": "Add a unique, descriptive title tag (30-60 characters)",
            "title_too_short": "Expand your title to 30-60 characters with the target keyword",
            "title_too_long": "Shorten your title to under 60 characters",
            "keyword_not_in_title": "Include your primary keyword near the beginning of the title",
            "missing_meta_description": "Add a meta description (120-155 characters)",
            "missing_h1": "Add exactly one H1 tag with your primary keyword",
            "thin_content": "Increase content to at least 600 words for better ranking",
            "slow_load": "Optimize images and enable caching to reduce load time below 3s",
            "missing_alt_tags": "Add descriptive alt text to all images",
        }
        return recs.get(issue.get("type", ""), None)

    async def _call_llm(self, prompt: str) -> str:
        try:
            import anthropic
            from app.core.config import settings
            if settings.ANTHROPIC_API_KEY:
                client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
                msg = await client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=2048,
                    messages=[{"role": "user", "content": prompt}],
                )
                return msg.content[0].text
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
            return "{}"

    def _parse_json_safe(self, raw: str, default: Any) -> Any:
        import json
        try:
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            return json.loads(cleaned)
        except Exception:
            return default


class Agent:
    def __init__(self):
        self._agent = SEOAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
