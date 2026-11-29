import logging
from datetime import datetime, timedelta, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select, func

from app.db.session import AsyncSessionLocal
from app.db.models import Activity, KpiSnapshot, Lead
from app.services.kpi_service import generate_and_store_kpi_report

logger = logging.getLogger("agent_studio.scheduler")

_scheduler: AsyncIOScheduler | None = None


def current_week_period_key() -> str:
    now = datetime.now(timezone.utc)
    iso = now.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


async def run_weekly_kpi_job(period_key: str | None = None) -> dict:
    """Idempotent weekly KPI job keyed by ISO week (safe across restarts)."""
    key = period_key or current_week_period_key()
    async with AsyncSessionLocal() as db:
        existing = await db.scalar(select(KpiSnapshot).where(KpiSnapshot.period == key))
        if existing:
            return {"status": "already_ran", "period": key, "metrics": existing.metrics}
        metrics = await generate_and_store_kpi_report(db, period=key)
        return {"status": "ran", "period": key, "metrics": metrics}


async def run_daily_stale_leads_job(stale_days: int = 7) -> dict:
    """Create follow-up tasks for qualified leads with no activity in the last N days."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=stale_days)
    created = 0
    async with AsyncSessionLocal() as db:
        leads = (await db.execute(select(Lead).where(Lead.status == "qualified"))).scalars().all()
        for lead in leads:
            latest_act = await db.scalar(
                select(func.max(Activity.created_at)).where(Activity.lead_id == lead.id)
            )
            if latest_act is None or latest_act < cutoff:
                existing_task = await db.scalar(
                    select(Activity).where(
                        Activity.lead_id == lead.id,
                        Activity.type == "task",
                        Activity.status == "pending",
                    )
                )
                if not existing_task:
                    db.add(
                        Activity(
                            lead_id=lead.id,
                            type="task",
                            status="pending",
                            payload={
                                "note": f"Follow up with stale lead {lead.company} ({lead.domain}) - no activity for {stale_days}+ days.",
                                "due": (datetime.now(timezone.utc) + timedelta(days=1)).date().isoformat(),
                            },
                        )
                    )
                    created += 1
        await db.commit()
    return {"status": "ok", "tasks_created": created}


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(run_weekly_kpi_job, "cron", day_of_week="mon", hour=9, minute=0, id="weekly_kpi", replace_existing=True)
    _scheduler.add_job(run_daily_stale_leads_job, "cron", hour=9, minute=5, id="daily_stale_leads", replace_existing=True)
    _scheduler.start()
    logger.info("APScheduler started (weekly_kpi, daily_stale_leads).")


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("APScheduler stopped.")


def get_scheduler_status() -> str:
    if _scheduler is not None and _scheduler.running:
        return "running"
    return "stopped"
