"""T2-02 and T5-01 matched prepared-batch workloads."""

from collections import defaultdict
from statistics import median

from common import Chain, key, serial, t_summary

TARGET = 777
AMOUNT = 3
OPERATIONS = ("issue", "retire", "transfer")
CONTEXTS = ("fresh_target_cold", "populated_target_cold", "populated_target_prewarmed")


def mapping_slot(chain, name, *keys):
    slot = chain.layout[name]["slot"]
    for item in keys:
        normalized = int(item, 16) if isinstance(item, str) else item
        slot = int.from_bytes(chain.w3.keccak(slot.to_bytes(32, "big") + normalized.to_bytes(32, "big")), "big")
    return slot


def access_list(chain, operation):
    holder_slot = mapping_slot(chain, "balanceOf", chain.holder, TARGET)
    supply_slot = mapping_slot(chain, "token_supply", TARGET)
    receiver_slot = mapping_slot(chain, "balanceOf", chain.receiver, TARGET)
    for slot, method, args in [
        (holder_slot, "balanceOf", (chain.holder, TARGET)),
        (receiver_slot, "balanceOf", (chain.receiver, TARGET)),
        (supply_slot, "token_supply", (TARGET,)),
    ]:
        raw = int.from_bytes(chain.w3.eth.get_storage_at(chain.contract.address, slot), "big")
        assert raw == chain.view(method, *args), "compiled layout slot does not match contract read"
    slots = [holder_slot, receiver_slot if operation == "transfer" else supply_slot]
    return [{"address": chain.contract.address, "storageKeys": [f"0x{s:064x}" for s in slots]}]


def preparation(chain, load, context, operation):
    chain.project(7, 1000)
    for i in range(load):
        chain.issue(7, 3000 + i, 2, f"prepared-{i}")
    assert all(chain.view("token_supply", 3000 + i) == 2 for i in range(load))
    chain.project(1, 100)
    populated = context != "fresh_target_cold"
    if populated or operation != "issue":
        chain.issue(1, TARGET, 24, "target-prime")
    if populated:
        chain.transfer(TARGET, 5)
        chain.retire(TARGET, 2, "target-prime-retirement")
    return {
        "target_assigned": chain.view("batch_assigned", TARGET),
        "project_issued_before": chain.view("readProject", 1)[4],
        "project_retired_before": chain.view("readProject", 1)[5],
        "target_supply_before": chain.view("token_supply", TARGET),
        "holder_before": chain.view("balanceOf", chain.holder, TARGET),
        "receiver_before": chain.view("balanceOf", chain.receiver, TARGET),
    }


def operation_call(chain, operation, index):
    if operation == "issue":
        return "issueCredits", (1, TARGET, AMOUNT, key("measured-issue", index)), chain.admin
    if operation == "retire":
        return "retireCredits", (TARGET, AMOUNT, key("measured-retire", index)), chain.holder
    return "safeTransferFrom", (chain.holder, chain.receiver, TARGET, AMOUNT, bytes([index])), chain.holder


def verify_operation(chain, operation, starting):
    minted = AMOUNT if operation == "issue" else 0
    burned = AMOUNT if operation == "retire" else 0
    moved = AMOUNT if operation == "transfer" else 0
    assert chain.view("token_supply", TARGET) == starting["target_supply_before"] + minted - burned
    assert chain.view("balanceOf", chain.holder, TARGET) == starting["holder_before"] + minted - burned - moved
    assert chain.view("balanceOf", chain.receiver, TARGET) == starting["receiver_before"] + moved
    assert tuple(chain.view("readProject", 1)[4:]) == (
        starting["project_issued_before"] + minted, starting["project_retired_before"] + burned,
    )


def run_gas(run):
    samples = []
    environments = []
    for context in CONTEXTS:
        for load in run.config["gas_prepared_ids"]:
            for operation in OPERATIONS:
                identifier = f"T5-01-{context}-{load}-{operation}"
                with run.case(identifier, operation=operation, prepared_ids=load, context=context) as configuration:
                    chain = Chain(run, identifier)
                    starting = preparation(chain, load, context, operation)
                    options = {"accessList": access_list(chain, operation)} if context.endswith("prewarmed") else {}
                    environments.append({"case": identifier, "chain": chain.describe(), **starting, **options})
                    snapshot = chain.tester.take_snapshot()
                    for index in range(1, run.config["gas_repetitions"] + 1):
                        if index > 1:
                            chain.tester.revert_to_snapshot(snapshot)
                        with run.case(f"{identifier}-{index}", repetition=index) as outcome:
                            method, args, actor = operation_call(chain, operation, index)
                            receipt = chain.tx(method, args, actor, **options)
                            sample = {
                                "context": context, "prepared_ids": load, "operation": operation,
                                "repetition": index, "credits": AMOUNT, "gas_per_call": receipt.gasUsed,
                                "gas_per_credit": receipt.gasUsed / AMOUNT,
                                "transaction_hash": serial(receipt.transactionHash), "block_hash": serial(receipt.blockHash),
                                "receipt_status": receipt.status, "verified": False, **starting,
                            }
                            samples.append(sample)
                            verify_operation(chain, operation, starting)
                            sample["verified"] = True
                            outcome["gas"] = receipt.gasUsed
                    configuration["verified_calls"] = sum(
                        s["verified"] for s in samples if (s["context"], s["prepared_ids"], s["operation"])
                        == (context, load, operation)
                    )
                    assert configuration["verified_calls"] == run.config["gas_repetitions"]

    run.write_csv("T5-01_calls.csv", samples)
    run.write_json("T5-01_fixture_states.json", environments)
    groups = defaultdict(list)
    for sample in samples:
        if sample["verified"]:
            groups[sample["context"], sample["prepared_ids"], sample["operation"]].append(sample["gas_per_call"])
    summary = []
    for (context, load, operation), values in groups.items():
        baseline = groups.get((context, 1, operation))
        stats = t_summary(values)
        delta = (stats["median"] - median(baseline)) / median(baseline) * 100 if baseline else None
        summary.append({
            "context": context, "prepared_ids": load, "operation": operation, **stats,
            "mean_gas_per_credit": stats["mean"] / AMOUNT, "median_gas_per_credit": stats["median"] / AMOUNT,
            "median_delta_pct_vs_load_1": delta,
            "h4_within_25_pct": "" if operation == "transfer" or delta is None else
            abs(delta) <= run.config["gas_deviation_limit_pct"],
        })
    run.write_csv("T5-01_summary.csv", summary)
