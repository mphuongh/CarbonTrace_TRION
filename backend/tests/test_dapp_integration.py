"""Integration, API, contract, and failure-guard tests for CarbonTrace_TRION DApp."""

import pytest
from fastapi.testclient import TestClient

from backend.chain import ChainService
from backend.config import ACCOUNT_BY_ID
from backend.main import app


@pytest.fixture(scope="module")
def chain():
    svc = ChainService()
    if not svc.is_connected():
        pytest.skip("Anvil local EVM is not running on 127.0.0.1:8545")
    svc.deploy_and_seed(reset_anvil=True)
    return svc


@pytest.fixture(scope="module")
def client(chain):
    return TestClient(app)


def test_seeded_state_and_balances(chain):
    projects = chain.get_projects()
    by_id = {p["project_id"]: p for p in projects}
    assert set(by_id.keys()) >= {101, 102, 103}

    p101 = by_id[101]
    assert p101["status"] == "Approved"
    assert p101["quota"] == 50_000
    assert p101["issued"] == 25_000
    assert p101["retired"] == 3_000
    assert p101["remaining"] == 22_000

    # Owner A has 20,000, Buyer has 2,000
    assert chain.get_balance(ACCOUNT_BY_ID["owner_a"]["address"], 10101) == 20_000
    assert chain.get_balance(ACCOUNT_BY_ID["buyer"]["address"], 10101) == 2_000

    p103 = by_id[103]
    assert p103["status"] == "Pending"
    assert p103["issued"] == 0


def test_full_lifecycle_and_supply_updates(chain):
    # 1. Register project 201
    r1 = chain.execute_register("owner_a", 201, "pytest|201|source", name="Pytest Solar")
    assert r1["success"] is True
    assert r1["gas_used"] > 0
    assert any(e["event"] == "ProjectRegistered" for e in r1["events"])

    # 2. Approve project 201
    r2 = chain.execute_approve("verifier", 201, 5_000)
    assert r2["success"] is True
    assert any(e["event"] == "ProjectApproved" for e in r2["events"])

    # 3. Issue 2,000 credits to tokenId 20101
    r3 = chain.execute_issue("issuer", 201, 20101, 2_000, "pytest-issue-201")
    assert r3["success"] is True
    assert chain.get_balance(ACCOUNT_BY_ID["owner_a"]["address"], 20101) == 2_000

    # 4. Transfer 600 to buyer
    r4 = chain.execute_transfer(
        "owner_a",
        ACCOUNT_BY_ID["owner_a"]["address"],
        ACCOUNT_BY_ID["buyer"]["address"],
        20101,
        600,
    )
    assert r4["success"] is True
    assert chain.get_balance(ACCOUNT_BY_ID["owner_a"]["address"], 20101) == 1_400
    assert chain.get_balance(ACCOUNT_BY_ID["buyer"]["address"], 20101) == 600

    # 5. Retire 250 by buyer
    r5 = chain.execute_retire("buyer", 20101, 250, "pytest-retire-201")
    assert r5["success"] is True
    assert chain.get_balance(ACCOUNT_BY_ID["buyer"]["address"], 20101) == 350

    projects = {p["project_id"]: p for p in chain.get_projects()}
    assert projects[201]["issued"] == 2_000
    assert projects[201]["retired"] == 250
    assert projects[201]["remaining"] == 1_750


def test_authorization_quota_and_replay_rejections(chain):
    # Unauthorized approve
    bad_app = chain.execute_approve("outsider", 103, 10_000)
    assert bad_app["success"] is False
    assert "not verifier" in (bad_app["error"] or "")

    # Unauthorized issue
    bad_iss = chain.execute_issue("outsider", 101, 10101, 100, "pytest-unauth-iss")
    assert bad_iss["success"] is False
    assert "not issuer" in (bad_iss["error"] or "")

    # Over-quota issue on project 102 (quota 10,000, already issued 8,000)
    over_iss = chain.execute_issue("issuer", 102, 10201, 5_000, "pytest-over-quota")
    assert over_iss["success"] is False
    assert "over quota" in (over_iss["error"] or "")

    # Replay key reuse
    replay_iss = chain.execute_issue("issuer", 101, 10101, 10, "seed-issue-101-1")
    assert replay_iss["success"] is False
    assert "replay" in (replay_iss["error"] or "")


def test_api_endpoints_and_research_data(client):
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["anvil_connected"] is True

    contract_info = client.get("/api/contract").json()
    assert contract_info["chain_id"] == 31337
    # Ensure private keys are never exposed
    assert "private_key" not in str(contract_info)

    dash = client.get("/api/dashboard").json()
    assert dash["chain_status"]["connected"] is True
    assert dash["totals"]["total_projects"] >= 3

    events = client.get("/api/events?project_id=101&event_type=CreditsIssued").json()
    assert events["count"] >= 1
    assert all(e["event"] == "CreditsIssued" for e in events["events"])

    berkeley = client.get("/api/research/berkeley").json()
    assert berkeley["data_origin"] == "archived_research_evidence"
    assert berkeley["summary"]["projects_verified"] == 100
    assert berkeley["summary"]["total_issued"] == 51_958_796
    assert berkeley["summary"]["total_retired"] == 31_450_405
    assert berkeley["summary"]["total_remaining"] == 20_508_391
    assert len(berkeley["records"]) == 100

    bench = client.get("/api/research/benchmarks").json()
    totals = {(r["design"], r["credits"]): r for r in bench["week5_lifecycle_totals"]}
    assert totals[("ERC1155", 10000)]["lifecycle_gas"] == 299_187
    assert totals[("ERC721", 10000)]["lifecycle_gas"] == 2_012_966_000
    assert totals[("ERC721", 10000)]["transactions"] == 30_000
    assert totals[("ERC20_RANGE", 10000)]["lifecycle_gas"] == 459_568

    # Reset demo endpoint
    rst = client.post("/api/demo/reset").json()
    assert rst["status"] == "reset_complete"
