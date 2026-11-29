"""
T6.2 - PostgreSQL robustness evaluation.

Uses the existing project and audit_log schema.
All test data is rolled back at the end.
Never prints database credentials.
"""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psycopg


OUT = Path("results/baseline/postgres_robustness.json")


def state(cur, project_id):
    cur.execute(
        "SELECT quota, issued, retired FROM project WHERE id=%s",
        (project_id,),
    )
    return tuple(cur.fetchone())


def audit_count(cur, project_id):
    cur.execute(
        "SELECT COUNT(*) FROM audit_log WHERE project_id=%s",
        (project_id,),
    )
    return cur.fetchone()[0]


def issue(cur, project_id, operation_id, amount):
    cur.execute(
        """
        UPDATE project
        SET issued = issued + %s
        WHERE id = %s
        RETURNING issued
        """,
        (amount, project_id),
    )

    if cur.fetchone() is None:
        raise ValueError("Project not found")

    cur.execute(
        """
        INSERT INTO audit_log
          (operation_id, project_id, actor, action, amount)
        VALUES (%s, %s, 'issuer', 'issue', %s)
        """,
        (operation_id, project_id, amount),
    )


def retire(cur, project_id, operation_id, amount):
    cur.execute(
        """
        UPDATE project
        SET retired = retired + %s
        WHERE id = %s
        RETURNING retired
        """,
        (amount, project_id),
    )

    if cur.fetchone() is None:
        raise ValueError("Project not found")

    cur.execute(
        """
        INSERT INTO audit_log
          (operation_id, project_id, actor, action, amount)
        VALUES (%s, %s, 'holder', 'retire', %s)
        """,
        (operation_id, project_id, amount),
    )


def expect_rejection(conn, cur, label, action):
    before = state(cur, PROJECT_ID)
    before_audit = audit_count(cur, PROJECT_ID)
    error = None

    try:
        # Nested transaction creates a SAVEPOINT.
        with conn.transaction():
            action()
    except Exception as exc:
        error = exc

    after = state(cur, PROJECT_ID)
    after_audit = audit_count(cur, PROJECT_ID)

    assert error is not None, f"{label}: unexpectedly accepted"
    assert after == before, f"{label}: project state changed"
    assert after_audit == before_audit, f"{label}: audit changed"

    print(f"[PASS] {label}: {type(error).__name__}")

    return {
        "test": label,
        "status": "passed",
        "exception": type(error).__name__,
        "state_unchanged": True,
        "audit_unchanged": True,
    }


def main():
    global PROJECT_ID

    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")

    PROJECT_ID = "T6-" + uuid.uuid4().hex
    results = []

    # Explicit transaction boundary, always rolled back.
    conn = psycopg.connect(url, autocommit=True)

    try:
        with conn.cursor() as cur:
            cur.execute("BEGIN")

            try:
                cur.execute(
                    "INSERT INTO project (id, quota) VALUES (%s, %s)",
                    (PROJECT_ID, 100),
                )

                # PG-05: Normal issuance.
                issue(cur, PROJECT_ID, "issue-" + PROJECT_ID, 60)
                assert state(cur, PROJECT_ID) == (100, 60, 0)
                assert audit_count(cur, PROJECT_ID) == 1

                print("[PASS] PG-05A valid issue")
                results.append(
                    {
                        "test": "PG-05A",
                        "status": "passed",
                    }
                )

                # PG-01: Duplicate operation ID.
                results.append(
                    expect_rejection(
                        conn,
                        cur,
                        "PG-01",
                        lambda: issue(
                            cur,
                            PROJECT_ID,
                            "issue-" + PROJECT_ID,
                            10,
                        ),
                    )
                )

                # PG-02: Issue beyond quota.
                results.append(
                    expect_rejection(
                        conn,
                        cur,
                        "PG-02",
                        lambda: issue(
                            cur,
                            PROJECT_ID,
                            "overissue-" + PROJECT_ID,
                            50,
                        ),
                    )
                )

                # PG-03: Retire beyond issued.
                results.append(
                    expect_rejection(
                        conn,
                        cur,
                        "PG-03",
                        lambda: retire(
                            cur,
                            PROJECT_ID,
                            "overretire-" + PROJECT_ID,
                            61,
                        ),
                    )
                )

                # PG-04: Simulate failure after state
                # and audit updates, before commit.
                def failing_issue():
                    issue(
                        cur,
                        PROJECT_ID,
                        "rollback-" + PROJECT_ID,
                        20,
                    )
                    raise RuntimeError("Simulated application failure")

                results.append(
                    expect_rejection(
                        conn,
                        cur,
                        "PG-04",
                        failing_issue,
                    )
                )

                # PG-05B: Valid retirement.
                retire(
                    cur,
                    PROJECT_ID,
                    "retire-" + PROJECT_ID,
                    20,
                )

                assert state(cur, PROJECT_ID) == (100, 60, 20)
                assert audit_count(cur, PROJECT_ID) == 2

                print("[PASS] PG-05B valid retirement")
                results.append(
                    {
                        "test": "PG-05B",
                        "status": "passed",
                    }
                )

                print("[PASS] Final accounting: 60 - 20 = 40")

            finally:
                # Preserve Berkeley baseline data.
                cur.execute("ROLLBACK")

            # Confirm temporary project did not persist.
            cur.execute(
                "SELECT COUNT(*) FROM project WHERE id=%s",
                (PROJECT_ID,),
            )

            assert cur.fetchone()[0] == 0
            print("[PASS] Test project removed by rollback")

    finally:
        conn.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "experiment": "T6.2",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tests": results,
        "passed": sum(row["status"] == "passed" for row in results),
        "temporary_data_rolled_back": True,
        "note": (
            "Tests database constraints and transaction "
            "atomicity, not concurrency or role security."
        ),
    }

    OUT.write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )

    print(f"Saved: {OUT}")
    print(f"PASSED: {payload['passed']}/{len(results)}")


if __name__ == "__main__":
    main()
