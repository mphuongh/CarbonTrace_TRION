"""Read saved evidence and independently check the Week 5 manuscript's results."""

import ast
from collections import Counter, defaultdict
import csv
import gzip
import json
from math import isclose
from pathlib import Path
from statistics import mean, median, stdev
import sys
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
COMPLETION = RESULTS / "completion"
QUANTITIES = ("issued", "retired", "remaining")


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def document(path):
    return json.loads(path.read_text(encoding="utf-8"))


def journals(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def number(value):
    return int(value, 0) if isinstance(value, str) else int(value)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def h1():
    pairs = csv_rows(COMPLETION / "paired-001/T1-01_pairs.csv")
    counts = Counter((r["case"].split("-")[2], r["evm_accepted"]) for r in pairs)
    require(counts == {(str(run), result): n for run in range(1, 4)
                       for result, n in (("True", 3), ("False", 9))}, "paired counts")
    states = defaultdict(lambda: (0, 0, 100, 0, 0))
    audit_counts = Counter()
    for r in pairs:
        run = r["case"].split("-")[2]
        sql, evm = (ast.literal_eval(r[f"{kind}_state"]) for kind in ("sql", "evm"))
        accepted = r["evm_accepted"] == "True"
        audit_counts[run] += accepted
        require(r["sql_accepted"] == r["evm_accepted"] and r["correct"] == "True"
                and sql == evm and 0 <= sql[1] <= sql[0] <= sql[2]
                and sql[0] - sql[1] == sum(sql[3:])
                and int(r["audit_rows"]) == audit_counts[run]
                and (int(r["receipt_events"]) > 0) == accepted
                and (accepted or states[run] == sql), r["case"])
        states[run] = sql
    require(all((s[0], s[1], s[0] - s[1]) == (100, 35, 65) for s in states.values()),
            "paired final quantities")
    run = COMPLETION / "h1-001"
    cases = csv_rows(run / "cases.csv")
    require(all(r["status"] == "passed" for r in cases), "functional case failure")
    require(Counter(r["case"].split("-")[1] for r in cases if r["case"].startswith("T3-"))
            .keys() == set(f"{i:02}" for i in range(1, 8))
            and sum(r["case"].startswith("T3-") for r in cases) == 31, "T3 coverage")
    deterministic = [r for r in cases if r["case"].startswith("T4-")
                     and "generated" not in r["case"]]
    require(len(deterministic) == 5 and
            {r["case"].split("-")[1] for r in deterministic} ==
            {f"{i:02}" for i in range(1, 6)}, "T4 deterministic coverage")
    require(next(r for r in deterministic if r["case"].startswith("T4-05"))
            ["external_digest_mismatch"] == "True", "authorized verifier source discrepancy")
    boundary = csv_rows(COMPLETION / "boundaries-001/cases.csv")
    require(len([r for r in boundary if r["case"].startswith("T3-")]) == 6
            and all(r["status"] == "passed" for r in boundary), "boundary cases")
    receipts = {}
    for entry in journals(run / "receipts.jsonl"):
        receipt = entry["receipt"]
        receipts[entry["case"], receipt["transactionHash"]] = receipt
    generated = [r for r in cases if "generated" in r["case"]]
    require(Counter((r["rule"], r["expected_accept"]) for r in generated) ==
            {("authorization", "False"): 200, ("quota", "False"): 185,
             ("quota", "True"): 15, ("retirement", "False"): 147,
             ("retirement", "True"): 53, ("", ""): 20}, "generated counts")
    for r in generated:
        receipt = receipts[r["case"], r["tx_hash"]]
        require(r["rule"] or r["case"].startswith("T4-02-generated-"), "replay fixture")
        accepted = r["expected_accept"] == "True"
        require(receipt["status"] == int(accepted) == int(r["receipt_status"])
                and (accepted or r["unchanged"] == "True" and not receipt["logs"]),
                r["case"])
    print("  H1 supported | 36 pairs (9 accepted, 27 rejected), 31 + 6 T3,")
    print("  600 generated rule cases (68 accepted, 532 rejected), 20 replay rejections.")


def replay(source, project_rows):
    require(len(source) == len(project_rows) == 100, "replay row count")
    expected = {(r["registry"], r["project_id"], r["token_id"]): r for r in source}
    for r in project_rows:
        s = expected.pop((r["registry"], r["project_id"], r["token_id"]))
        for metric in QUANTITIES:
            column = "chain_supply" if metric == "remaining" else f"chain_{metric}"
            require(s[metric] == r[f"source_{metric}"] == r[f"event_{metric}"] == r[column],
                    (r["project_id"], metric))
        require(int(r["event_issued"]) - int(r["event_retired"]) ==
                int(r["chain_supply"]) == int(r["chain_holder_sum"])
                and all(v == "True" for k, v in r.items() if k.endswith("_match") or k == "exact"),
                r["project_id"])
    return tuple(sum(int(r[m]) for r in source) for m in QUANTITIES)


def replay_logs(source, index):
    transfer_single = "0xc3d58168c5ae7397731d063d5bbf3d657854427343f4c083240f7aacaa2d0f62"
    issued, retired = Counter(), Counter()
    blocks = {b["hash"] for b in index["blocks"]}
    require(len(log_keys(index["logs"])) == len(index["logs"]), "duplicate replay events")
    for r in index["logs"]:
        require(r["blockHash"] in blocks, "noncanonical replay log")
        if r["topics"][0] == transfer_single:
            data = r["data"][2:]
            require(len(data) == 128, "invalid transfer payload")
            token, amount = int(data[:64], 16), int(data[64:], 16)
            sender, receiver = map(number, r["topics"][2:])
            require((sender == 0) != (receiver == 0), "unexpected replay transfer")
            (issued if sender == 0 else retired)[token] += amount
    for row in source:
        token = int(row["token_id"])
        require(issued.pop(token, 0) == int(row["issued"]) and
                retired.pop(token, 0) == int(row["retired"]), row["project_id"])
    require(not issued and not retired, "extra replay tokens")


def h2():
    source = csv_rows(ROOT / "data/processed/berkeley_replay_manifest.csv")
    require(Counter(r["registry"] for r in source) == {"ACR": 100}, "ACR roster")
    run = COMPLETION / "h2-001"
    results = []
    for i in range(1, 4):
        trial = run / f"T1-02-{i}"
        results.append(replay(source, csv_rows(trial / "projects.csv")))
        replay_logs(source, document(trial / "canonical_index.json"))
    expected = (51958796, 31450405, 20508391)
    require(results == [expected] * 3 and all(stdev(col) == 0 for col in zip(*results)),
            "replay totals and spread")
    sql = csv_rows(RESULTS / "baseline/berkeley_operations.csv")
    by_key = {r["canonical_key"]: tuple(r[m] for m in QUANTITIES) for r in source}
    require(len(sql) == 100 and {r["project_id"]: tuple(r[m] for m in QUANTITIES)
                                 for r in sql} == by_key, "historical PostgreSQL replay")
    table = csv_rows(RESULTS / "tables/T6_postgres_blockchain_consistency.csv")
    require([int(r["postgresql"]) for r in table] == [100, *expected] and
            all(r["postgresql"] == r["blockchain_erc1155"] for r in table), "legacy totals")
    mixed = COMPLETION / "extra-001/mixed-berkeley-sensitivity"
    mixed_source = csv_rows(mixed / "input.csv")
    require(Counter(r["registry"] for r in mixed_source) == {"ACR": 50, "CAR": 50},
            "mixed roster")
    require(replay(mixed_source, csv_rows(mixed / "projects.csv")) ==
            (49115875, 30765495, 18350380), "mixed replay")
    replay_logs(mixed_source, document(mixed / "canonical_index.json"))
    print(f"  H2 supported | 3 × 100 exact ACR rows, totals {expected}, SD 0.")
    print("  Historical SQL agrees for 100 rows. Separate 50 ACR + 50 CAR all exact.")


def log_keys(logs):
    return {(r["blockHash"], r["transactionHash"], r["logIndex"]) for r in logs}


def check_canonical(proof, n):
    require(proof["canonical_logs"] == proof["indexed_logs"] == n
            and proof["exact_event_match"] and not proof["missing"] and not proof["extra"]
            and proof["supply_mismatches"] == 0, "canonical event completeness")
    require(proof["supply_checks"], "missing supply checks")
    for check in proof["supply_checks"]:
        holders = check["holder_checks"].values()
        require(all(h["actual"] == h["indexed"] for h in holders) and
                sum(h["actual"] for h in holders) == check["chain_holder_sum"] ==
                check["indexed_holder_sum"] == check["token_supply"] ==
                check["event_issued"] - check["event_retired"], "holder reconciliation")


def h3():
    run = COMPLETION / "h3-004"
    for i in range(1, 4):
        for condition in ("original", "shuffled", "duplicated"):
            restart = document(run / f"T2-01-{i}-{condition}/restarted.json")
            require(len(log_keys(restart["index"]["logs"])) == 9, "restart logs")
            check_canonical(restart["verification"], 9)
        branch = run / f"T2-03-{i}"
        proof = document(branch / "checks.json")
        old, new = proof["old_blocks"], proof["replacement"]
        require(len(old) == len(new) == 2, "replacement depth")
        require(old[0]["parent"] == new[0]["parent"] and
                all(chain[1]["parent"] == chain[0]["hash"] for chain in (old, new)) and
                all(a["number"] == b["number"] == proof["common_ancestor"] + depth and
                    a["hash"] != b["hash"] for depth, (a, b) in
                    enumerate(zip(old, new), 1)), "competing branch hashes")
        original = log_keys(document(branch / "original.json")["logs"])
        recovered = log_keys(document(branch / "recovered.json")["logs"])
        require(len(original) == len(recovered) == 11 and len(original - recovered) == 4
                and {key[0] for key in original - recovered} == {b["hash"] for b in old}
                and all(key[0] not in {b["hash"] for b in old} for key in recovered)
                and proof["orphan_receipt_absent"], "orphan removal")
        check_canonical(proof["canonical_checks"], 11)
    omitted = document(run / "T4-06-omitted-page/checks.json")
    require(len(omitted["before"]["missing"]) == 2
            and omitted["before"]["supply_mismatches"] == 1, "omitted page detection")
    check_canonical(omitted["after"], 9)
    print("  H3 supported | 9 restores, 3 two-block replacements, 4 removed / 0 retained")
    print("  orphan logs and 11/11 canonical logs per replacement. No balance mismatches.")


def h4():
    run = COMPLETION / "h4-001"
    groups = defaultdict(list)
    receipts = {}
    for entry in journals(run / "receipts.jsonl"):
        r = entry["receipt"]
        receipts[entry["chain"], r["blockHash"], r["transactionHash"]] = r
    calls = csv_rows(run / "T5-01_calls.csv")
    for row in calls:
        context, load, op = (row[k] for k in ("context", "prepared_ids", "operation"))
        r = receipts[f"T5-01-{context}-{load}-{op}", row["block_hash"], row["transaction_hash"]]
        require(r["status"] == 1 and row["verified"] == "True" and int(row["credits"]) == 3
                and r["gasUsed"] == int(row["gas_per_call"])
                and isclose(r["gasUsed"] / 3, float(row["gas_per_credit"])), row)
        groups[context, load, op].append(r["gasUsed"])
    require(len(calls) == 270 and len(groups) == 27 and
            len({(r["context"], r["prepared_ids"], r["operation"], r["transaction_hash"])
                 for r in calls}) == 270, "H4 transaction count and distinct inputs")
    expected = {
        "fresh_target_cold": (171705.8, 85931.8, 56078),
        "populated_target_cold": (80344.8, 68831.8, 38978),
        "populated_target_prewarmed": (82544.8, 71031.8, 41178),
    }
    stats = {(r["context"], r["prepared_ids"], r["operation"]): r for r in
             csv_rows(COMPLETION / "analysis-002/H4_gas_statistics.csv")}
    for key, values in groups.items():
        context, load, op = key
        center, spread = mean(values), stdev(values)
        archived = stats[key]
        radius = 2.2621571628540993 * spread / len(values) ** 0.5
        change = abs(median(values) / median(groups[context, "1", op]) - 1) * 100
        require(len(values) == int(archived["n"]) == 10 and
                center == expected[context][("issue", "retire", "transfer").index(op)] and
                round(spread, 1) == (0 if op == "transfer" else 3.8) and change == 0
                and isclose(center, float(archived["mean"])) and
                isclose(spread, float(archived["sample_sd"])) and
                median(values) == float(archived["median"]) and
                isclose(center - radius, float(archived["95_ci_low"])) and
                isclose(center + radius, float(archived["95_ci_high"])), key)
    for op in ("issue", "retire", "transfer"):
        require(mean(groups["populated_target_prewarmed", "1", op]) -
                mean(groups["populated_target_cold", "1", op]) == 2200, "access-list premium")
    print("  H4 supported | 270 successful calls, 10 per cell. Mean, sample SD and 95%")
    print("  intervals agree. Maximum median mint/retirement deviation 0% (limit 25%).")


def lifecycle():
    run = COMPLETION / "lifecycle-001"
    transactions = csv_rows(run / "transactions.csv")
    txs = {(r["design"], int(r["credits"]), r["transaction_hash"]): r for r in transactions}
    seen = set()
    buckets = defaultdict(list)
    blocks = defaultdict(list)
    nft_events = defaultdict(set)
    transfer_topic = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
    for entry in journals(run / "receipts.jsonl.gz"):
        op = entry["operation"]
        if op not in ("issue", "transfer", "retire"):
            continue
        _, _, design, size = entry["chain"].split("-")
        r = entry["receipt"]
        key = design, int(size), r["transactionHash"]
        t = txs[key]
        gas = number(r["gasUsed"])
        require(key not in seen and number(r["status"]) == int(t["receipt_status"]) == 1
                and gas == int(t["gas_used"]) and op == t["operation"]
                and number(r["blockNumber"]) == int(t["block_number"])
                and r["blockHash"] == t["block_hash"], key)
        seen.add(key)
        buckets[design, int(size), op].append(gas)
        blocks[design, int(size), op, r["blockHash"]].append(gas)
        if design == "ERC721" and int(size) == 10000:
            logs = [log["topics"] for log in r["logs"] if log["topics"][0] == transfer_topic]
            require(len(logs) == 1 and len(logs[0]) == 4, "NFT transfer log cardinality")
            _, sender, receiver, token = logs[0]
            account_pattern = {"issue": (True, False), "transfer": (False, False),
                               "retire": (False, True)}
            require((number(sender) == 0, number(receiver) == 0) == account_pattern[op],
                    "NFT event direction")
            nft_events[op].add(number(token))
    require(len(seen) == len(txs) == len(transactions) and len(buckets) == 27,
            "receipt coverage")
    require(tuple(map(len, nft_events.values())) == (10000,) * 3 and
            len({frozenset(ids) for ids in nft_events.values()}) == 1, "NFT token identity")
    block_rows = csv_rows(run / "blocks.csv")
    require(len(blocks) == len(block_rows), "block coverage")
    nft_blocks = []
    for row in block_rows:
        key = row["design"], int(row["credits"]), row["operation"], row["hash"]
        gas_values = blocks.pop(key)
        require(len(gas_values) == int(row["tx_count"])
                and sum(gas_values) == int(row["gas_used"]) <= int(row["gas_limit"]) == 30029122,
                key)
        if key[:2] == ("ERC721", 10000):
            nft_blocks.append(sum(gas_values))
    require(len(nft_blocks) == 300 and max(nft_blocks) == 11184956, "NFT block workload")
    archived = csv_rows(run / "lifecycle_operations.csv")
    require(len(archived) == 27 and all(
        int(r["total_gas"]) == sum(buckets[r["design"], int(r["credits"]), r["operation"]])
        and int(r["transactions"]) == len(buckets[r["design"], int(r["credits"]), r["operation"]])
        for r in archived), "archived operation totals")
    cases = [r for r in csv_rows(run / "cases.csv") if r["design"]]
    require(len(cases) == 9 and all(r["status"] == "passed" and
            r["verified_lifecycle"] == "True" for r in cases), "state verification cases")
    large = {
        "ERC1155": (171707, 51135, 76345),
        "ERC721": (1115108900, 292429532, 605427568),
        "ERC20_RANGE": (265081, 73853, 120634),
    }
    for design, gas in large.items():
        ops = [buckets[design, 10000, op] for op in ("issue", "transfer", "retire")]
        require(tuple(map(sum, ops)) == gas and all(
            len(values) == (10000 if design == "ERC721" else 1) for values in ops), design)
        print(f"  {design:<12} 10,000 credits | {gas} = {sum(gas)} gas")
    historical = defaultdict(list)
    for row in csv_rows(RESULTS / "evaluation/cross_design/repeated/transaction_gas.csv"):
        require(row["status"] == "success", "historical transaction")
        historical[row["design"], int(row["credits"]), int(row["repetition"]),
                   row["operation"]].append(int(row["gas_used"]))
    for row in csv_rows(RESULTS / "evaluation/cross_design/repeated/run_totals.csv"):
        key = row["design"], int(row["credits"]), int(row["repetition"]), row["operation"]
        require(sum(historical[key]) == int(row["total_gas"])
                and len(historical[key]) == int(row["tx_count"]), key)
    actual = {("ERC1155", 1): 299151, ("ERC721", 1): 269693, ("ERC20_RANGE", 1): 459532,
              ("ERC1155", 100): 299163, ("ERC721", 100): 20197460, ("ERC20_RANGE", 100): 459532}
    for (design, size), total in actual.items():
        operations = ("issue", "transfer", "retire")
        repeats = [sum(sum(historical[design, size, trial, op]) for op in operations)
                   for trial in range(1, 6)]
        require(mean(repeats) == total and stdev(repeats) == 0
                and sum(sum(buckets[design, size, op]) for op in operations) == total,
                (design, size))
    batch, nft, serial = (actual[d, 100] for d in large)
    require([round(100 * (1 - batch / baseline), 2) for baseline in (nft, serial)] ==
            [98.52, 34.90] and [f"{gas * 2 / 10**9:.9f}" for gas in (batch, nft, serial)] ==
            ["0.000598326", "0.040394920", "0.000919064"], "gas savings and price scenario")
    prior = csv_rows(RESULTS / "tables/T5_block_gas_feasibility.csv")
    projected = [int(r["total_gas"]) for r in prior if r["design"] == "ERC721" and
                 r["evidence_status"] == "projected_from_N100"]
    require(len(projected) == 3 and sum(projected) == 2019746000 and
            round(100 * (1 - sum(large["ERC721"]) / sum(projected)), 3) == 0.336
            and 21000 * sum(map(len, (buckets["ERC721", 10000, op]
                                      for op in ("issue", "transfer", "retire")))) == 630000000,
            "projection and intrinsic floor")
    print("  Historical n=5 per design/size: SD 0, exact agreement with Anvil at 1/100.")
    print("  NFT runs 30,000 transactions across 300 blocks, peak 11,184,956 gas.")
    print("  Historical 2,019,746,000 projection is 0.336% above measured relative to projection.")


def supporting():
    ui = COMPLETION / "ui-002"
    cases = csv_rows(ui / "cases.csv")
    for kind, expected, summary in (("T6-01", (7984006, 17666, 7966340), (3.901, 2.046)),
                                    ("T6-02", (40, 0, 40), (3.201, 0.465))):
        rows = [r for r in cases if r["case"].startswith(kind)]
        times = []
        require(len(rows) == 3, kind)
        for row in rows:
            run = ui / row["case"]
            before = document(run / "before.json")
            browser = document(run / "browser.json")
            observed = json.loads(browser["stdout"])
            require(browser["returncode"] == 0 and not observed["page_errors"] and
                    tuple(int(observed["before"][m]) for m in QUANTITIES) == expected and
                    tuple(int(before["display"][m]) for m in QUANTITIES) == expected,
                    "browser output")
            require(row["status"] == "passed" and tuple(int(row[m]) for m in QUANTITIES) ==
                    expected, row["case"])
            times.append(float(row["elapsed_seconds"]))
            if kind == "T6-02":
                after = document(run / "after.json")
                v = after["verification"]
                require(after["receipt"]["status"] == 0 and not after["receipt"]["logs"]
                        and after["sqlstate"] == "42501", row["case"])
                check_canonical(v["canonical"], 5)
                require(before["sql_state"] == v["sql_state"] and
                        before["sql_audit"] == v["sql_audit"] and
                        before["index"]["logs"] == v["index"]["logs"] and
                        observed["before"] == observed["after"],
                        "denied call accounting unchanged")
            else:
                check_canonical(before["canonical"], before["canonical"]["canonical_logs"])
        require((round(mean(times), 3), round(stdev(times), 3)) == summary, (kind, times))
    extra = csv_rows(COMPLETION / "extra-001/cases.csv")
    require([(r["accepted"], r["rejected"], r["reasons"]) for r in extra
             if r["source_type"] == "synthetic" and r["status"] == "passed"] ==
            [("1", "0", ""), ("0", "1", "E04"), ("1", "1", "E07")], "T7 schema cases")
    for xml, n in (("T7_ablation_tests.xml", 3), ("T5_all_stress_tests.xml", 4),
                   ("T4_traceability_tests.xml", 3)):
        cases = ET.parse(RESULTS / "raw" / xml).findall(".//testcase")
        require(len(cases) == n and all(all(child.tag in ("system-out", "system-err")
                                           for child in t) for t in cases), xml)
    ablation = csv_rows(RESULTS / "tables/T7_ablation_results.csv")
    require(len(ablation) == 3 and all(r["baseline_behavior"].endswith("rejected") and
                r["ablation_behavior"].endswith("accepted") and r["test_status"] == "passed"
                for r in ablation), "ablation outcome")
    batch = next(r for r in csv_rows(RESULTS / "evaluation/gas_benchmark_comparison_1_10_100.csv")
                 if r["batch_size"] == "100")
    require(round(100 * (1 - int(batch["batch_total_gas"]) / int(batch["single_total_gas"])), 2)
            == float(batch["saving_percent"]) == 47.28, "legacy batch saving")
    stress = next(r for r in csv_rows(RESULTS / "tables/T5_stress_test_results.csv")
                  if r["test_id"] == "ST-03")
    require(stress["input"] == "declared=30029123; block_limit=30029122" and
            stress["status"] == "passed" and stress["state_unchanged"] == "true", "stress cap")
    print("  T6 durations are 3.901 ± 2.046 s and 3.201 ± 0.465 s (n=3 each).")
    print("  T6 denial, three T7 schema fixtures, XML tests, ablations, stress and batching agree.")


def main():
    failed = False
    for label, check in (("H1 functional and paired SQL", h1), ("H2 source replays", h2),
                         ("H3 branch proof", h3), ("H4 matched gas", h4),
                         ("Lifecycle and cross-design comparisons", lifecycle),
                         ("Supplemental evidence", supporting)):
        try:
            check()
        except (ValueError, KeyError, OSError, TypeError, StopIteration) as error:
            print(f"FAIL {label}: {error}")
            failed = True
        else:
            print(f"PASS {label}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
