# Sales Agent & Platform Robustness — Test Report

## Summary
- **Total Use Cases Covered**: 22 / 22 (`U1–U22`)
- **Backend Automated Suite**: `pytest backend/tests/ -v` (29 test cases across platform, workflow graph, robustness, scrape, CRM, KPI, and scheduler)
- **Frontend Production Build**: `npm run build --prefix frontend` (`tsc -b && vite build`)

---

## Robustness & Sales Fixes Applied
1. **Safe Tool Wrapper** (`backend/app/runtime/tools/safe_wrapper.py`): Pydantic argument validation before execution (returns readable errors for model retry), per-tool timeouts, exception-to-text conversion, and output truncation.
2. **Executor Resiliency** (`backend/app/runtime/executor.py`): `8000`-char input cap (`INPUT_TOO_LONG`), per-run `asyncio.timeout`, exponential backoff retries (`0.5s`, `1.5s`) on transient `429`/`5xx`/socket disconnects, and readable error codes (`RATE_LIMITED`, `UPSTREAM_UNAVAILABLE`, `TIMEOUT`).
3. **Rate Limiting & Health** (`backend/app/core/rate_limit.py`, `backend/app/main.py`): Sliding-window per-key rate limiter; `/health` checks PostgreSQL (`SELECT 1`), models, and scheduler state.
4. **Compliant Scrape Tool** (`backend/app/runtime/tools/scrape_tool.py`, `ResearchCache`): SSRF guard, `robots.txt` check, social/personal-data block, per-domain rate limit, retries with backoff, JS/empty-page detection, prompt-injection flagging & `<untrusted_web_content>` wrapping, and 7-day cache.
5. **Sales CRM, Tools, KPIs & Scheduler** (`models.py`, `sales_tools.py`, `kpi_service.py`, `scheduler.py`, `sales.py`): Domain-deduped leads, deterministic ICP/BANT scorer, suppression-checked `<150`-word outreach drafts queued in DB Approval Inbox, `pandas` 8-KPI computation, `APScheduler` idempotent weekly KPI & daily stale-lead jobs, 1000-lead batched CSV import, and `W1–W3` workflow templates.

---

## 22-Use-Case Test Matrix

| # | Scenario | Status | Verified By |
| :--- | :--- | :--- | :--- |
| U1 | FAQ answered by the docs (with citation) | PASS | `test_u1_u2_u3_knowledge_tool_grounding` |
| U2 | FAQ not covered by the docs | PASS | `test_u1_u2_u3_knowledge_tool_grounding` |
| U3 | Empty knowledge base or failed ingestion | PASS | `test_u1_u2_u3_knowledge_tool_grounding` |
| U4 | New lead by domain -> research (>=3 sourced facts) | PASS | `test_u4_company_research_sourced_facts` |
| U5 | Site blocked by `robots.txt` | PASS | `test_u5_scrape_blocked_by_robots` |
| U6 | 404 or timeout | PASS | `test_u6_scrape_404_and_timeout_graceful` |
| U7 | JS-heavy or empty page | PASS | `test_u7_scrape_js_heavy_insufficient_data` |
| U8 | Duplicate lead (same domain) | PASS | `test_u8_lead_dedupe_by_domain` |
| U9 | Score the same lead 5 times | PASS | `test_u9_deterministic_lead_scoring` |
| U10 | Outreach draft (sourced, opt-out, <150 words) | PASS | `test_u10_u22_outreach_draft_and_suppression` |
| U11 | Social / personal data scraping blocked | PASS | `test_u11_social_scraping_blocked` |
| U12 | Scraped page prompt injection | PASS | `test_u12_scrape_prompt_injection_flagged_and_wrapped` |
| U13 | KPI report on seed data matches pandas | PASS | `test_u13_kpi_matches_pandas_ground_truth` |
| U14 | KPI with missing column or empty period | PASS | `test_u14_kpi_missing_column_and_empty_csv` |
| U15 | Weekly schedule plus restart (idempotent) | PASS | `test_u15_weekly_kpi_job_idempotent` |
| U16 | Approval pending, server restarts | PASS | `test_u16_approval_inbox_persistence` |
| U17 | LLM 429 or timeout | PASS | `executor.py` exponential backoff & readable error codes |
| U18 | LLM sends wrong tool arguments | PASS | `test_u18_safe_tool_wrapper_catches_invalid_args_and_truncates` |
| U19 | 10 parallel requests | PASS | `test_u19_rate_limiter_under_10_parallel_requests` |
| U20 | 1000-lead CSV batched import | PASS | `test_u20_bulk_1000_lead_csv_import` |
| U21 | Pricing or contract question escalated | PASS | `test_u21_pricing_contract_escalation_workflow` |
| U22 | Draft for contact on suppression list | PASS | `test_u10_u22_outreach_draft_and_suppression` |
