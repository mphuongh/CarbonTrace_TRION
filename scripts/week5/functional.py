"""Registered T3/T4 functional branches and seeded generated inputs."""

from hypothesis import Phase, given, seed, settings
from hypothesis import strategies as st

from common import MAX_UINT, ZERO, Chain, key

PID = 1
TOKEN = 101


def state(chain, replay=None):
    return {
        "project": chain.view("readProject", PID),
        "assigned": chain.view("batch_assigned", TOKEN),
        "supply": chain.view("token_supply", TOKEN),
        "holder": chain.view("balanceOf", chain.holder, TOKEN),
        "receiver": chain.view("balanceOf", chain.receiver, TOKEN),
        "replay_used": chain.view("used_replay_keys", replay) if replay is not None else None,
    }


def expect_event(chain, receipt, required):
    names = [chain.decode(log).event for log in receipt.logs]
    assert required in names, f"{required} missing from {names}"


def rejected(chain, outcome, method, args, actor, replay=None):
    before = state(chain, replay)
    receipt = chain.tx(method, args, actor, expected=False)
    after = state(chain, replay)
    outcome.update(tx_hash=receipt.transactionHash.to_0x_hex(), receipt_status=receipt.status,
                   event_count=len(receipt.logs), unchanged=before == after)
    assert before == after, f"rejected {method} altered accounting"


