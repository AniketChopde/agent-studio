# Sales Agent on Agent Studio — Architecture & Demo Walkthrough

## 1. Problem Statement
SMB B2B sales teams lose revenue because reps spend ~70% of their time on manual lead research, CRM data entry, and spreadsheet KPI reporting instead of selling, leading to slow lead response times and delayed visibility into pipeline health.

## 2. How Our Agent Solves It
Built natively on **Agent Studio**, the B2B Sales Agent automates the top-of-funnel & reporting loop without requiring per-agent code:
1. **Compliant Prospect Research (`web_fetch_page`, `company_research`)**: Takes a company domain, checks `robots.txt` and SSRF guards, extracts public company signals (about, pricing, careers), flags prompt-injection attempts, and attaches a `source_url` to every fact.
2. **Deterministic ICP/BANT Qualification (`score_lead`)**: Applies a repeatable rubric (`0–100`, Tier `A/B/C`) so the same profile always yields the same tier.
3. **CRM Dedupe & Outreach Approval (`find_lead`, `create_lead`, `draft_outreach`, `/api/sales/approvals`)**: Deduplicates leads by domain, blocks suppressed contacts/domains, drafts `<150`-word outreach with a mandatory opt-out footer, and queues it in the DB-backed Approval Inbox (SMTP send is OFF by default).
4. **Automated KPI Reporting (`kpi_service.py`, `scheduler.py`)**: Computes 8 standard sales KPIs via `pandas` (lead response time, lead-to-opportunity %, win rate, avg deal size, sales cycle length, pipeline coverage, pipeline velocity, cost per lead), runs idempotently every Monday at 09:00 via `APScheduler`, and flags stale leads daily.
5. **Sales FAQ & Escalation (`W3 Sales FAQ`)**: Answers product FAQs from Knowledge (RAG) with citations and escalates pricing/contract negotiations to a human sales manager.

---

## 3. Architecture Overview
- **Control & CRM Plane (`/api/sales/*`)**: PostgreSQL tables (`leads`, `activities`, `deals`, `kpi_snapshots`, `suppression_list`, `targets`, `research_cache`), 1000-lead batched CSV import, approval inbox, and demo seeder.
- **Runtime Plane (`executor.py`, `safe_wrapper.py`, `compiler.py`)**: Pydantic argument validation, exponential backoff retries on `429`/`5xx`/disconnects, per-run timeouts, output truncation, and LangGraph `StateGraph` execution.
- **Visual Builder (`FlowsTab.tsx`)**: Preloaded templates for **Sales W1: Lead Pipeline**, **Sales W2: KPI Report**, and **Sales W3: Sales FAQ**.

---

## 4. 3-Minute Demo Walkthrough Script
1. **Seed CRM & Agent**: Call `POST /api/sales/seed` (200 leads, 60 deals) and `POST /api/sales/seed-agent` (`b2b-sales-agent`).
2. **Inspect Visual Workflows**: Open **B2B Sales Agent → Deterministic Flows**, load **Sales W1: Lead Pipeline** or **Sales W3: Sales FAQ** from the Template dropdown.
3. **Live Lead Research & Draft**: Ask the agent `"Research acme.com, score it, and draft outreach"` $\rightarrow$ inspect the sourced brief, deterministic tier, and pending draft in `GET /api/sales/approvals`.
4. **Human Approval**: Approve the draft via `POST /api/sales/approvals/{activity_id}`.
5. **KPI Report**: Ask `"Generate this week's KPI report"` or call `GET /api/sales/kpi` to show exact `pandas`-computed win rate, cycle length, and pipeline velocity.
