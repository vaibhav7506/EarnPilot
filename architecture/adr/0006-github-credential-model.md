# ADR 0006: GitHub App user authorization with manual upstream writes

- Status: Accepted for least privilege
- Date: 2026-07-18

## Decision

Use a GitHub App user access token for actions attributable to the user. Request only repository metadata read plus Contents and Pull requests permissions when those writes are actually introduced, enable expiring user tokens and refresh tokens, encrypt refresh tokens at rest, and never put credentials in a runner guest. Every future write remains approval-gated.

GitHub recommends user access tokens for an app acting on a user's behalf and notes that permissions are the intersection of user and app access ([best practices](https://docs.github.com/en/apps/creating-github-apps/about-creating-github-apps/best-practices-for-creating-a-github-app)). User tokens are short-lived and fine-grained, but an app can write only repositories where it is installed ([authorization limits](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-with-a-github-app-on-behalf-of-a-user)).

## Contribution boundary

The app may write to selected repositories/forks owned by the user where installed. Writes to arbitrary third-party upstream repositories remain manual unless the upstream installs the app. Fine-grained PATs do not currently support contributing to public repositories where the user is not a member, while classic PATs are broader and less secure ([GitHub PAT limitations](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)). Phase 2 performs no GitHub writes and does not create a credential.

