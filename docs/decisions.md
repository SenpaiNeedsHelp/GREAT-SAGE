# Architecture Decision Records

## Day 1 decisions

1. **Use a `src`-based Python layout.** Keep importable application code in `src/brand_protection/` and tests separate.
2. **Use `pyproject.toml`.** Keep package metadata, dependencies, and Python tooling configuration in one standard project file.
3. **Use PostgreSQL through Docker Compose.** Do not install a database server directly on Ubuntu; bind the development service to localhost only.
4. **Use YAML for brand configuration.** It is readable for the small, reviewed configuration surface and is loaded with `yaml.safe_load`.
5. **Use `example.com` only as a placeholder.** The project owner does not currently have an authorised domain; this reserved name is never a live target.
6. **Use `.test` names for synthetic fixtures.** These examples are local test data, not discovered domains or evaluation evidence.
7. **Disable live collection until an authorised domain exists.** Collection requires explicit authorisation and configuration safety gates.
8. **Start with explainable rules rather than machine learning.** Day 1 creates only a foundation; model-based scoring is deferred.

## Sprint 2 decisions

9. **Use Alembic for PostgreSQL schema history.** SQLAlchemy provides Alembic's migration engine; application persistence continues to use the existing psycopg 3 dependency rather than adding an ORM.
10. **Constrain Sprint 2 persistence to synthetic fixtures.** Database configuration is local-loopback only, and the migration constrains event/error sources to `synthetic_fixture`.
11. **Keep candidate identity in PostgreSQL.** `(brand_id, canonical_domain)` is unique; repeated canonical records reuse a candidate while preserving each valid fixture record as a discovery event.
