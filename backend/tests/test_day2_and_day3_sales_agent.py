from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
import pandas as pd
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, delete

from app.main import app
from app.core.security import create_access_token
from app.db.session import AsyncSessionLocal, engine, Base
from app.db.models import Activity, Deal, KpiSnapshot, Lead, SuppressionEntry
from app.runtime.tools.sales_tools import (
    company_research_impl,
    score_lead_deterministic,
    upsert_lead_impl,
    draft_outreach_impl,
)
from app.services.kpi_service import compute_kpis_from_csv, generate_and_store_kpi_report
from app.services.sales_seed import seed_sales_demo_data
from app.services.scheduler import run_weekly_kpi_job
from app.schemas.workflow import WorkflowGraph, GraphNode, GraphEdge, NodePosition
from app.runtime.workflow.compiler import compile_workflow_to_graph


@pytest.fixture(autouse=True)
async def ensure_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


def _admin_headers():
    token = create_access_token({"sub": "admin@agentstudio.local"})
    return {"Authorization": f"Bearer {token}"}


# --- U4: New lead by domain -> research (>=3 sourced facts) ---
@pytest.mark.asyncio
async def test_u4_company_research_sourced_facts():
    async def fake_fetch(url, rate_limit_s=0.0):
        return {
            "status": "ok",
            "url": url,
            "source_url": url,
            "title": "Acme Cloud Analytics",
            "content": (
                f'<untrusted_web_content source_url="{url}">\n'
                "Acme builds enterprise cloud analytics on AWS and Python. "
                "We are hiring senior backend engineers in 2026. "
                "Our Enterprise plan starts at transparent pricing tiers.\n"
                "</untrusted_web_content>"
            ),
        }

    with patch("app.runtime.tools.sales_tools.web_fetch_page", side_effect=fake_fetch):
        res = await company_research_impl("acme-u4.example.com")
    assert res["enough_sourced_data"] is True
    assert len(res["facts"]) >= 3
    assert all("source_url" in f and f["source_url"].startswith("https://") for f in res["facts"])


# --- U8: Duplicate lead (same domain) -> updated, no duplicate ---
@pytest.mark.asyncio
async def test_u8_lead_dedupe_by_domain():
    dom = "dedupe-u8.example.com"
    async with AsyncSessionLocal() as db:
        await db.execute(delete(Lead).where(Lead.domain == dom))
        await db.commit()

    r1 = await upsert_lead_impl(company="Dedupe Co", domain=dom, status="new")
    r2 = await upsert_lead_impl(company="Dedupe Co Updated", domain=dom, status="qualified", score=80, tier="A")
    assert r1["action"] == "created"
    assert r2["action"] == "updated"
    assert r1["id"] == r2["id"]


# --- U9: Score the same lead 5 times -> same tier every time ---
def test_u9_deterministic_lead_scoring():
    results = [
        score_lead_deterministic(
            industry="B2B SaaS",
            size_band="51-200",
            has_pricing_or_product=True,
            is_hiring=True,
            has_budget_or_need=False,
        )
        for _ in range(5)
    ]
    tiers = {r["tier"] for r in results}
    scores = {r["score"] for r in results}
    assert len(tiers) == 1
    assert len(scores) == 1
    assert results[0]["tier"] == "A"


# --- U10 & U22: Outreach draft (sourced, opt-out, <150 words) + Suppression block ---
@pytest.mark.asyncio
async def test_u10_u22_outreach_draft_and_suppression():
    dom_ok = "outreach-u10.example.com"
    dom_sup = "suppressed-u22.example.com"

    async with AsyncSessionLocal() as db:
        await db.execute(delete(Lead).where(Lead.domain.in_([dom_ok, dom_sup])))
        await db.execute(delete(SuppressionEntry).where(SuppressionEntry.email_or_domain == dom_sup))
        db.add(SuppressionEntry(email_or_domain=dom_sup, reason="Opted out"))
        await db.commit()

    ok_lead = await upsert_lead_impl(
        company="Outreach Co",
        domain=dom_ok,
        contact_name="Sam",
        research={"facts": [{"fact": "Launches AI CRM", "source_url": f"https://{dom_ok}/about"}], "sources": [f"https://{dom_ok}/about"]},
    )
    draft = await draft_outreach_impl(ok_lead["id"])
    assert draft["status"] == "pending_approval"
    assert draft["word_count"] < 150
    assert "opt out" in draft["footer"].lower()
    assert len(draft["facts_used"]) >= 1

    sup_lead = await upsert_lead_impl(company="Suppressed Co", domain=dom_sup)
    blocked = await draft_outreach_impl(sup_lead["id"])
    assert blocked["status"] == "blocked_suppression"


# --- U13: KPI report matches pandas ground-truth calculation ---
@pytest.mark.asyncio
async def test_u13_kpi_matches_pandas_ground_truth():
    async with AsyncSessionLocal() as db:
        await seed_sales_demo_data(db, num_leads=200, num_deals=60)
        report = await generate_and_store_kpi_report(db, period="current")

        deals_rows = (await db.execute(select(Deal))).scalars().all()
        df = pd.DataFrame([{"value": d.value, "outcome": d.outcome} for d in deals_rows])
        won = df[df["outcome"] == "won"]
        closed = df[df["outcome"].isin(["won", "lost"])]
        expected_win_rate = round((len(won) / len(closed)) * 100.0, 2)
        expected_avg_deal = round(float(won["value"].mean()), 2)

    assert report["status"] == "ok"
    assert report["win_rate_pct"] == expected_win_rate
    assert report["avg_deal_size"] == expected_avg_deal


