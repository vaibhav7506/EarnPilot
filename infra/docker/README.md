# Rootless local development

The Compose stack contains only the web app, API, and PostgreSQL-compatible local
database. Run it with the validated rootless Podman Machine:

```powershell
podman machine start phase2-rootless
podman compose --env-file .env -f infra/docker/compose.yaml up --build
```

The API and web containers run read-only with dropped capabilities, resource limits,
and `no-new-privileges`. The only API write mount is the development artifact volume.
The API applies the SQLAlchemy/Alembic-owned schema before it starts. No host container
socket is mounted. Stop the stack without deleting database data:

```powershell
podman compose --env-file .env -f infra/docker/compose.yaml down
```

Volume deletion is intentionally not part of routine commands.
