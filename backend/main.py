"""FastAPI backend for CarbonTrace_TRION Web DApp & Research Dashboard."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.chain import ChainService
from backend.research import get_benchmark_data, get_berkeley_data

app = FastAPI(
    title="CarbonTrace_TRION API",
    description="Local Anvil EVM & Research Analytics API for IS355 Blockchain Carbon-Credit Registry",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

chain_service = ChainService()


class RegisterRequest(BaseModel):
    actor_id: str = Field(default="owner_a", description="Demo account id")
    project_id: int = Field(..., gt=0)
    source_label: str = Field(..., min_length=1)
    name: str | None = None


class ApproveRequest(BaseModel):
    actor_id: str = Field(default="verifier")
    project_id: int = Field(..., gt=0)
    quota: int = Field(..., gt=0)


class IssueRequest(BaseModel):
    actor_id: str = Field(default="issuer")
    project_id: int = Field(..., gt=0)
    token_id: int = Field(..., gt=0)
    amount: int = Field(..., gt=0)
    replay_label: str = Field(..., min_length=1)


class TransferRequest(BaseModel):
    actor_id: str = Field(default="owner_a")
    from_address: str
    to_address: str
    token_id: int = Field(..., gt=0)
    amount: int = Field(..., gt=0)


class RetireRequest(BaseModel):
    actor_id: str = Field(default="buyer")
    token_id: int = Field(..., gt=0)
    amount: int = Field(..., gt=0)
    replay_label: str = Field(..., min_length=1)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "anvil_connected": chain_service.is_connected(),
        "rpc_url": chain_service.rpc_url,
    }


@app.get("/api/contract")
def get_contract():
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    return chain_service.get_contract_info()


@app.get("/api/dashboard")
def get_dashboard():
    return chain_service.get_dashboard_summary()


@app.get("/api/projects")
def list_projects():
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    return {"data_origin": "live_local_anvil_contract", "projects": chain_service.get_projects()}


@app.get("/api/projects/{project_id}")
def get_project_detail(project_id: int):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    projects = chain_service.get_projects()
    match = next((p for p in projects if p["project_id"] == project_id), None)
    if not match:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found on-chain.")
    events = chain_service.get_events(project_id=project_id)
    return {"data_origin": "live_local_anvil_contract", "project": match, "events": events}


@app.get("/api/events")
def list_events(
    project_id: int | None = Query(default=None),
    tx_hash: str | None = Query(default=None),
    token_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    events = chain_service.get_events(
        project_id=project_id,
        tx_hash=tx_hash,
        token_id=token_id,
        event_type=event_type,
    )
    return {
        "data_origin": "indexed_on_chain_events",
        "count": len(events),
        "events": events,
    }


@app.get("/api/balances/{address}/{token_id}")
def get_balance(address: str, token_id: int):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    try:
        bal = chain_service.get_balance(address, token_id)
        return {"address": address, "token_id": str(token_id), "balance": bal}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tx/register")
def tx_register(req: RegisterRequest):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    return chain_service.execute_register(req.actor_id, req.project_id, req.source_label, req.name)


@app.post("/api/tx/approve")
def tx_approve(req: ApproveRequest):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    return chain_service.execute_approve(req.actor_id, req.project_id, req.quota)


@app.post("/api/tx/issue")
def tx_issue(req: IssueRequest):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    return chain_service.execute_issue(
        req.actor_id, req.project_id, req.token_id, req.amount, req.replay_label
    )


@app.post("/api/tx/transfer")
def tx_transfer(req: TransferRequest):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    return chain_service.execute_transfer(
        req.actor_id, req.from_address, req.to_address, req.token_id, req.amount
    )


@app.post("/api/tx/retire")
def tx_retire(req: RetireRequest):
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    return chain_service.execute_retire(req.actor_id, req.token_id, req.amount, req.replay_label)


@app.post("/api/demo/reset")
def reset_demo():
    if not chain_service.is_connected():
        raise HTTPException(status_code=503, detail="Local Anvil node is not reachable.")
    state = chain_service.deploy_and_seed(reset_anvil=True)
    return {"status": "reset_complete", "deployment": state}


@app.get("/api/research/berkeley")
def research_berkeley():
    return get_berkeley_data()


@app.get("/api/research/benchmarks")
def research_benchmarks():
    return get_benchmark_data()
