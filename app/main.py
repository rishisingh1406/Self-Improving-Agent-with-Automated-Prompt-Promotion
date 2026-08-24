from fastapi import FastAPI

from app.api.approvals import router as approvals_router


app = FastAPI(
    title="Self-Improving Agent",
    description=(
        "Self-improving prompt system with automated "
        "evaluation and human approval before promotion."
    ),
    version="1.0.0",
)


# ============================================================
# API ROUTERS
# ============================================================

app.include_router(
    approvals_router,
)


# ============================================================
# HEALTH CHECK
# ============================================================


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "self-improving-agent",
    }