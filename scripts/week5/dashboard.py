"""T6 recorded local source-to-dashboard and denied-mint workflows."""

import hashlib
import json
import os
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from common import ROOT, Chain, key
from indexing import Index, ledger, verify
from postgres import Registry, connect
from replay import eligible_workbook_rows, normalize

HTML = ROOT / "scripts/week5/dashboard.html"
BROWSER_TEST = ROOT / "scripts/week5/verify_ui.cjs"


@contextmanager
def local_dashboard(view, deny=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, status, kind, body):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.respond(200, "text/html; charset=utf-8", HTML.read_bytes())
            elif self.path == "/state":
                self.respond(200, "application/json", json.dumps(view).encode())
            else:
                self.respond(404, "text/plain", b"Missing route")

        def do_POST(self):
            if self.path != "/fixture-denial" or deny is None:
                self.respond(404, "text/plain", b"Missing route")
                return
            try:
                deny()
            except Exception as exc:
                self.respond(500, "text/plain", repr(exc).encode())
            else:
                self.respond(200, "text/plain", b"Fixture completed")

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def tested_snapshot(chain, index, registry, token, expected):
    index.sync()
    checked = verify(chain, index)
    counts, _, _ = ledger(chain, index.logs)
    issued, retired = counts[token]["issued"], counts[token]["retired"]
    sql_state, events = registry.state()
    remaining = issued - retired
    assert (issued, retired) == expected == sql_state[:2]
    assert checked["exact_event_match"] and checked["supply_mismatches"] == 0
    assert remaining == sum(sql_state[3:]) == chain.view("token_supply", token)
    return {
        "project": registry.project, "issued": issued, "retired": retired, "remaining": remaining,
        "holder_status": "Matched", "source_status": "Matched",
    }, {"canonical": checked, "sql_state": sql_state, "sql_audit": events,
        "index": index.snapshot(), "display": {"issued": issued, "retired": retired, "remaining": remaining}}


def ui_case(run, connection, label, mode, berkeley_record):
    started = time.perf_counter()
    path = run.path / label
    path.mkdir()
    if mode == "allow":
        raw = row = berkeley_record
        source_hash = row["source_hash"]
        source_type = "Berkeley v2026-08 PROJECTS, verified eligible row"
    else:
        raw = {"source_id": "SYNTHETIC-T6", "registry": "DEMO", "project_id": label,
               "vintage": "2021", "unit": "tCO2e", "issued": "40", "retired": "0", "status": "Issued"}
        source_hash = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
        accepted, rejected = normalize([raw], source_hash)
        assert len(accepted) == 1 and not rejected
        row = accepted[0]
        source_type = "synthetic denial fixture"
    issued, retired = row["issued"], row["retired"]
    quota = issued if mode == "allow" else 100
    source_seconds = time.perf_counter() - started
    chain = Chain(run, label)
    token = int.from_bytes(chain.w3.keccak(text=row["canonical_key"]), "big")
    chain.project(1, quota, bytes.fromhex(source_hash))
    chain.issue(1, token, issued, "t6-issued")
    if mode == "allow":
        chain.retire(token, retired, "t6-retired")
    else:
        chain.transfer(token, 5)
    evm_seconds = time.perf_counter() - started - source_seconds
    registry = Registry(connection, f"{run.path.name}_{label}", row["canonical_key"], quota)
    assert registry.apply("issue", "issuer", issued, "t6-issued")[0]
    if mode == "allow":
        assert registry.apply("retire", "holder", retired, "t6-retired")[0]
    else:
        assert registry.apply("transfer", "holder", 5, "t6-transfer")[0]
    sql_seconds = time.perf_counter() - started - source_seconds - evm_seconds

    index = Index(chain)
    view, initial = tested_snapshot(chain, index, registry, token, (issued, retired))
    run.write_json(f"{label}/before.json", initial)
    run.write_json(f"{label}/record.json", {"raw": raw, "normalized": row, "token": token,
                                            "chain": chain.describe(), "data_origin": source_type})
    attempts = []

    def deny():
        assert mode == "deny" and not attempts
        replay = key("t6-denied")
        receipt = chain.tx("issueCredits", (1, token, 5, replay), chain.outsider, expected=False)
        assert not chain.view("used_replay_keys", replay)
        accepted, sqlstate, sql_ms = registry.apply("issue", "outsider", 5, "t6-denied")
        assert not accepted and sqlstate == "42501"
        refreshed, final = tested_snapshot(chain, index, registry, token, (issued, retired))
        assert refreshed == view and initial["sql_state"] == final["sql_state"]
        assert initial["sql_audit"] == final["sql_audit"]
        assert initial["index"]["logs"] == final["index"]["logs"]
        assert final["canonical"]["missing"] == final["canonical"]["extra"] == []
        view.update(refreshed)
        attempts.append(final)
        run.write_json(f"{label}/after.json", {"receipt": receipt, "verification": final,
                                               "sqlstate": sqlstate, "sql_ms": sql_ms})

    browser_started = time.perf_counter()
    reconcile_seconds = browser_started - started - source_seconds - evm_seconds - sql_seconds
    with local_dashboard(view, deny if mode == "deny" else None) as url:
        result = subprocess.run(
            ["node", str(BROWSER_TEST), url, str(path.resolve()), mode, str(issued), str(retired), str(issued - retired)],
            check=False, text=True, capture_output=True, timeout=45,
            env={**os.environ, "WEEK5_BROWSER": os.environ["WEEK5_BROWSER"]},
        )
    run.write_json(f"{label}/browser.json", {"stdout": result.stdout, "stderr": result.stderr,
                                             "returncode": result.returncode})
    assert result.returncode == 0, result.stderr
    assert len(attempts) == int(mode == "deny")
    return {**view, "source_seconds": source_seconds, "evm_seconds": evm_seconds,
            "sql_seconds": sql_seconds, "reconcile_seconds": reconcile_seconds,
            "browser_seconds": time.perf_counter() - browser_started}


def run_ui(run):
    started = time.perf_counter()
    berkeley_record = eligible_workbook_rows(run)[0]
    run.write_json("workbook_scan.json", {"scope": "once per cohort before the case timers",
                                         "seconds": time.perf_counter() - started})
    with connect() as connection:
        for i in range(1, run.config["ui_repetitions"] + 1):
            for mode, case in (("allow", "T6-01"), ("deny", "T6-02")):
                label = f"{case}-{i}"
                with run.case(label, repetition=i) as outcome:
                    display = ui_case(run, connection, label, mode, berkeley_record)
                    outcome.update(**display)
