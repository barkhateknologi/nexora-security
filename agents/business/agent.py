"""
NEXORA — Business Agent
Analytics, CRM, revenue tracking, forecasting, reporting.
Created by: Iwa Permana | Trustora Digital
"""
import logging
from typing import Dict, Any, List
from datetime import datetime, timedelta

logger = logging.getLogger("nexora.agent.business")


class BusinessAgent:
    """
    Business Agent — autonomous business intelligence.

    Capabilities:
    - Revenue and KPI analytics
    - Customer/CRM management
    - Sales forecasting (AI-powered)
    - Automated report generation
    - Market analysis
    - Financial modeling
    - Competitor pricing analysis
    - Executive dashboard data
    """

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        actions = {
            "analyze_data":    self.analyze_data,
            "generate_report": self.generate_report,
            "crm":             self.crm_operations,
            "forecast":        self.sales_forecast,
            "dashboard":       self.executive_dashboard,
            "market_analysis": self.market_analysis,
            "kpi_tracker":     self.kpi_tracker,
            "financial_model": self.financial_model,
        }
        handler = actions.get(action, self.analyze_data)
        return await handler(payload)

    async def analyze_data(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze business data and extract insights."""
        data = payload.get("data", {})
        analysis_type = payload.get("type", "general")

        prompt = f"""Analyze this business data and provide key insights:
Data: {str(data)[:2000]}
Analysis type: {analysis_type}

Provide:
1. Key findings (3-5 points)
2. Trends identified
3. Recommendations
4. Risk factors

Respond as JSON."""

        result = await self._call_llm(prompt)
        parsed = self._parse_json_safe(result, {})

        return {"status": "success", "analysis_type": analysis_type, "insights": parsed}

    async def generate_report(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a business report."""
        report_type = payload.get("type", "weekly")
        period = payload.get("period", "last_7_days")
        metrics = payload.get("metrics", {})

        prompt = f"""Generate a professional {report_type} business report for period: {period}.

Metrics available: {metrics}

Include:
- Executive Summary
- Key Metrics
- Performance vs Targets
- Highlights and Lowlights
- Action Items

Format as structured JSON."""

        report = await self._call_llm(prompt)
        parsed = self._parse_json_safe(report, {})

        return {
            "status": "success",
            "report_type": report_type,
            "period": period,
            "report": parsed,
            "generated_at": datetime.utcnow().isoformat(),
        }

    async def crm_operations(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """CRM operations: leads, contacts, deals."""
        operation = payload.get("operation", "list_leads")
        data = payload.get("data", {})

        # Simulated CRM operations
        if operation == "list_leads":
            return {
                "status": "success",
                "leads": [
                    {"id": 1, "name": "PT Maju Bersama", "stage": "qualified", "value": 25000},
                    {"id": 2, "name": "CV Digital Nusantara", "stage": "proposal", "value": 12000},
                ],
                "total": 2,
            }
        elif operation == "add_contact":
            return {"status": "success", "message": "Contact added", "data": data}
        elif operation == "update_deal":
            return {"status": "success", "message": "Deal updated", "data": data}

        return {"status": "success", "operation": operation}

    async def sales_forecast(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """AI-powered sales forecasting."""
        historical_data = payload.get("historical", [])
        forecast_months = int(payload.get("months", 3))
        model = payload.get("model", "linear")

        prompt = f"""Based on historical sales data, forecast the next {forecast_months} months.
Historical: {historical_data}
Model: {model}

Provide monthly forecasts with confidence intervals as JSON:
{{"forecasts": [{{"month": "...", "forecast": 0, "low": 0, "high": 0, "confidence": 0.0}}],
  "trend": "...", "growth_rate": 0.0}}"""

        result = await self._call_llm(prompt)
        parsed = self._parse_json_safe(result, {"forecasts": []})

        return {
            "status": "success",
            "forecast_months": forecast_months,
            "model": model,
            **parsed,
        }

    async def executive_dashboard(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate data for executive dashboard."""
        period = payload.get("period", "this_month")

        # Simulated KPIs
        return {
            "status": "success",
            "period": period,
            "kpis": {
                "revenue": {"value": 125000, "currency": "USD", "change": "+12.5%"},
                "mrr":     {"value": 42000,  "currency": "USD", "change": "+8.3%"},
                "churn":   {"value": 2.1,    "unit": "%",       "change": "-0.3%"},
                "nps":     {"value": 67,     "unit": "score",   "change": "+5"},
                "cac":     {"value": 185,    "currency": "USD", "change": "-15.2%"},
                "ltv":     {"value": 2400,   "currency": "USD", "change": "+20%"},
            },
            "top_products": [],
            "recent_deals": [],
            "generated_at": datetime.utcnow().isoformat(),
        }

    async def market_analysis(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """AI-powered market and competitor analysis."""
        industry = payload.get("industry", "")
        region = payload.get("region", "Indonesia")

        prompt = f"""Provide a market analysis for the {industry} industry in {region}.

Include:
- Market size estimate
- Key trends (2024-2025)
- Top 5 competitors
- Opportunities
- Threats

Respond as JSON."""

        result = await self._call_llm(prompt)
        parsed = self._parse_json_safe(result, {})

        return {"status": "success", "industry": industry, "region": region, "analysis": parsed}

    async def kpi_tracker(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Track and analyze KPIs."""
        kpis = payload.get("kpis", [])
        period = payload.get("period", "monthly")

        results = {}
        for kpi in kpis:
            name = kpi.get("name", "")
            target = kpi.get("target", 0)
            actual = kpi.get("actual", 0)
            achievement = (actual / target * 100) if target > 0 else 0
            results[name] = {
                "target": target,
                "actual": actual,
                "achievement_percent": round(achievement, 1),
                "status": "on_track" if achievement >= 90 else "at_risk" if achievement >= 70 else "off_track",
            }

        return {"status": "success", "period": period, "kpis": results}

    async def financial_model(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Generate financial projections."""
        revenue = float(payload.get("current_revenue", 0))
        growth_rate = float(payload.get("growth_rate", 0.15))
        years = int(payload.get("years", 3))
        costs = float(payload.get("current_costs", 0))

        projections = []
        for year in range(1, years + 1):
            proj_revenue = revenue * ((1 + growth_rate) ** year)
            proj_costs = costs * ((1 + growth_rate * 0.7) ** year)  # Costs grow slower
            projections.append({
                "year": year,
                "revenue": round(proj_revenue, 2),
                "costs": round(proj_costs, 2),
                "profit": round(proj_revenue - proj_costs, 2),
                "margin_percent": round((proj_revenue - proj_costs) / proj_revenue * 100, 1) if proj_revenue > 0 else 0,
            })

        return {
            "status": "success",
            "projections": projections,
            "assumptions": {
                "revenue_growth_rate": f"{growth_rate * 100}%/year",
                "cost_growth_rate": f"{growth_rate * 0.7 * 100:.1f}%/year",
            },
        }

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
        return "{}"

    def _parse_json_safe(self, raw: str, default: Any) -> Any:
        import json
        try:
            return json.loads(raw.replace("```json","").replace("```","").strip())
        except Exception:
            return default


class Agent:
    def __init__(self):
        self._agent = BusinessAgent()

    async def execute(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return await self._agent.execute(action, payload)
