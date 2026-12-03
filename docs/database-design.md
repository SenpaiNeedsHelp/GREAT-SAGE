# PostgreSQL data model

The initial schema stores one configured brand, canonical candidate domains,
their synthetic fixture records, and malformed-record diagnostics. It does not
store credentials or live-analysis results.

## Entities and relationships

```text
brands 1 ─── * candidates 1 ─── * discovery_events
                                  processing_errors (independent)
```

All primary keys are PostgreSQL-generated `BIGINT IDENTITY` values. Foreign
keys use `ON DELETE RESTRICT` so deleting a parent cannot silently cascade
through evidence records.

### `brands`

- `id`: generated primary key.
- `name`, `primary_domain`: required; the canonical primary domain is lowercase
  and unique.
- `project_mode`: required; constrained to `development` or `authorised-live`.
- `live_collection_authorised`, `real_domain_configured`: required safety
  indicators, false for the development fixture brand.
- `created_at`, `updated_at`: required `TIMESTAMPTZ`, defaulting to current
  database time.

### `candidates`

- `id`: generated primary key; `brand_id` references `brands.id`.
- `canonical_domain`, `display_domain`, `unicode_domain`, `punycode_domain`:
  required representations. Canonical and punycode values use lowercase
  canonical form.
- `is_legitimate`, `is_synthetic`: required flags. A row imported from a
  synthetic fixture is always marked synthetic, including the reserved
  legitimate-domain example.
- `first_seen_at`, `last_seen_at`, `created_at`, `updated_at`: required
  `TIMESTAMPTZ` values; the observed range must be ordered.
- Unique constraint on `(brand_id, canonical_domain)` is the authoritative
  deduplication rule. Case variants, IDNA equivalents, and one trailing DNS dot
  therefore map to one candidate per brand.
- Indexes: `canonical_domain`, `first_seen_at`.

### `discovery_events`

- `id`: generated primary key; `candidate_id` references `candidates.id`.
- `source`: constrained to `synthetic_fixture` in this sprint.
- `permutation_type`: optional fixture metadata.
- `discovered_at`, `created_at`: required `TIMESTAMPTZ` values.
- `raw_record`: required PostgreSQL `JSONB` copy of the original valid fixture
  record.
- `is_synthetic`: required and constrained true for this sprint.
- Indexes: `source`, `discovered_at`.

### `processing_errors`

- `id`: generated primary key.
- `source`: constrained to `synthetic_fixture`.
- `raw_record`: nullable PostgreSQL `JSONB`; valid JSON fixture values are
  retained for malformed records.
- `error_code`, `error_message`, `processing_stage`, `occurred_at`: required;
  messages describe validation failures without including credential values.
- Indexes: `occurred_at`, `processing_stage`.

## Timestamp policy

Application timestamps are timezone-aware UTC instants. PostgreSQL
`TIMESTAMPTZ` stores the instant and renders it in the connection's timezone;
the importer normalizes fixture timestamps to UTC before insertion. Database
defaults also use `CURRENT_TIMESTAMP`.

## Malformed records and import behavior

Each record is validated independently. Invalid records are stored in
`processing_errors` with their original JSON value, a stable error code,
validation reason, processing stage, and database-generated UTC timestamp.
Valid records continue through the same transaction. A fatal database error
rolls the whole import back.

Repeated canonical domains in one fixture reuse the candidate row, while each
valid source record receives its own discovery event. Advanced import-run
tracking and fixture hashing are deferred.

## Safety boundary

The fixture importer accepts only a local JSON file with
`metadata.synthetic: true`, a development-mode brand configuration, and a
loopback database host. It does not resolve or contact any domain. Network
collection sources and live-analysis fields are intentionally absent.