def deterministic(run):
    chain = Chain(run, "T3")
    source = key("functional-source")
    with run.case("T3-01-register") as row:
        receipt = chain.tx("registerProject", (PID, source), chain.holder)
        expect_event(chain, receipt, "ProjectRegistered")
        assert tuple(chain.view("readProject", PID)[:3]) == (chain.holder, source, 1)
        row["receipt_status"] = receipt.status
    with run.case("T3-01-duplicate") as row:
        rejected(chain, row, "registerProject", (PID, key("other-source")), chain.receiver)
    with run.case("T3-01-zero-id") as row:
        rejected(chain, row, "registerProject", (0, source), chain.holder)
    with run.case("T3-01-empty-digest") as row:
        rejected(chain, row, "registerProject", (2, bytes(32)), chain.holder)
        assert chain.view("readProject", 2)[2] == 0
    with run.case("T3-03-pending") as row:
        replay = key("pending")
        rejected(chain, row, "issueCredits", (PID, TOKEN, 1, replay), chain.admin, replay)
    with run.case("T3-02-non-verifier") as row:
        rejected(chain, row, "approveProject", (PID, 100), chain.outsider)
    with run.case("T3-02-zero-quota") as row:
        rejected(chain, row, "approveProject", (PID, 0), chain.admin)
    with run.case("T3-02-approve") as row:
        receipt = chain.tx("approveProject", (PID, 100), chain.admin)
        expect_event(chain, receipt, "ProjectApproved")
        assert tuple(chain.view("readProject", PID)[2:]) == (2, 100, 0, 0)
        row["receipt_status"] = receipt.status
    with run.case("T3-02-status") as row:
        rejected(chain, row, "approveProject", (PID, 100), chain.admin)
    for name, amount, actor, replay in [
        ("non-issuer", 1, chain.outsider, key("unauthorized")),
        ("over-quota", 101, chain.admin, key("overquota")),
        ("zero-amount", 0, chain.admin, key("zero-issue")),
        ("empty-key", 1, chain.admin, bytes(32)),
    ]:
        with run.case(f"T3-03-{name}") as row:
            rejected(chain, row, "issueCredits", (PID, TOKEN, amount, replay), actor, replay)
    with run.case("T3-03-capped-issue") as row:
        receipt = chain.issue(PID, TOKEN, 99, "issue-capped")
        expect_event(chain, receipt, "CreditsIssued")
        assert chain.view("token_supply", TOKEN) == 99
        row["receipt_status"] = receipt.status
    with run.case("T3-03-project-binding") as row:
        chain.project(2, 100)
        before = chain.view("readProject", 2)
        replay = key("different-project")
        rejected(chain, row, "issueCredits", (2, TOKEN, 1, replay), chain.admin, replay)
        assert chain.view("batch_project", TOKEN) == PID and chain.view("readProject", 2) == before
    with run.case("T3-05-transfer") as row:
        receipt = chain.transfer(TOKEN, 10)
        expect_event(chain, receipt, "TransferSingle")
        assert (chain.view("balanceOf", chain.holder, TOKEN), chain.view("balanceOf", chain.receiver, TOKEN)) == (89, 10)
        assert chain.view("token_supply", TOKEN) == 99
        row["receipt_status"] = receipt.status
    for name, actor, amount, receiver in [
        ("unauthorized-operator", chain.operator, 1, chain.receiver),
        ("insufficient-balance", chain.holder, 90, chain.receiver),
        ("zero-recipient", chain.holder, 1, ZERO),
    ]:
        with run.case(f"T3-05-{name}") as row:
            rejected(chain, row, "safeTransferFrom", (chain.holder, receiver, TOKEN, amount, b""), actor)
    with run.case("T3-05-approved-operator") as row:
        chain.tx("setApprovalForAll", (chain.operator, True), chain.holder)
        receipt = chain.tx("safeTransferFrom", (chain.holder, chain.receiver, TOKEN, 1, b""), chain.operator)
        expect_event(chain, receipt, "TransferSingle")
        assert chain.view("balanceOf", chain.receiver, TOKEN) == 11
        row["receipt_status"] = receipt.status
    with run.case("T3-04-retire") as row:
        receipt = chain.retire(TOKEN, 10, "retire-valid")
        expect_event(chain, receipt, "CreditsRetired")
        assert chain.view("token_supply", TOKEN) == 89 and chain.view("readProject", PID)[5] == 10
        row["receipt_status"] = receipt.status
    for name, token, amount, replay in [
        ("over-burn", TOKEN, 79, key("over-burn")),
        ("repeated-key", TOKEN, 1, key("retire-valid")),
        ("zero-amount", TOKEN, 0, key("zero-retire")),
        ("unknown-batch", 975, 1, key("unknown-batch")),
    ]:
        with run.case(f"T3-04-{name}") as row:
            rejected(chain, row, "retireCredits", (token, amount, replay), chain.holder, replay)
    for name, getter, role in (("setIssuer", "is_issuer", 1), ("setVerifier", "is_verifier", 2)):
        with run.case(f"T3-06-{name}-non-admin") as row:
            rejected(chain, row, name, (chain.outsider, True), chain.outsider)
            assert chain.view(getter, chain.outsider) is False
        with run.case(f"T3-06-{name}-grant-revoke") as row:
            receipt = chain.tx(name, (chain.outsider, True), chain.admin)
            event = next(chain.decode(log) for log in receipt.logs)
            assert event.event == "RoleUpdated" and event.args.role == role
            assert event.args.account == chain.outsider and event.args.enabled and chain.view(getter, chain.outsider)
            chain.tx(name, (chain.outsider, False), chain.admin)
            assert chain.view(getter, chain.outsider) is False
            row["receipt_status"] = receipt.status
    with run.case("T3-07-existing-read") as row:
        assert tuple(chain.view("readProject", PID)[2:]) == (2, 100, 99, 10)
        assert sum(chain.view("balanceOfBatch", [chain.holder, chain.receiver], [TOKEN, TOKEN])) == 89
        row["supply"] = 89
    with run.case("T3-07-unknown-read") as row:
        assert tuple(chain.view("readProject", 999)) == (ZERO, bytes(32), 0, 0, 0, 0)
        assert chain.view("balanceOf", chain.holder, 999) == chain.view("token_supply", 999) == 0
        row["supply"] = 0
    run.write_json("T3_environment.json", chain.describe())


