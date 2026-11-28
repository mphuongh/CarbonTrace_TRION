# Berkeley mapping checklist — M0 (NOT VERIFIED)

Do not mark M0 completed until every entry is backed by a checked source column and unit documentation.

| Canonical field | Actual Berkeley sheet/column | Verified unit/type | Mapping / filtering rule |
|---|---|---|---|
| source_id | TBD | string | fixed `Berkeley:<snapshot>` |
| registry | TBD | string | keep exact registry |
| project_id | TBD | string | preserve leading zeros |
| vintage | TBD | year | mandatory for batch-per-vintage mode |
| unit | TBD | tonnes CO2 equivalent | confirm source definitions |
| issued | TBD | nonnegative integral tonne | verify gross/net/buffer |
| retired | TBD | nonnegative integral tonne | ensure same aggregation basis as issued |
| status | TBD | string | approved mapping of statuses |

A reviewer must sign off source checksum, actual header names, representative raw row and count differences in a mapping diff log. Do not treat unknown status or unit as valid.
