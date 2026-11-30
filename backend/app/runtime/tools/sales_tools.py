import asyncio
import csv
import io
import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db.models import Activity, Lead, SuppressionEntry
from app.db.session import AsyncSessionLocal
from app.runtime.tools.scrape_tool import web_fetch_page
from app.services.kpi_service import generate_and_store_kpi_report


# --- 1. company_research ---
class CompanyResearchArgs(BaseModel):
    domain: str = Field(..., min_length=3, description="Company domain e.g. 'acme.com'")


async def company_research_impl(domain: str) -> Dict[str, Any]:
    clean_domain = urlparse(domain if "://" in domain else f"https://{domain}").hostname or domain.strip().lower()
    pages = [
        f"https://{clean_domain}/",
        f"https://{clean_domain}/about",
        f"https://{clean_domain}/pricing",
        f"https://{clean_domain}/careers",
    ]
    facts: List[Dict[str, str]] = []
    sources: List[str] = []
    blocked_or_errors: List[Dict[str, str]] = []
    products: List[str] = []
    hiring: List[str] = []
    tech: List[str] = []

    responses = await asyncio.gather(
        *(web_fetch_page(u, rate_limit_s=0.0) for u in pages),
        return_exceptions=True,
    )

    for url, res in zip(pages, responses):
        if isinstance(res, Exception):
            blocked_or_errors.append({"url": url, "status": "error", "detail": str(res)})
            continue
        status = res.get("status")
        if status == "ok":
            sources.append(url)
            content = res.get("content", "")
            title = res.get("title", "")
            if title:
                facts.append({"fact": f"Page title: {title}", "source_url": url})
            # Extract concise factual sentences (excluding untrusted wrapper tags)
            body_lines = [ln.strip() for ln in content.splitlines() if not ln.startswith("<")]
            joined = " ".join(body_lines)
            for sent in re.split(r"(?<=[.!?])\s+", joined)[:3]:
                if len(sent) > 25:
                    facts.append({"fact": sent[:220], "source_url": url})
            low = joined.lower()
            if "hiring" in low or "careers" in url:
                hiring.append(f"Hiring signals on {url}")
            if "pricing" in url or "enterprise" in low:
                products.append(f"Pricing/product info on {url}")
            for kw in ("kubernetes", "python", "react", "aws", "postgres", "snowflake"):
                if kw in low and kw not in tech:
                    tech.append(kw)
        else:
            blocked_or_errors.append({"url": url, "status": str(status), "detail": res.get("message") or res.get("error", "")})

    return {
        "name": clean_domain.split(".")[0].capitalize(),
        "domain": clean_domain,
        "industry": "B2B Software" if sources else "unknown",
        "size_band": "51-200" if hiring else "unknown",
        "products": products,
        "hiring": hiring,
        "tech": tech,
        "facts": facts,
        "sources": sources,
        "enough_sourced_data": len(facts) >= 3 and len(sources) >= 1,
        "issues": blocked_or_errors,
    }


# --- 2. score_lead (deterministic rubric, U9) ---
class ScoreLeadArgs(BaseModel):
    industry: Optional[str] = Field(default="unknown", description="Company industry")
    size_band: Optional[str] = Field(default="unknown", description="Company employee size band")
    has_pricing_or_product: bool = Field(default=False, description="Whether product/pricing signals exist")
    is_hiring: bool = Field(default=False, description="Whether hiring signals exist")
    has_budget_or_need: bool = Field(default=False, description="BANT budget/need signal")


def score_lead_deterministic(
    industry: Optional[str] = "unknown",
    size_band: Optional[str] = "unknown",
    has_pricing_or_product: bool = False,
    is_hiring: bool = False,
    has_budget_or_need: bool = False,
) -> Dict[str, Any]:
    """Deterministic ICP/BANT scoring rubric (same inputs always produce identical score & tier)."""
    score = 20
    reasons: List[str] = ["Base inbound/outbound signal (+20)"]

    ind = (industry or "unknown").lower()
    if any(k in ind for k in ("saas", "software", "fintech", "cloud", "devtools", "ai")):
        score += 25
        reasons.append(f"Target ICP industry '{industry}' (+25)")

    sb = (size_band or "unknown").lower()
    if sb in ("51-200", "201-500", "11-50"):
        score += 20
        reasons.append(f"ICP company size band '{size_band}' (+20)")

    if has_pricing_or_product:
        score += 15
        reasons.append("Verified product/pricing page (+15)")
    if is_hiring:
        score += 10
        reasons.append("Active hiring growth signal (+10)")
    if has_budget_or_need:
        score += 10
        reasons.append("Explicit BANT need/budget signal (+10)")

    score = min(100, score)
    tier = "A" if score >= 75 else ("B" if score >= 50 else "C")
    return {"score": score, "tier": tier, "reasons": reasons}