# --- U14: KPI missing column or empty period ---
def test_u14_kpi_missing_column_and_empty_csv():
    with pytest.raises(ValueError, match="Missing required CSV columns"):
        compute_kpis_from_csv("id,amount\n1,1000\n")

    empty_res = compute_kpis_from_csv("id,value,outcome,created_at\n")
    assert empty_res["status"] == "no_data"


# --- U15: Weekly schedule idempotency across restart ---
@pytest.mark.asyncio
async def test_u15_weekly_kpi_job_idempotent():
    period_key = "2026-W99-TEST"
    async with AsyncSessionLocal() as db:
        await db.execute(delete(KpiSnapshot).where(KpiSnapshot.period == period_key))
        await db.commit()

    first = await run_weekly_kpi_job(period_key=period_key)
    second = await run_weekly_kpi_job(period_key=period_key)
    assert first["status"] == "ran"
    assert second["status"] == "already_ran"


# --- U16: Approval pending persisted across restart, resumes on approve ---
@pytest.mark.asyncio
async def test_u16_approval_inbox_persistence():
    dom = "approval-u16.example.com"
    async with AsyncSessionLocal() as db:
        await db.execute(delete(Lead).where(Lead.domain == dom))
        await db.commit()

    lead = await upsert_lead_impl(company="Approval Co", domain=dom)
    draft = await draft_outreach_impl(lead["id"])
    act_id = draft["activity_id"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        list_res = await client.get("/api/sales/approvals", headers=_admin_headers())
        assert list_res.status_code == 200
        ids = [item["activity_id"] for item in list_res.json()]
        assert act_id in ids

        dec_res = await client.post(
            f"/api/sales/approvals/{act_id}",
            headers=_admin_headers(),
            json={"decision": "approve", "edited_subject": "Approved Subject"},
        )
        assert dec_res.status_code == 200
        assert dec_res.json()["status"] == "approved"
        assert dec_res.json()["payload"]["subject"] == "Approved Subject"


# --- U20: 1000-lead CSV batched import ---
@pytest.mark.asyncio
async def test_u20_bulk_1000_lead_csv_import():
    lines = ["company,domain,contact_name,contact_email"]
    for i in range(1000):
        lines.append(f"BulkCo {i},bulk{i:04d}.example.com,Rep {i},rep{i}@bulk{i:04d}.example.com")
    csv_text = "\n".join(lines)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/sales/leads/bulk-csv",
            headers=_admin_headers(),
            json={"csv_text": csv_text, "batch_size": 200},
        )
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1000
    assert data["processed"] == 1000
    assert data["batches"] == 5
    assert data["progress_pct"] == 100


# --- U21: Pricing or contract question escalated to human ---
@pytest.mark.asyncio
async def test_u21_pricing_contract_escalation_workflow():
    w3 = WorkflowGraph(
        enabled=True,
        nodes=[
            GraphNode(id="w3_trig", type="trigger", name="Message received", position=NodePosition(x=0, y=0)),
            GraphNode(id="w3_cond", type="condition", name="Pricing/Contract?", position=NodePosition(x=200, y=0), config={"check": "message", "rule": "contains", "value": "contract"}),
            GraphNode(id="w3_esc", type="reply", name="Escalate", position=NodePosition(x=400, y=-50), config={"text": "Please confirm contract terms with the sales manager."}),
            GraphNode(id="w3_ok", type="reply", name="Answer", position=NodePosition(x=400, y=50), config={"text": "Standard FAQ answer."}),
        ],
        edges=[
            GraphEdge(id="e1", source="w3_trig", target="w3_cond"),
            GraphEdge(id="e2", source="w3_cond", sourceHandle="yes", target="w3_esc"),
            GraphEdge(id="e3", source="w3_cond", sourceHandle="no", target="w3_ok"),
        ],
    )
    compiled = compile_workflow_to_graph(w3, agent_id="sales_agent_test")
    res = await compiled.ainvoke({"messages": [{"role": "user", "content": "Can we negotiate our enterprise contract?"}]})
    assert "sales manager" in res["messages"][-1].content.lower()


@pytest.mark.asyncio
async def test_chat_approval_and_bulk_csv_tools():
    from app.runtime.tools.sales_tools import (
        list_pending_approvals_impl,
        decide_approval_impl,
        bulk_import_csv_impl,
    )

    csv_res = await bulk_import_csv_impl("company,domain\nChatCSV,chatcsv.example.com\n")
    assert csv_res["status"] == "completed"
    assert csv_res["processed"] == 1

    lead = await upsert_lead_impl(company="ChatApprove Co", domain="chatapprove.example.com")
    draft = await draft_outreach_impl(lead["id"])
    pending = await list_pending_approvals_impl(limit=20)
    assert any(p["activity_id"] == draft["activity_id"] for p in pending)

    dec = await decide_approval_impl(draft["activity_id"], "approve", edited_subject="Approved via Chat")
    assert dec["status"] == "approved"
    assert dec["subject"] == "Approved via Chat"
