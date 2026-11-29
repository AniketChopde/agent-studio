import random
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Lead, Activity, Deal, SuppressionEntry, Target

INDUSTRIES = ["B2B SaaS", "FinTech", "HealthTech", "Cloud Infrastructure", "DevTools", "Logistics"]
SOURCES = ["inbound_form", "web_chat", "csv_import", "referral"]


async def seed_sales_demo_data(db: AsyncSession, num_leads: int = 200, num_deals: int = 60) -> dict:
    """Idempotently seed ~200 leads, ~60 deals, activities, suppression list, and revenue target."""
    existing_count = await db.scalar(select(func.count(Lead.id)))
    if existing_count and existing_count >= num_leads:
        return {"seeded": False, "leads": existing_count}

    rng = random.Random(42)
    now = datetime.now(timezone.utc)
    created_leads = []

    for i in range(1, num_leads + 1):
        domain = f"company{i:03d}.example.com"
        exists = await db.scalar(select(Lead).where(Lead.domain == domain))
        if exists:
            created_leads.append(exists)
            continue

        created_at = now - timedelta(days=rng.randint(1, 90), hours=rng.randint(0, 23))
        score = rng.randint(25, 95)
        tier = "A" if score >= 75 else ("B" if score >= 50 else "C")
        status = "qualified" if tier in ("A", "B") else "nurture"
        industry = INDUSTRIES[i % len(INDUSTRIES)]

        lead = Lead(
            company=f"Company {i:03d} Inc.",
            domain=domain,
            contact_name=f"Alex Mercer {i}",
            contact_email=f"alex{i}@{domain}",
            source=SOURCES[i % len(SOURCES)],
            status=status,
            score=score,
            tier=tier,
            research={
                "name": f"Company {i:03d} Inc.",
                "industry": industry,
                "size_band": rng.choice(["11-50", "51-200", "201-500"]),
                "products": [f"{industry} Platform"],
                "sources": [f"https://{domain}/about"],
            },
            created_at=created_at,
            updated_at=created_at,
        )
        db.add(lead)
        created_leads.append(lead)

    await db.flush()

    # Seed initial first-touch activities for response time KPI
    for idx, lead in enumerate(created_leads[:120]):
        first_touch = lead.created_at + timedelta(minutes=rng.randint(5, 180))
        act = Activity(
            lead_id=lead.id,
            type="draft" if idx < 5 else "sent",
            status="pending" if idx < 5 else "done",
            payload={
                "subject": f"Quick question for {lead.company}",
                "body": f"Hi {lead.contact_name}, noticed {lead.company} is scaling in {lead.research.get('industry')}.",
                "footer": "Reply STOP to opt out. Sent by Agent Studio Sales Demo.",
            },
            created_at=first_touch,
        )
        db.add(act)

    # Seed ~60 deals across won, lost, open
    for j in range(num_deals):
        lead = created_leads[j % len(created_leads)]
        deal_created = lead.created_at + timedelta(days=rng.randint(1, 5))
        outcome = rng.choices(["won", "lost", "open"], weights=[0.30, 0.30, 0.40])[0]
        closed_at = (
            deal_created + timedelta(days=rng.randint(12, 65))
            if outcome in ("won", "lost")
            else None
        )
        deal = Deal(
            lead_id=lead.id,
            value=float(rng.choice([8000, 12000, 18000, 25000, 40000])),
            stage="closed_won" if outcome == "won" else ("closed_lost" if outcome == "lost" else rng.choice(["discovery", "proposal", "negotiation"])),
            created_at=deal_created,
            closed_at=closed_at,
            outcome=outcome,
        )
        db.add(deal)

    # Seed suppression list & target
    for entry, reason in [
        ("optedout@blocked.example.com", "Unsubscribed"),
        ("donotcontact.example.com", "Domain suppression"),
    ]:
        if not await db.scalar(select(SuppressionEntry).where(SuppressionEntry.email_or_domain == entry)):
            db.add(SuppressionEntry(email_or_domain=entry, reason=reason))

    if not await db.scalar(select(Target).where(Target.period == "current")):
        db.add(Target(period="current", revenue_target=250000.0))

    await db.commit()
    return {"seeded": True, "leads": len(created_leads), "deals": num_deals}
