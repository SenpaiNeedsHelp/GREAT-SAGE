# Architecture

## Implemented pipeline

```text
local synthetic fixture
  -> top-level synthetic-metadata validation
  -> per-record validation
  -> existing domain normalisation
  -> exact legitimate-domain check
  -> candidate uniqueness by brand and canonical domain
  -> PostgreSQL candidates
  -> synthetic discovery events
  -> processing errors for malformed records
```

The importer reads local JSON only. Database settings require a loopback host;
the importer does not resolve domains, invoke dnstwist, or make external
requests. Candidate uniqueness is enforced both during import and by a database
constraint.

## Implemented modules

- `config`: load and validate local YAML configuration and enforce safety gates.
- `database`: validate local PostgreSQL environment variables and redact the
  password in settings representations.
- `discovery`, `enrichment`, `scoring`, and `web`: reserved package areas; no
  live collection, enrichment, scoring, or analyst interface is implemented.
- `storage.postgres`: persist synthetic candidates, discovery events, and
  processing errors transactionally.
- `migrations`: Alembic schema history for local PostgreSQL.
- `cli`: offline synthetic-fixture import command.

## Sprint boundaries

### Sprint 1

Configuration loading and safety validation, the candidate model, domain
normalisation/deduplication, synthetic fixture parsing, and unit tests.

### Sprint 2

The initial PostgreSQL model and migration, safe database configuration, and
the synthetic fixture ingestion pipeline. PostgreSQL persists only records
explicitly marked as synthetic; exact legitimate-domain matches are separately
flagged.

### Deferred

Advanced import-run auditing and fixture hashing, risk scoring, live discovery,
DNS/RDAP/Certificate Transparency enrichment, web capture, dashboards, and
machine learning.

### Prohibited until authorisation

Live collection and page capture remain disabled. Port scanning, service
enumeration, vulnerability scanning, exploit testing, authentication attempts,
form submission, CAPTCHA bypass, downloads, automated contact, and takedown
requests remain out of scope.

## Storage design

See [database-design.md](./database-design.md) for entities, constraints,
indexes, timestamps, malformed-record retention, and the safety boundary.

## Data separation

`data/fixtures/` contains clearly labelled synthetic examples. `data/raw/` and
`data/processed/` are reserved and ignored by Git; no live evidence is
collected or stored.
