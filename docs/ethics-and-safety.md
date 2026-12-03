# Ethics and Safety

## Authorisation boundary

No live target is currently authorised. Live collection requires a project-controlled domain or explicit authorisation, plus reviewed configuration changes. `example.com` is only a reserved placeholder and must not be treated as owned. Names ending in `.test` are synthetic fixtures only.

## Development-only mode and data

Day 1 uses local synthetic data only. Do not submit `.test` names or the placeholder to DNS, RDAP, Certificate Transparency, HTTP, or HTTPS services. Minimise any future data collection and keep raw and processed data separate. Do not claim synthetic fixtures were discovered online.

Live collection and page capture are disabled. No network access is implemented in the configuration or normalisation modules.

## Prohibited activity

This project does not authorise:

- Port scanning or service enumeration.
- Vulnerability scanning or exploit testing.
- Password attempts, authentication attempts, or access-control bypass.
- Form submission or CAPTCHA bypass.
- Unauthorised testing or downloading files from candidate websites.
- Browser capture of external websites.
- Automated contact with domain owners or automated takedown requests.

Do not test unrelated third-party systems. Any later data collection must be limited to a domain that is project-controlled or explicitly authorised.