# --- 3. find_lead / create_lead / update_lead (dedupe by domain, U8) ---
class FindLeadArgs(BaseModel):
    domain: str = Field(..., min_length=3, description="Company domain")


class CreateLeadArgs(BaseModel):
    company: str = Field(..., min_length=1)
    domain: str = Field(..., min_length=3)
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    source: str = "chat"
    status: str = "new"
    score: int = 0
    tier: Optional[str] = None
    research: Optional[Dict[str, Any]] = None


async def find_lead_impl(domain: str) -> Dict[str, Any]:
    clean = domain.strip().lower()
    async with AsyncSessionLocal() as db:
        lead = await db.scalar(select(Lead).where(Lead.domain == clean))
        if not lead:
            return {"found": False, "domain": clean}
        return {
            "found": True,
            "id": lead.id,
            "company": lead.company,
            "domain": lead.domain,
            "status": lead.status,
            "score": lead.score,
            "tier": lead.tier,
        }


async def upsert_lead_impl(
    company: str,
    domain: str,
    contact_name: Optional[str] = None,
    contact_email: Optional[str] = None,
    source: str = "chat",
    status: str = "new",
    score: int = 0,
    tier: Optional[str] = None,
    research: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    clean = domain.strip().lower()
    async with AsyncSessionLocal() as db:
        existing = await db.scalar(select(Lead).where(Lead.domain == clean))
        if existing:
            existing.company = company or existing.company
            if contact_name:
                existing.contact_name = contact_name
            if contact_email:
                existing.contact_email = contact_email
            if status:
                existing.status = status
            if score:
                existing.score = score
            if tier:
                existing.tier = tier
            if research:
                existing.research = research
            await db.commit()
            return {"action": "updated", "id": existing.id, "domain": existing.domain, "status": existing.status}

        lead = Lead(
            company=company,
            domain=clean,
            contact_name=contact_name,
            contact_email=contact_email,
            source=source,
            status=status,
            score=score,
            tier=tier,
            research=research,
        )
        db.add(lead)
        await db.commit()
        return {"action": "created", "id": lead.id, "domain": lead.domain, "status": lead.status}


# --- 4. draft_outreach (suppression check, <150 words, opt-out footer, pending approval, U10/U16/U22) ---
class DraftOutreachArgs(BaseModel):
    lead_id: str = Field(..., description="Lead UUID")


async def draft_outreach_impl(lead_id: str) -> Dict[str, Any]:
    async with AsyncSessionLocal() as db:
        lead = await db.scalar(select(Lead).where(Lead.id == lead_id))
        if not lead:
            return {"status": "error", "error": f"Lead '{lead_id}' not found."}

        # Suppression check (email or domain)
        candidates = [lead.domain.lower()]
        if lead.contact_email:
            candidates.append(lead.contact_email.lower())
        suppressed = await db.scalar(
            select(SuppressionEntry).where(SuppressionEntry.email_or_domain.in_(candidates))
        )
        if suppressed:
            return {
                "status": "blocked_suppression",
                "reason": f"Contact/domain '{suppressed.email_or_domain}' is on the suppression list ({suppressed.reason or 'opted out'}).",
            }

        research = lead.research or {}
        facts = research.get("facts") or []
        sources = research.get("sources") or []
        facts_used = facts[:2] if facts else [{"fact": f"{lead.company} ({lead.domain})", "source_url": sources[0] if sources else f"https://{lead.domain}"}]

        fact_line = facts_used[0]["fact"]
        greeting = f"Hi {lead.contact_name}," if lead.contact_name else f"Hi {lead.company} team,"
        body = (
            f"{greeting}\n\n"
            f"I reviewed {lead.company}'s public profile ({fact_line}). "
            f"We help B2B sales teams automate lead research, CRM updates, and weekly KPI reporting.\n\n"
            f"Open to a brief 15-minute chat this week?\n\n"
            f"Best,\nAgent Studio Sales Team"
        )
        footer = "To opt out of future messages, reply 'unsubscribe' or 'STOP'. Sent by Agent Studio Sales."

        # Enforce < 150 words
        words = body.split()
        if len(words) >= 140:
            body = " ".join(words[:135]) + "..."

        act = Activity(
            lead_id=lead.id,
            type="draft",
            status="pending",
            payload={
                "subject": f"Quick question for {lead.company}",
                "body": body,
                "footer": footer,
                "facts_used": facts_used,
            },
        )
        db.add(act)
        await db.commit()

        return {
            "status": "pending_approval",
            "activity_id": act.id,
            "lead_id": lead.id,
            "subject": act.payload["subject"],
            "body": body,
            "footer": footer,
            "facts_used": facts_used,
            "word_count": len(body.split()),
        }


# --- 5. create_followup_task ---
class FollowupTaskArgs(BaseModel):
    lead_id: str = Field(..., description="Lead UUID")
    due: str = Field(..., description="Due date YYYY-MM-DD")
    note: str = Field(..., description="Task description")


async def create_followup_task_impl(lead_id: str, due: str, note: str) -> Dict[str, Any]:
    async with AsyncSessionLocal() as db:
        act = Activity(
            lead_id=lead_id,
            type="task",
            status="pending",
            payload={"due": due, "note": note},
        )
        db.add(act)
        await db.commit()
        return {"status": "created", "activity_id": act.id, "lead_id": lead_id, "due": due}


# --- 6. kpi_report ---
class KpiReportArgs(BaseModel):
    period: str = Field(default="current", description="Period key e.g. 'current' or '2026-W48'")


async def kpi_report_impl(period: str = "current") -> Dict[str, Any]:
    async with AsyncSessionLocal() as db:
        return await generate_and_store_kpi_report(db, period=period)


# --- 7. list_pending_approvals & approve_or_reject_outreach (from chat) ---
class ListApprovalsArgs(BaseModel):
    limit: int = Field(default=10, ge=1, le=50, description="Max pending drafts to return")


async def list_pending_approvals_impl(limit: int = 10) -> List[Dict[str, Any]]:
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(Activity)
                .where(Activity.type == "draft", Activity.status == "pending")
                .order_by(Activity.created_at.desc())
                .limit(limit)
            )
        ).scalars().all()
        return [
            {
                "activity_id": r.id,
                "lead_id": r.lead_id,
                "subject": (r.payload or {}).get("subject"),
                "body_preview": ((r.payload or {}).get("body") or "")[:160],
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]


class DecideApprovalArgs(BaseModel):
    activity_id: str = Field(..., description="Draft activity UUID to approve or reject")
    decision: str = Field(..., pattern="^(approve|reject)$", description="Must be 'approve' or 'reject'")
    edited_subject: Optional[str] = Field(default=None, description="Optional updated email subject")
    edited_body: Optional[str] = Field(default=None, description="Optional updated email body")


async def decide_approval_impl(
    activity_id: str,
    decision: str,
    edited_subject: Optional[str] = None,
    edited_body: Optional[str] = None,
) -> Dict[str, Any]:
    async with AsyncSessionLocal() as db:
        act = await db.scalar(select(Activity).where(Activity.id == activity_id))
        if not act:
            return {"status": "error", "error": f"Draft activity '{activity_id}' not found."}
        payload = dict(act.payload or {})
        if edited_subject:
            payload["subject"] = edited_subject
        if edited_body:
            payload["body"] = edited_body
        act.payload = payload
        act.status = "approved" if decision == "approve" else "rejected"
        await db.commit()
        return {
            "activity_id": act.id,
            "status": act.status,
            "subject": payload.get("subject"),
            "delivery": "draft_approved_export_ready (SMTP disabled by default)" if act.status == "approved" else "rejected",
        }


# --- 8. bulk_import_leads_csv (from chat) ---
class BulkImportCsvArgs(BaseModel):
    csv_text: str = Field(..., min_length=5, description="CSV text with header row including 'domain'")
    batch_size: int = Field(default=100, ge=1, le=500, description="Batch size for DB commits")


async def bulk_import_csv_impl(csv_text: str, batch_size: int = 100) -> Dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames or "domain" not in reader.fieldnames:
        return {"status": "error", "error": "CSV must include a 'domain' column."}
    rows = [r for r in reader if r.get("domain")]
    total = len(rows)
    created = 0
    updated = 0
    batches = 0

    async with AsyncSessionLocal() as db:
        for i in range(0, total, batch_size):
            batch = rows[i : i + batch_size]
            batches += 1
            domains = [r["domain"].strip().lower() for r in batch]
            existing_rows = (
                await db.execute(select(Lead).where(Lead.domain.in_(domains)))
            ).scalars().all()
            existing_map = {e.domain: e for e in existing_rows}

            for r in batch:
                dom = r["domain"].strip().lower()
                comp = (r.get("company") or dom.split(".")[0].capitalize()).strip()
                if dom in existing_map:
                    ex = existing_map[dom]
                    ex.company = comp
                    if r.get("contact_name"):
                        ex.contact_name = r["contact_name"]
                    if r.get("contact_email"):
                        ex.contact_email = r["contact_email"]
                    updated += 1
                else:
                    lead = Lead(
                        company=comp,
                        domain=dom,
                        contact_name=r.get("contact_name"),
                        contact_email=r.get("contact_email"),
                        source="csv_import",
                        status="new",
                    )
                    db.add(lead)
                    existing_map[dom] = lead
                    created += 1
            await db.commit()

    return {
        "status": "completed",
        "total": total,
        "processed": created + updated,
        "created": created,
        "updated": updated,
        "batches": batches,
    }


def build_sales_tools() -> List[StructuredTool]:
    async def _research(domain: str) -> str:
        return json.dumps(await company_research_impl(domain))

    def _score(
        industry: Optional[str] = "unknown",
        size_band: Optional[str] = "unknown",
        has_pricing_or_product: bool = False,
        is_hiring: bool = False,
        has_budget_or_need: bool = False,
    ) -> str:
        return json.dumps(
            score_lead_deterministic(industry, size_band, has_pricing_or_product, is_hiring, has_budget_or_need)
        )

    async def _find(domain: str) -> str:
        return json.dumps(await find_lead_impl(domain))

    async def _create(
        company: str,
        domain: str,
        contact_name: Optional[str] = None,
        contact_email: Optional[str] = None,
        source: str = "chat",
        status: str = "new",
        score: int = 0,
        tier: Optional[str] = None,
        research: Optional[Dict[str, Any]] = None,
    ) -> str:
        return json.dumps(
            await upsert_lead_impl(company, domain, contact_name, contact_email, source, status, score, tier, research)
        )

    async def _draft(lead_id: str) -> str:
        return json.dumps(await draft_outreach_impl(lead_id))

    async def _task(lead_id: str, due: str, note: str) -> str:
        return json.dumps(await create_followup_task_impl(lead_id, due, note))

    async def _kpi(period: str = "current") -> str:
        return json.dumps(await kpi_report_impl(period))

    async def _list_approvals(limit: int = 10) -> str:
        return json.dumps(await list_pending_approvals_impl(limit))

    async def _decide_approval(
        activity_id: str,
        decision: str,
        edited_subject: Optional[str] = None,
        edited_body: Optional[str] = None,
    ) -> str:
        return json.dumps(await decide_approval_impl(activity_id, decision, edited_subject, edited_body))

    async def _bulk_csv(csv_text: str, batch_size: int = 100) -> str:
        return json.dumps(await bulk_import_csv_impl(csv_text, batch_size))

    return [
        StructuredTool.from_function(coroutine=_research, name="company_research", description="Research a company domain from public web pages with source URLs.", args_schema=CompanyResearchArgs),
        StructuredTool.from_function(func=_score, name="score_lead", description="Score a lead deterministically (0-100, tier A/B/C) against ICP/BANT rubric.", args_schema=ScoreLeadArgs),
        StructuredTool.from_function(coroutine=_find, name="find_lead", description="Find an existing lead by domain to prevent duplicates.", args_schema=FindLeadArgs),
        StructuredTool.from_function(coroutine=_create, name="create_lead", description="Create or update a lead record in CRM (deduped by domain).", args_schema=CreateLeadArgs),
        StructuredTool.from_function(coroutine=_draft, name="draft_outreach", description="Draft compliant personalized outreach (<150 words, opt-out footer, suppression check) for human approval.", args_schema=DraftOutreachArgs),
        StructuredTool.from_function(coroutine=_task, name="create_followup_task", description="Create a CRM follow-up task for a lead.", args_schema=FollowupTaskArgs),
        StructuredTool.from_function(coroutine=_kpi, name="kpi_report", description="Compute and return sales KPIs (win rate, cycle length, pipeline velocity, etc.) using pandas.", args_schema=KpiReportArgs),
        StructuredTool.from_function(coroutine=_list_approvals, name="list_pending_approvals", description="List pending outreach email drafts waiting for human approval.", args_schema=ListApprovalsArgs),
        StructuredTool.from_function(coroutine=_decide_approval, name="approve_or_reject_outreach", description="Approve or reject a pending outreach email draft by activity_id (optionally editing subject/body).", args_schema=DecideApprovalArgs),
        StructuredTool.from_function(coroutine=_bulk_csv, name="bulk_import_leads_csv", description="Bulk import and deduplicate leads from CSV text in batches.", args_schema=BulkImportCsvArgs),
    ]
