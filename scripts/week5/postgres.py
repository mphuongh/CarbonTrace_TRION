"""Paired T1-01 cases on new PostgreSQL schemas and fresh local EVMs."""

import os
import re
import time

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from common import ROOT, Chain, key, t_summary

ROLES = {name: f"ctw5_{name}" for name in ("holder", "receiver", "issuer", "outsider")}
BASE_SCHEMA = ROOT / "baseline/schema.sql"
EXTENSION = ROOT / "scripts/week5/matched_baseline.sql"


def connect():
    dsn = os.environ.get("CARBONTRACE_COMPLETION_DATABASE", "")
    params = conninfo_to_dict(dsn)
    if (params.get("host"), params.get("port"), params.get("dbname"), params.get("user")) != (
        "127.0.0.1", "55433", "postgres", "carbontrace_local",
    ):
        raise RuntimeError("Expected the dedicated localhost Week 5 database on port 55433.")
    connection = psycopg.connect(dsn, autocommit=True, connect_timeout=5)
    directory = connection.execute("SHOW data_directory").fetchone()[0]
    from pathlib import Path
    if Path(directory).resolve() != (ROOT / ".build/experiment-completion/postgres").resolve():
        connection.close()
        raise RuntimeError("Refusing to write outside the dedicated experiment cluster.")
    return connection


class Registry:
    def __init__(self, connection, suffix, project, quota):
        self.connection = connection
        self.project = project
        self.schema = "w5_" + re.sub(r"[^a-zA-Z0-9_]", "_", suffix).lower()
        assert len(self.schema) <= 60
        schema = sql.Identifier(self.schema)
        with connection.transaction():
            for role in ROLES.values():
                if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():
                    connection.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
            connection.execute(sql.SQL("SET search_path TO {}, pg_catalog").format(schema))
            connection.execute(BASE_SCHEMA.read_text(encoding="utf-8"))
            connection.execute(EXTENSION.read_text(encoding="utf-8"))
            allowed = sql.SQL(", ").join(map(sql.Identifier, ROLES.values()))
            connection.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, allowed))
            connection.execute("REVOKE ALL ON FUNCTION apply_lifecycle(text,text,text,bigint) FROM PUBLIC")
            connection.execute(sql.SQL("GRANT EXECUTE ON FUNCTION apply_lifecycle(text,text,text,bigint) TO {}").format(allowed))
            connection.execute("INSERT INTO project(id, quota) VALUES (%s,%s)", (project, quota))
            for role in ("holder", "receiver"):
                connection.execute("INSERT INTO project_holder VALUES (%s,%s,0)", (project, ROLES[role]))

    def apply(self, operation, actor, amount, nonce):
        started = time.perf_counter()
        try:
            with self.connection.transaction():
                self.connection.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(ROLES[actor])))
                self.connection.execute("SELECT apply_lifecycle(%s,%s,%s,%s)",
                                        (self.project, operation, nonce, amount))
        except psycopg.Error as exc:
            if exc.sqlstate not in {"23505", "23514", "42501"}:
                raise
            return False, exc.sqlstate, (time.perf_counter() - started) * 1000
        return True, "", (time.perf_counter() - started) * 1000

    def state(self):
        issued, retired, quota = self.connection.execute(
            "SELECT issued,retired,quota FROM project WHERE id=%s", (self.project,)
        ).fetchone()
        holders = dict(self.connection.execute("SELECT holder,balance FROM project_holder").fetchall())
        events = self.connection.execute("SELECT action,amount,actor,operation_id FROM audit_log ORDER BY event_id").fetchall()
        return (issued, retired, quota, holders[ROLES["holder"]], holders[ROLES["receiver"]]), events


def evm_state(chain, pid, token):
    project = chain.view("readProject", pid)
    issued, retired, quota = project[4], project[5], project[3]
    owner = chain.view("balanceOf", chain.holder, token)
    receiver = chain.view("balanceOf", chain.receiver, token)
    assert 0 <= retired <= issued <= quota
    assert owner + receiver == issued - retired == chain.view("token_supply", token)
    return issued, retired, quota, owner, receiver


