"""Ape tests. Run with `ape test tests/test_contract.py -v` (requires Ape provider)."""
import pytest

@pytest.fixture
def contract(project, accounts):
    return project.CarbonTrace.deploy(sender=accounts[0])

def setup_project(c, accounts):
    c.registerProject(1, b'\x11' * 32, sender=accounts[1])
    c.approveProject(1, 100, sender=accounts[0])

def test_issue_retire_and_transfer(contract, accounts):
    c=contract; setup_project(c, accounts)
    c.issueCredits(1, 101, 100, b'\x22'*32, sender=accounts[0])
    assert c.balanceOf(accounts[1],101)==100
    c.safeTransferFrom(accounts[1],accounts[2],101,10,b'',sender=accounts[1])
    assert c.balanceOf(accounts[1],101)==90 and c.balanceOf(accounts[2],101)==10
    c.retireCredits(101,35,b'\x33'*32,sender=accounts[1])
    assert c.token_supply(101)==65
    assert c.readProject(1)[4:]==(100,35)

def test_no_unauthorized_issuance(contract, accounts):
    setup_project(contract,accounts)
    with pytest.raises(Exception):
        contract.issueCredits(1,101,1,b'\x44'*32,sender=accounts[4])
    assert contract.token_supply(101)==0

def test_quota_and_replay(contract,accounts):
    setup_project(contract,accounts)
    key=b'\x22'*32
    with pytest.raises(Exception):
        contract.issueCredits(1,101,101,key,sender=accounts[0])
    contract.issueCredits(1,101,100,key,sender=accounts[0])
    with pytest.raises(Exception):
        contract.issueCredits(1,101,1,key,sender=accounts[0])

def test_cannot_over_retire(contract,accounts):
    setup_project(contract,accounts)
    contract.issueCredits(1,101,10,b'\x22'*32,sender=accounts[0])
    with pytest.raises(Exception):
        contract.retireCredits(101,11,b'\x33'*32,sender=accounts[1])
    assert contract.token_supply(101)==10
