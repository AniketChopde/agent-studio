import asyncio
import sys
import logging

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import setup_logging
from app.runtime.llm import provider_registry

# Routers
from app.api.auth import router as auth_router
from app.api.agents import router as agents_router
from app.api.chat import router as chat_router
from app.api.knowledge import router as knowledge_router, knowledge_item_router
from app.api.tools import router as tools_router, tool_test_router
from app.api.publish import router as publish_router
from app.api.flows import router as flows_router
from app.api.approvals import router as approvals_router
from app.api.conversations import router as conversations_router
from app.api.sales import router as sales_router
from app.api.voice import router as voice_router
from app.services.scheduler import start_scheduler, stop_scheduler, get_scheduler_status

setup_logging()
logger = logging.getLogger("agent_studio")

model_status = {}

async def verify_models():
    """Background model verification that doesn't abort startup on transient network errors."""
    logger.info("Verifying configured models in background...")
    if settings.GEMINI_API_KEY:
        gemini = provider_registry.get("gemini")
        for m in gemini.allowed_models():
            try:
                chat = gemini.get_chat_model(m)
                await chat.ainvoke("ping")
                model_status[m] = "ok"
                logger.info(f"Model {m} verified OK.")
            except Exception as e:
                err_str = str(e)
                if "not found" in err_str.lower() or "404" in err_str:
                    model_status[m] = f"invalid: {err_str}"
                    logger.critical(f"FATAL: Model {m} not found / invalid: {e}")
                    if settings.STRICT_MODEL_CHECK:
                        raise SystemExit(f"Startup aborted: Model {m} invalid")
                else:
                    model_status[m] = f"warning: {type(e).__name__}"
                    logger.warning(f"Model {m} check inconclusive: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.db.session import engine, Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schemas verified.")

    start_scheduler()
    task = asyncio.create_task(verify_models())
    yield
    task.cancel()
    stop_scheduler()

app = FastAPI(
    title="Agent Studio API",
    description="Copilot Studio-style platform to build, test and publish AI agents",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
origins = [origin.strip() for origin in settings.ALLOWED_ORIGINS.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all API routers
app.include_router(auth_router, prefix="/api")
app.include_router(agents_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(knowledge_router, prefix="/api")
app.include_router(knowledge_item_router, prefix="/api")
app.include_router(tools_router, prefix="/api")
app.include_router(tool_test_router, prefix="/api")
app.include_router(flows_router, prefix="/api")
app.include_router(approvals_router, prefix="/api")
app.include_router(conversations_router)
app.include_router(publish_router)
app.include_router(sales_router, prefix="/api")
app.include_router(voice_router)

@app.get("/health")
async def health():
    from sqlalchemy import text
    from app.db.session import AsyncSessionLocal

    db_status = "ok"
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"error: {type(e).__name__}"

    overall = "ok" if db_status == "ok" else "degraded"
    return {
        "status": overall,
        "app": "Agent Studio",
        "env": settings.APP_ENV,
        "database": db_status,
        "models": model_status,
        "scheduler": get_scheduler_status(),
    }

@app.get("/health/models")
async def health_models():
    return {"models": model_status}
