from pathlib import Path
from openpyxl import load_workbook
from eth_utils import keccak
from decimal import Decimal, InvalidOperation
from collections import Counter
import hashlib
import json
import csv

SOURCE = Path("data/raw/Voluntary-Registry-Offsets-Database--v2026-08.xlsx")
OUTPUT = Path("data/processed")
OUTPUT.mkdir(parents=True, exist_ok=True)

MAX_PROJECTS = 100

# Pre-registered project-level aggregate replay policy.
# Permitted statuses require explicit review before changing.
ALLOWED_STATUSES = {
    "Completed",
    "Active: Registered",
}


def clean(value):
    return str(value).strip() if value is not None else ""


def to_integer(value):
    try:
        x = Decimal(str(value))
        if not x.is_finite() or x != x.to_integral_value():
            return None
        return int(x)
    except (InvalidOperation, ValueError, TypeError):
        return None


source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()

wb = load_workbook(SOURCE, read_only=True, data_only=True)
ws = wb["PROJECTS"]

accepted = []
rejected = []
seen_keys = set()
seen_tokens = {}

for excel_row, row in enumerate(
    ws.iter_rows(
        min_row=5,
        min_col=1,
        max_col=23,
        values_only=True,
    ),
    start=5,
):
    project_id = clean(row[0])
    registry = clean(row[2])
    status = clean(row[4])

    issued = to_integer(row[15])
    retired = to_integer(row[16])
    remaining = to_integer(row[17])
    vintage = to_integer(row[22])

    reason = None

    if not project_id or not registry:
        reason = "E01"
    elif issued is None or retired is None or remaining is None:
        reason = "E04_OR_E08"
    elif issued < 0 or retired < 0:
        reason = "E05"
    elif issued == 0:
        reason = "E06"
    elif retired > issued:
        reason = "E03"
    elif remaining != issued - retired:
        reason = "E12_REMAINING_MISMATCH"
    elif vintage is None or not 1990 <= vintage <= 2026:
        reason = "E09"
    elif status not in ALLOWED_STATUSES:
        reason = "E10"

    key = f"berkeley-v2026-08|{registry}|{project_id}"

    if reason is None and key in seen_keys:
        reason = "E07"

    token_id = int.from_bytes(keccak(text=key), "big")

    if reason is None and token_id in seen_tokens:
        if seen_tokens[token_id] != key:
            reason = "E11"

    if reason:
        rejected.append(
            {
                "excel_row": excel_row,
                "project_id": project_id,
                "registry": registry,
                "reason": reason,
            }
        )
        continue

    seen_keys.add(key)
    seen_tokens[token_id] = key

    accepted.append(
        {
            "source_id": "berkeley-v2026-08",
            "registry": registry,
            "project_id": project_id,
            "canonical_key": key,
            "token_id": str(token_id),
            "vintage": vintage,
            "status": status,
            "issued": issued,
            "retired": retired,
            "remaining": remaining,
            "unit": "tCO2e",
            "source_hash": source_hash,
        }
    )

wb.close()

accepted.sort(
    key=lambda r: (
        r["source_id"],
        r["registry"],
        r["project_id"],
    )
)

selected = accepted[:MAX_PROJECTS]


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


write_csv(
    OUTPUT / "berkeley_replay_manifest.csv",
    selected,
    [
        "source_id",
        "registry",
        "project_id",
        "canonical_key",
        "token_id",
        "vintage",
        "status",
        "issued",
        "retired",
        "remaining",
        "unit",
        "source_hash",
    ],
)

write_csv(
    OUTPUT / "berkeley_rejected_manifest.csv",
    rejected,
    ["excel_row", "project_id", "registry", "reason"],
)

summary = {
    "source": SOURCE.name,
    "source_sha256": source_hash,
    "source_sheet": "PROJECTS",
    "header_row": 4,
    "mode": "project-level aggregate reconstruction",
    "selected_count": len(selected),
    "eligible_total": len(accepted),
    "rejected_total": len(rejected),
    "rejection_reasons": dict(sorted(Counter(r["reason"] for r in rejected).items())),
    "unit_assumption": "1 nominal credit = 1 tCO2e",
    "status_policy": sorted(ALLOWED_STATUSES),
    "note": "Excluded and unselected records are not replayed.",
}

with open(
    OUTPUT / "berkeley_eligibility_summary.json",
    "w",
    encoding="utf-8",
) as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)

print(json.dumps(summary, indent=2, ensure_ascii=False))
print("\nManifest:", OUTPUT / "berkeley_replay_manifest.csv")
print("Rejected:", OUTPUT / "berkeley_rejected_manifest.csv")