CASES = (
    ("unauthorized-issue", "issue", "outsider", 1, "unauthorized-issue", False),
    ("over-quota", "issue", "issuer", 101, "over-quota", False),
    ("zero-issue", "issue", "issuer", 0, "zero-issue", False),
    ("valid-issue", "issue", "issuer", 100, "issue-100", True),
    ("repeated-issue-key", "issue", "issuer", 1, "issue-100", False),
    ("valid-transfer", "transfer", "holder", 10, "move-10", True),
    ("unauthorized-transfer", "transfer", "outsider", 1, "move-denied", False),
    ("over-balance-transfer", "transfer", "holder", 91, "move-91", False),
    ("valid-retire", "retire", "holder", 35, "burn-35", True),
    ("over-retirement", "retire", "holder", 56, "burn-56", False),
    ("repeated-retire-key", "retire", "holder", 1, "burn-35", False),
    ("unauthorized-retire", "retire", "outsider", 1, "burn-denied", False),
)


def run_matched(run):
    input_path = ROOT / run.config["replay_input"]
    from common import read_csv
    source = read_csv(input_path)[0]
    project_id, token = source["canonical_key"], int(source["token_id"])
    pid = 1
    outputs = []
    repetitions = []
    run.write_json("T1-01_fixture.json", {"project_key": project_id, "token_id": token, "quota": 100,
                                         "note": "Source identity reused. The registered case amounts are synthetic."})
    with connect() as connection:
        for i in range(1, run.config["matched_repetitions"] + 1):
            setup = f"T1-01-{i}"
            with run.case(f"{setup}-setup") as setup_row:
                chain = Chain(run, setup)
                chain.project(pid, 100, bytes.fromhex(source["source_hash"]))
                registry = Registry(connection, f"{run.path.name}_{i}", project_id, 100)
                actors = {"holder": chain.holder, "receiver": chain.receiver,
                          "issuer": chain.admin, "outsider": chain.outsider}
                run.write_json(f"{setup}_environment.json", {
                    "evm": chain.describe(), "sql_version": connection.execute("SHOW server_version").fetchone()[0],
                    "schema": registry.schema, "database_roles": ROLES,
                })
                correct = 0
                for case_name, operation, actor, amount, nonce, expected in CASES:
                    label = f"{setup}-{case_name}"
                    with run.case(label, operation=operation, repetition=i, expected_accept=expected) as outcome:
                        before, audit_before = registry.state()
                        assert before == evm_state(chain, pid, token)
                        sql_ok, sql_state, sql_ms = registry.apply(operation, actor, amount, nonce)
                        replay = key(project_id, nonce)
                        if operation == "issue":
                            name, args = "issueCredits", (pid, token, amount, replay)
                        elif operation == "retire":
                            name, args = "retireCredits", (token, amount, replay)
                        else:
                            name, args = "safeTransferFrom", (chain.holder, chain.receiver, token, amount, b"")
                        receipt = chain.tx(name, args, actors[actor], expected=expected)
                        after, audit_after = registry.state()
                        chain_after = evm_state(chain, pid, token)
                        pair = {"case": label, "operation": operation, "actor": actor, "amount": amount,
                                "sql_accepted": sql_ok, "sqlstate": sql_state, "sql_ms": sql_ms,
                                "evm_accepted": receipt.status == 1, "evm_gas": receipt.gasUsed,
                                "sql_state": after, "evm_state": chain_after, "audit_rows": len(audit_after),
                                "receipt_events": len(receipt.logs), "correct": False}
                        outputs.append(pair)
                        assert sql_ok == expected and after == chain_after
                        assert len(audit_after) - len(audit_before) == int(expected)
                        if expected:
                            event = {"issue": "CreditsIssued", "retire": "CreditsRetired",
                                     "transfer": "TransferSingle"}[operation]
                            assert event in {chain.decode(log).event for log in receipt.logs}
                            assert audit_after[-1] == (operation, amount, ROLES[actor], nonce)
                        else:
                            assert before == after and audit_before == audit_after
                        correct += 1
                        pair["correct"] = True
                        outcome.update(sql_accepted=sql_ok, evm_accepted=receipt.status == 1)
                setup_row.update(pairs_correct=correct, pairs_required=len(CASES))
                repetitions.append(correct)
                assert correct == len(CASES) and evm_state(chain, pid, token)[0:2] == (100, 35)
    run.write_csv("T1-01_pairs.csv", outputs)
    if repetitions:
        run.write_csv("T1-01_summary.csv", [{"metric": "matched_cases", **t_summary(repetitions)}])
