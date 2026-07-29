# Security Policy

## Scope

ValueGuard is currently intended for local or trusted-network evaluation. It
does not yet provide authentication, tenant isolation, or production-grade
secret management.

Do not expose the default development services directly to the public internet.

## Reporting a vulnerability

Please use GitHub's private security advisory workflow for this repository.
Include:

- affected version or commit;
- reproduction steps;
- expected and actual behavior;
- impact and suggested mitigation, if known.

Avoid filing a public issue for vulnerabilities that expose credentials,
private audit content, or remote code execution.

## Credential handling

- Keep API keys in process environment variables or an untracked `.env`.
- Never place credentials in `.env.example`, screenshots, fixtures, or reports.
- Rotate a credential immediately if it has been committed or logged.
- Disable raw provider response retention when content sensitivity requires it:

  ```text
  VALUEGUARD_KEEP_RAW_RESPONSE=false
  ```

## Data handling

SQLite state and generated audit artifacts are excluded from Git by default.
When `llm` mode is active, valid input text is sent to the configured provider.
Operators are responsible for provider agreements, retention settings, and
applicable data-protection requirements.