def abuse(run):
    chain = Chain(run, "T4")
    chain.project(PID, 100)
    with run.case("T4-01-unauthorized") as row:
        replay = key("T4-01")
        rejected(chain, row, "issueCredits", (PID, TOKEN, 1, replay), chain.outsider, replay)
        assert chain.view("token_supply", TOKEN) == 0
    with run.case("T4-02-duplicate-source") as row:
        receipt = chain.issue(PID, TOKEN, 10, "T4-02")
        replay = key("T4-02")
        rejected(chain, row, "issueCredits", (PID, TOKEN, 10, replay), chain.admin, replay)
        assert row["tx_hash"] != receipt.transactionHash.to_0x_hex()
        assert chain.view("token_supply", TOKEN) == 10
    with run.case("T4-03-exact-quota") as row:
        chain.issue(PID, TOKEN, 89, "near-quota")
        chain.issue(PID, TOKEN, 1, "exact-quota")
        replay = key("beyond-quota")
        rejected(chain, row, "issueCredits", (PID, TOKEN, 1, replay), chain.admin, replay)
        assert chain.view("readProject", PID)[4] == 100
    with run.case("T4-04-full-retirement") as row:
        chain.transfer(TOKEN, 35)
        chain.retire(TOKEN, 35, "full-retirement", chain.receiver)
        for nonce in ("beyond-holder", "full-retirement"):
            replay = key(nonce)
            rejected(chain, row, "retireCredits", (TOKEN, 1, replay), chain.receiver, replay)
        assert chain.view("balanceOf", chain.receiver, TOKEN) == 0
    with run.case("T4-05-trusted-verifier") as row:
        source, incorrect = key("verified-fixture"), key("different-document")
        chain.tx("setVerifier", (chain.operator, True), chain.admin)
        chain.tx("registerProject", (2, incorrect), chain.holder)
        receipt = chain.tx("approveProject", (2, 101), chain.operator)
        actual = chain.view("readProject", 2)
        mismatch = actual[1] != source
        row.update(receipt_status=receipt.status, expected_source=source.to_0x_hex(),
                   actual_source=actual[1].hex(), external_digest_mismatch=mismatch)
        assert actual[2] == 2 and mismatch and actual[3] == 101

    duplicate = Chain(run, "T4-02-generated")
    duplicate.project(PID, 100)
    for i in range(1, 21):
        with run.case(f"T4-02-generated-{i:02}", repetition=i) as row:
            replay = key(run.config["seed"], "duplicate-key", i)
            receipt = duplicate.tx("issueCredits", (PID, TOKEN, 1, replay), duplicate.admin)
            rejected(duplicate, row, "issueCredits", (PID, TOKEN, 1, replay), duplicate.admin, replay)
            assert row["tx_hash"] != receipt.transactionHash.to_0x_hex()
            assert duplicate.view("token_supply", TOKEN) == i


def generated(run):
    chain = Chain(run, "generated")
    chain.project(PID, 100)
    chain.issue(PID, TOKEN, 99, "generated-setup")
    chain.transfer(TOKEN, 35, chain.receiver)
    accounts = [chain.outsider, chain.operator, chain.receiver, chain.holder]
    snapshot = chain.tester.take_snapshot()
    n = run.config["generated_cases_per_rule"]
    seed_number = run.config["seed"]
    amounts = st.one_of(st.sampled_from([0, 1, 2, 34, 35, 36, 99, 100, 101, MAX_UINT]),
                        st.integers(min_value=0, max_value=MAX_UINT))

    for rule, identifier in (("authorization", "T4-01"), ("quota", "T4-03"), ("retirement", "T4-04")):
        count = 0

        @seed(seed_number)
        @settings(max_examples=n, database=None, deadline=None, phases=(Phase.generate,))
        @given(amount=amounts, caller=st.integers(0, 3), nonce=st.integers(0, MAX_UINT))
        def sample(amount, caller, nonce):
            nonlocal count
            count += 1
            chain.tester.revert_to_snapshot(snapshot)
            replay = key(rule, nonce)
            actor = accounts[caller] if rule == "authorization" else (chain.admin if rule == "quota" else chain.receiver)
            accepted = (rule == "quota" and amount == 1) or (rule == "retirement" and 1 <= amount <= 35)
            name = "retireCredits" if rule == "retirement" else "issueCredits"
            args = (TOKEN, amount, replay) if rule == "retirement" else (PID, TOKEN, amount, replay)
            with run.case(f"{identifier}-generated-{count:03}", rule=rule, seed=seed_number,
                          amount=amount, actor=actor, replay_key=replay.to_0x_hex(), expected_accept=accepted) as row:
                if accepted:
                    receipt = chain.tx(name, args, actor)
                    row.update(tx_hash=receipt.transactionHash.to_0x_hex(), receipt_status=receipt.status,
                               event_count=len(receipt.logs))
                    expect_event(chain, receipt, "CreditsRetired" if rule == "retirement" else "CreditsIssued")
                    assert chain.view("used_replay_keys", replay)
                else:
                    rejected(chain, row, name, args, actor, replay)
                current = state(chain, replay)
                issued, retired = current["project"][4:]
                assert (issued, retired) == (99 + (amount if accepted and rule == "quota" else 0),
                                               amount if accepted and rule == "retirement" else 0)
                assert 0 <= retired <= issued <= 100
                assert current["supply"] == issued - retired == current["holder"] + current["receiver"]

        sample()
        assert count == n, f"{rule}: generated {count}, required {n}"
    run.write_json("generated_environment.json", chain.describe())


def run_functional(run):
    deterministic(run)
    abuse(run)
    generated(run)
