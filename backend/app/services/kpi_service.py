import io
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Activity, Deal, KpiSnapshot, Lead, Target

logger = logging.getLogger("agent_studio.kpi")

REQUIRED_LEAD_COLS = {"id", "created_at"}
REQUIRED_DEAL_COLS = {"id", "value", "outcome", "created_at"}


def compute_kpis_from_dataframes(
    leads_df: pd.DataFrame,
    deals_df: pd.DataFrame,
    activities_df: Optional[pd.DataFrame] = None,
    revenue_target: float = 250000.0,
    total_spend: float = 0.0,
) -> Dict[str, Any]:
    """Compute all 8 standard sales KPIs using pandas."""
    missing_leads = REQUIRED_LEAD_COLS - set(leads_df.columns) if not leads_df.empty else set()
    missing_deals = REQUIRED_DEAL_COLS - set(deals_df.columns) if not deals_df.empty else set()
    if missing_leads or missing_deals:
        missing = sorted(missing_leads | missing_deals)
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    if leads_df.empty and deals_df.empty:
        return {"status": "no_data", "message": "No data available for the selected period."}

    total_leads = int(len(leads_df))
    total_deals = int(len(deals_df))

    # 1. Lead response time (minutes)
    avg_response_min: Optional[float] = None
    if activities_df is not None and not activities_df.empty and not leads_df.empty:
        act = activities_df.copy()
        act["created_at"] = pd.to_datetime(act["created_at"], utc=True)
        first_touch = act.groupby("lead_id", as_index=False)["created_at"].min().rename(columns={"created_at": "first_touch"})
        lds = leads_df[["id", "created_at"]].copy()
        lds["created_at"] = pd.to_datetime(lds["created_at"], utc=True)
        merged = lds.merge(first_touch, left_on="id", right_on="lead_id", how="inner")
        if not merged.empty:
            diffs = (merged["first_touch"] - merged["created_at"]).dt.total_seconds() / 60.0
            diffs = diffs[diffs >= 0]
            if not diffs.empty:
                avg_response_min = round(float(diffs.mean()), 2)

    # 2. Lead-to-opportunity (%)
    lead_to_opp_pct = round((total_deals / total_leads) * 100.0, 2) if total_leads > 0 else 0.0

    # 3. Win rate (%)
    won_df = deals_df[deals_df["outcome"] == "won"] if not deals_df.empty else pd.DataFrame()
    lost_df = deals_df[deals_df["outcome"] == "lost"] if not deals_df.empty else pd.DataFrame()
    open_df = deals_df[deals_df["outcome"] == "open"] if not deals_df.empty else pd.DataFrame()

    closed_count = int(len(won_df) + len(lost_df))
    win_rate_pct = round((len(won_df) / closed_count) * 100.0, 2) if closed_count > 0 else 0.0

    # 4. Average deal size
    won_revenue = float(won_df["value"].sum()) if not won_df.empty else 0.0
    avg_deal_size = round(won_revenue / len(won_df), 2) if len(won_df) > 0 else 0.0

    # 5. Sales cycle length (days)
    cycle_days = 0.0
    closed_df = deals_df[deals_df["outcome"].isin(["won", "lost"])].copy() if not deals_df.empty else pd.DataFrame()
    if not closed_df.empty and "closed_at" in closed_df.columns:
        closed_df = closed_df.dropna(subset=["closed_at"])
        if not closed_df.empty:
            c_at = pd.to_datetime(closed_df["closed_at"], utc=True)
            s_at = pd.to_datetime(closed_df["created_at"], utc=True)
            days = (c_at - s_at).dt.total_seconds() / 86400.0
            days = days[days >= 0]
            if not days.empty:
                cycle_days = round(float(days.mean()), 2)

    # 6. Pipeline coverage
    open_pipeline_val = float(open_df["value"].sum()) if not open_df.empty else 0.0
    pipeline_coverage = round(open_pipeline_val / revenue_target, 2) if revenue_target > 0 else 0.0

    # 7. Pipeline velocity ($/day)
    qualified_opps = int(len(open_df))
    pipeline_velocity = (
        round((qualified_opps * avg_deal_size * (win_rate_pct / 100.0)) / cycle_days, 2)
        if cycle_days > 0
        else 0.0
    )

    # 8. Cost per lead
    cost_per_lead = round(total_spend / total_leads, 2) if (total_spend > 0 and total_leads > 0) else None

    return {
        "status": "ok",
        "total_leads": total_leads,
        "total_deals": total_deals,
        "won_deals": int(len(won_df)),
        "lost_deals": int(len(lost_df)),
        "open_deals": qualified_opps,
        "won_revenue": round(won_revenue, 2),
        "open_pipeline_value": round(open_pipeline_val, 2),
        "revenue_target": revenue_target,
        "lead_response_time_minutes": avg_response_min,
        "lead_to_opportunity_pct": lead_to_opp_pct,
        "win_rate_pct": win_rate_pct,
        "avg_deal_size": avg_deal_size,
        "sales_cycle_length_days": cycle_days,
        "pipeline_coverage": pipeline_coverage,
        "pipeline_velocity_per_day": pipeline_velocity,
        "cost_per_lead": cost_per_lead,
    }


