# Secret handling

- Never place credentials in source, `.env.example`, tests, logs, generated clients,
  screenshots, or issue/PR text.
- Use process environment variables locally and provider secret stores only after the
  relevant deployment gate passes.
- `.env`, credential files, private keys, local artifacts, and tool caches are ignored.
- Pre-commit rejects secret-shaped files; CI runs Gitleaks and dependency audits.
- Trace logging records operational metadata, never connection strings or headers.

GitHub writes remain manual and no credential is created by Phase 3.

## Phase 8 single-admin authentication

The web runtime reads `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`,
`GITHUB_ADMIN_USER_ID`, `AUTH_SESSION_SECRET`, and `API_AUTH_SECRET` from its secret environment.
The API receives only `GITHUB_ADMIN_USER_ID` and the shared `API_AUTH_SECRET`. None are exposed in
OpenAPI responses or browser bundles.

GitHub App user authorization uses authorization code, state, and PKCE. The callback exchanges the
code, calls GitHub's authenticated-user endpoint, compares the immutable numeric user ID, creates a
signed HttpOnly eight-hour session, and discards the GitHub access and refresh tokens. There is no
public registration. The GitHub App should request no repository permission for authentication-only
Phase 8 use.
