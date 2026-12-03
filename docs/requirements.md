# Requirements

## Day 1 functional requirements

- Load YAML configuration safely and validate required fields.
- Reject unsafe domain configuration and unsafe collection settings.
- Provide a basic candidate-domain model.
- Normalise domain names consistently with IDNA and lowercase canonical form.
- Mark exact legitimate-domain matches and deterministically deduplicate valid records.
- Preserve malformed fixture records with validation errors.
- Parse small, hand-authored synthetic fixtures without network access.

## Non-functional requirements

- Use Python 3.10 or later, a `src` package layout, and a project virtual environment.
- Keep setup repeatable and helper checks non-destructive.
- Keep PostgreSQL local-only and run it using Docker Compose.
- Separate fixtures, raw data, and processed data.

## Security requirements

- No live target is authorised on Day 1.
- Keep live collection and page capture disabled.
- Never treat `example.com` or `.test` fixtures as live targets.
- Do not store real credentials in source control or create `.env` automatically.
- Prohibit port scanning, service enumeration, vulnerability scanning, exploit testing, authentication attempts, form submission, CAPTCHA bypass, downloads, automated contact, and takedown requests.

## Configuration requirements

- Use `yaml.safe_load` and Pydantic validation.
- Reject blank domains, URLs, paths, query strings, fragments, whitespace, credentials, ports, and trailing slash values.
- Convert domain values to lowercase and use IDNA consistently.
- Require the explicit authorised-live mode, real-domain indicators, and authorisation flags before any live-collection request.

## Testing requirements

- Test valid development configuration and unsafe configuration rejection.
- Test normalisation, IDNA handling, legitimate-domain exact matching, duplicate handling, malformed-record preservation, default optional fields, deterministic output, and UTC-aware timestamps.
- Tests use local data and require no network.

## Explicitly deferred

Live domain discovery, Certificate Transparency, RDAP, DNS enrichment, HTTP/HTTPS requests, browser capture, active testing, machine learning, reporting automation, takedown functionality, database integration, and the analyst web interface.
