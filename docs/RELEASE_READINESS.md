# Chronos release-readiness and evidence ledger

## Scope

Chronos v0.4 is a standalone *research prototype* consisting of a local FastAPI console,
bitemporal SQLite storage, optional PostgreSQL observations, versioned Parquet interchange,
Polars analytical queries, simplified corporate actions, SEC companyfacts parsing and a separate
static-only fictional-data demonstration. It is not a commercial financial service.

## Acceptance checks

| Component | Verification | Qualification |
|---|---|---|
| SQLite historical queries | Differential tests and Hypothesis property tests | Record known_at is caller-supplied |
| PostgreSQL observations | Real disposable Postgres 16 in GitHub CI; compare to SQLite | No action storage, HA, migrations or public service |
| Parquet v2 import/export | Round-trip, schema rejection, exact Decimal tests | Explicit snapshots, not replicated live data |
| Polars analytics | Compare with SQLite/reference evaluator, plan explain | Snapshot freshness is caller responsibility |
| Corporate actions | Split/dividend/ticker/merger entitlement tests | No fractional-share rounding, tax or complete merger mechanics |
| SEC companyfacts | Synthetic SEC-shaped filing/amendment fixtures | Live network download not independently confirmed |
| Performance | Repeated synthetic benchmark workflow and JSON artifact | No real-data or production SLA |
| Dashboard | End-to-end FastAPI tests, JS syntax, wheel assets | Local-only; no account authentication |
| Public preview | Self-contained `site/index.html`, static security gate | Fictional numbers only, not a live API |

## Release security boundary

- Never bind the local FastAPI service to a public interface or host real client datasets.
- The GitHub Pages preview must serve only the `site/` directory. No Python, databases,
  secrets or request handlers should be deployed. Verify Pages workflow success and URL before advertising.
- SQL queries are parameterized and DSL grammar is fixed. Input and row limits still need
  a threat model and independent adversarial review before public API deployment.
- Postgres DSNs and SEC contact identifiers must be provided by an operator; do not commit them.
- `known_at` on SEC companyfacts uses end-of-filed-day UTC as a conservative proxy,
  not verified publication/dissemination timestamps.

## Outstanding production gates

1. Identity, authorization, tenant isolation, quotas, TLS, secret management and audited migrations.
2. Live SEC retrieval acceptance with operator-owned identifying User-Agent and provenance reconciliation.
3. Complete corporate-action economics, exchange calendars and identifier lifecycle mapping.
4. Repeatable real-world multi-host performance and recovery testing.
5. PostgreSQL corporate-action parity, cross-process cache invalidation and Parquet incremental updates.

Passing CI verifies the stated **research-lab scope only**. It does not mean production readiness.
