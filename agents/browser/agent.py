"""
NEXORA — Browser Agent
Autonomous web automation using Playwright.
Capabilities: navigation, scraping, form filling, screenshots, RPA.
Created by: Iwa Permana | Trustora Digital
"""
import asyncio
import logging
import base64
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

logger = logging.getLogger("nexora.agent.browser")


@dataclass
class BrowserSession:
    session_id: str
    url: str
    title: str
    cookies: List[Dict] = None
    local_storage: Dict = None


class BrowserAgent:
    """
    Browser Agent — autonomous web interaction via Playwright.

    Capabilities:
    - Navigate to URLs and interact with pages
    - Extract data (scraping) from any website
    - Fill and submit forms automatically
    - Take screenshots and generate PDF snapshots
    - Handle authentication flows
    - Execute JavaScript in page context
    - Monitor page changes (change detection)
    - API interaction via browser context
    """

    DEFAULT_TIMEOUT = 30_000  # 30 seconds
    DEFAULT_VIEWPORT = {"width": 1280, "height": 720}

    def __init__(self):
        self._browser = None
        self._playwright = None

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "navigate": self.navigate,
            "scrape": self.scrape,
            "fill_form": self.fill_form,
            "screenshot": self.screenshot,
            "click": self.click_element,
            "extract_data": self.extract_structured_data,
            "execute_js": self.execute_javascript,
            "pdf": self.generate_pdf,
            "monitor": self.monitor_page,
            "bulk_scrape": self.bulk_scrape,
        }
        handler = actions.get(action, self.navigate)
        return await handler(payload)

    async def navigate(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Navigate to a URL and return page content."""
        url = payload.get("url", "")
        wait_for = payload.get("wait_for", "networkidle")
        extract_text = payload.get("extract_text", True)

        logger.info(f"Navigating to: {url}")

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until=wait_for, timeout=self.DEFAULT_TIMEOUT)

                title = await page.title()
                current_url = page.url

                result = {
                    "status": "success",
                    "url": current_url,
                    "title": title,
                }

                if extract_text:
                    text = await page.inner_text("body")
                    result["text"] = text[:5000]  # Limit text size

                if payload.get("screenshot"):
                    img = await page.screenshot(type="png")
                    result["screenshot_b64"] = base64.b64encode(img).decode()

                return result

            except Exception as e:
                logger.error(f"Navigation error: {e}")
                return {"status": "error", "error": str(e), "url": url}

    async def scrape(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Scrape structured data from a webpage."""
        url = payload.get("url", "")
        selectors = payload.get("selectors", {})
        # Example: {"title": "h1", "price": ".price", "links": "a[href]"}

        logger.info(f"Scraping: {url}")

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until="networkidle", timeout=self.DEFAULT_TIMEOUT)

                scraped = {}
                for field_name, selector in selectors.items():
                    try:
                        elements = await page.query_selector_all(selector)
                        if len(elements) == 1:
                            scraped[field_name] = await elements[0].inner_text()
                        else:
                            scraped[field_name] = [
                                await el.inner_text() for el in elements[:50]
                            ]
                    except Exception as e:
                        scraped[field_name] = None
                        logger.debug(f"Selector '{selector}' failed: {e}")

                # Auto-extract if no selectors provided
                if not selectors:
                    scraped = await self._auto_extract(page)

                return {
                    "status": "success",
                    "url": url,
                    "data": scraped,
                }

            except Exception as e:
                return {"status": "error", "error": str(e), "url": url}

    async def fill_form(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Fill and submit a web form."""
        url = payload.get("url", "")
        fields = payload.get("fields", {})
        # Example: {"#username": "john", "#password": "secret"}
        submit_selector = payload.get("submit", "button[type=submit]")
        wait_after = payload.get("wait_after", "networkidle")

        logger.info(f"Filling form at: {url}")

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=self.DEFAULT_TIMEOUT)

                # Fill each field
                for selector, value in fields.items():
                    element = await page.wait_for_selector(selector, timeout=5000)
                    if element:
                        await element.click()
                        await element.fill(str(value))
                        await asyncio.sleep(0.1)  # Human-like delay

                # Submit
                submit_btn = await page.query_selector(submit_selector)
                if submit_btn:
                    await submit_btn.click()
                    await page.wait_for_load_state(wait_after, timeout=self.DEFAULT_TIMEOUT)

                return {
                    "status": "success",
                    "url": page.url,
                    "title": await page.title(),
                    "fields_filled": len(fields),
                }

            except Exception as e:
                return {"status": "error", "error": str(e)}

    async def screenshot(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Take a screenshot of a webpage."""
        url = payload.get("url", "")
        full_page = payload.get("full_page", False)
        selector = payload.get("selector")  # Screenshot specific element
        output_path = payload.get("output_path")

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until="networkidle", timeout=self.DEFAULT_TIMEOUT)

                options = {"type": "png", "full_page": full_page}

                if selector:
                    element = await page.query_selector(selector)
                    if element:
                        img_bytes = await element.screenshot(**options)
                    else:
                        return {"status": "error", "error": f"Selector not found: {selector}"}
                else:
                    img_bytes = await page.screenshot(**options)

                if output_path:
                    with open(output_path, "wb") as f:
                        f.write(img_bytes)

                return {
                    "status": "success",
                    "url": url,
                    "screenshot_b64": base64.b64encode(img_bytes).decode(),
                    "size_bytes": len(img_bytes),
                    "saved_to": output_path,
                }

            except Exception as e:
                return {"status": "error", "error": str(e)}

    async def click_element(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Click an element on a page."""
        url = payload.get("url", "")
        selector = payload.get("selector", "")
        wait_for_nav = payload.get("wait_for_navigation", True)

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=self.DEFAULT_TIMEOUT)

                element = await page.wait_for_selector(selector, timeout=10000)
                if not element:
                    return {"status": "error", "error": f"Element not found: {selector}"}

                if wait_for_nav:
                    async with page.expect_navigation(timeout=self.DEFAULT_TIMEOUT):
                        await element.click()
                else:
                    await element.click()

                return {
                    "status": "success",
                    "url": page.url,
                    "title": await page.title(),
                }

            except Exception as e:
                return {"status": "error", "error": str(e)}

    async def extract_structured_data(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Use AI to extract structured data from a page."""
        url = payload.get("url", "")
        schema = payload.get("schema", {})
        # Example: {"products": [{"name": str, "price": float}]}

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until="networkidle", timeout=self.DEFAULT_TIMEOUT)
                page_text = await page.inner_text("body")

                # Use LLM to extract according to schema
                extracted = await self._llm_extract(page_text, schema, url)

                return {
                    "status": "success",
                    "url": url,
                    "data": extracted,
                    "schema": schema,
                }

            except Exception as e:
                return {"status": "error", "error": str(e)}

    async def execute_javascript(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute JavaScript in page context."""
        url = payload.get("url", "")
        script = payload.get("script", "")

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=self.DEFAULT_TIMEOUT)
                result = await page.evaluate(script)
                return {
                    "status": "success",
                    "result": result,
                    "url": url,
                }
            except Exception as e:
                return {"status": "error", "error": str(e)}

    async def generate_pdf(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate PDF from a webpage."""
        url = payload.get("url", "")
        output_path = payload.get("output_path", "/tmp/nexora_page.pdf")

        async with self._get_browser_context(browser_type="chromium") as (browser, context, page):
            try:
                await page.goto(url, wait_until="networkidle", timeout=self.DEFAULT_TIMEOUT)
                await page.pdf(path=output_path, format="A4", print_background=True)
                return {
                    "status": "success",
                    "url": url,
                    "pdf_path": output_path,
                }
            except Exception as e:
                return {"status": "error", "error": str(e)}

    async def monitor_page(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor a page for changes and return diff."""
        url = payload.get("url", "")
        selector = payload.get("selector", "body")
        previous_content = payload.get("previous_content", "")

        async with self._get_browser_context() as (browser, context, page):
            try:
                await page.goto(url, wait_until="networkidle", timeout=self.DEFAULT_TIMEOUT)
                element = await page.query_selector(selector)
                current_content = await element.inner_text() if element else ""

                changed = current_content != previous_content

                return {
                    "status": "success",
                    "url": url,
                    "changed": changed,
                    "current_content": current_content[:2000],
                    "previous_content": previous_content[:2000],
                }
            except Exception as e:
                return {"status": "error", "error": str(e)}

    async def bulk_scrape(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Scrape multiple URLs concurrently."""
        urls = payload.get("urls", [])
        selectors = payload.get("selectors", {})
        max_concurrent = int(payload.get("max_concurrent", 5))

        semaphore = asyncio.Semaphore(max_concurrent)
        results = []

        async def scrape_one(url: str):
            async with semaphore:
                return await self.scrape({"url": url, "selectors": selectors})

        tasks = [scrape_one(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        return {
            "status": "success",
            "total": len(urls),
            "results": [
                r if not isinstance(r, Exception) else {"status": "error", "error": str(r)}
                for r in results
            ],
        }

    async def _auto_extract(self, page) -> Dict[str, Any]:
        """Auto-extract common page elements."""
        data = {}
        try:
            data["title"] = await page.title()
            data["url"] = page.url

            # Extract meta description
            meta = await page.query_selector('meta[name="description"]')
            if meta:
                data["description"] = await meta.get_attribute("content")

            # Extract all headings
            h_tags = await page.query_selector_all("h1, h2, h3")
            data["headings"] = [await h.inner_text() for h in h_tags[:10]]

            # Extract all links
            links = await page.query_selector_all("a[href]")
            data["links"] = []
            for link in links[:20]:
                href = await link.get_attribute("href")
                text = await link.inner_text()
                if href and text.strip():
                    data["links"].append({"text": text.strip(), "href": href})

            # Extract images
            images = await page.query_selector_all("img[src]")
            data["images"] = [
                await img.get_attribute("src") for img in images[:10]
            ]
        except Exception as e:
            logger.debug(f"Auto-extract partial error: {e}")

        return data

    async def _llm_extract(
        self, page_text: str, schema: Dict, url: str
    ) -> Dict[str, Any]:
        """Use LLM to extract structured data from page text."""
        try:
            import anthropic
            from app.core.config import settings

            if not settings.ANTHROPIC_API_KEY:
                return {}

            prompt = f"""Extract the following data from this webpage content.
URL: {url}
Schema: {schema}

Page content (first 3000 chars):
{page_text[:3000]}

Return ONLY valid JSON matching the schema. No explanation."""

            client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
            message = await client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}],
            )
            import json
            raw = message.content[0].text
            raw = raw.replace("```json", "").replace("```", "").strip()
            return json.loads(raw)
        except Exception as e:
            logger.debug(f"LLM extraction failed: {e}")
            return {}

    def _get_browser_context(self, browser_type: str = "chromium"):
        """Context manager for browser lifecycle."""
        return _BrowserContextManager(browser_type, self.DEFAULT_VIEWPORT)


class _BrowserContextManager:
    def __init__(self, browser_type: str, viewport: Dict):
        self.browser_type = browser_type
        self.viewport = viewport
        self._playwright = None
        self._browser = None

    async def __aenter__(self):
        try:
            from playwright.async_api import async_playwright
            self._playwright = await async_playwright().start()
            launcher = getattr(self._playwright, self.browser_type)
            self._browser = await launcher.launch(
                headless=True,
                args=["--no-sandbox", "--disable-setuid-sandbox"],
            )
            context = await self._browser.new_context(
                viewport=self.viewport,
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            )
            page = await context.new_page()
            return self._browser, context, page
        except ImportError:
            raise RuntimeError(
                "Playwright not installed. Run: pip install playwright && playwright install chromium"
            )

    async def __aexit__(self, *args):
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()


class Agent:
    def __init__(self):
        self._agent = BrowserAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