def compute_kpis_from_csv(csv_text: str, required_cols: Optional[set[str]] = None) -> Dict[str, Any]:
    """Compute KPIs from a standalone deals/pipeline CSV string (validates columns cleanly)."""
    df = pd.read_csv(io.StringIO(csv_text))
    req = required_cols or {"id", "value", "outcome", "created_at"}
    missing = req - set(df.columns)
    if missing:
        raise ValueError(f"Missing required CSV columns: {', '.join(sorted(missing))}")
    if df.empty:
        return {"status": "no_data", "message": "CSV contains no rows."}
    leads_stub = pd.DataFrame({"id": df["id"], "created_at": df["created_at"]})
    return compute_kpis_from_dataframes(leads_df=leads_stub, deals_df=df)


async def generate_and_store_kpi_report(
    db: AsyncSession,
    period: str = "current",
    total_spend: float = 0.0,
) -> Dict[str, Any]:
    """Compute KPIs from DB tables and store an idempotent KpiSnapshot for the given period."""
    existing = await db.scalar(select(KpiSnapshot).where(KpiSnapshot.period == period))
    if existing and period != "current":
        return {**existing.metrics, "period": period, "idempotent_cached": True}

    leads_rows = (await db.execute(select(Lead))).scalars().all()
    deals_rows = (await db.execute(select(Deal))).scalars().all()
    act_rows = (await db.execute(select(Activity))).scalars().all()
    target_row = await db.scalar(select(Target).where(Target.period == "current"))
    rev_target = target_row.revenue_target if target_row else 250000.0

    leads_df = pd.DataFrame(
        [{"id": r.id, "created_at": r.created_at, "tier": r.tier} for r in leads_rows]
    )
    deals_df = pd.DataFrame(
        [{"id": r.id, "value": r.value, "outcome": r.outcome, "created_at": r.created_at, "closed_at": r.closed_at} for r in deals_rows]
    )
    act_df = pd.DataFrame(
        [{"id": r.id, "lead_id": r.lead_id, "created_at": r.created_at} for r in act_rows]
    )

    metrics = compute_kpis_from_dataframes(
        leads_df=leads_df,
        deals_df=deals_df,
        activities_df=act_df,
        revenue_target=rev_target,
        total_spend=total_spend,
    )
    metrics["period"] = period
    metrics["generated_at"] = datetime.now(timezone.utc).isoformat()

    if existing:
        existing.metrics = metrics
    else:
        db.add(KpiSnapshot(period=period, metrics=metrics))
    await db.commit()
    return metrics
