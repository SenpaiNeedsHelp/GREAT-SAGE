# Architecture

## Intended modules

- `config`: load and validate local YAML configuration and enforce safety gates.
- `discovery`: future authorised candidate discovery.
- `enrichment`: future authorised, rate-limited data enrichment.
- `scoring`: future explainable prioritisation.
- `storage`: future persistence, with PostgreSQL planned for development.
- `web`: future analyst-facing interface.

## Day 1 boundary

Only configuration loading and validation, the candidate data model, domain normalisation/deduplication, synthetic fixture parsing, and unit tests are implemented. The future discovery, enrichment, scoring, storage, and web packages contain initialisation files only. No live collection or network access is implemented.

PostgreSQL is provided as a local Docker Compose development dependency; application database integration is deferred.

## Data separation

`data/fixtures/` contains clearly labelled synthetic examples. `data/raw/` and `data/processed/` are separate reserved locations for possible future use. No live evidence is collected or stored on Day 1.
