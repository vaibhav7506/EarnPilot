# Restricted Fly Machine lifecycle spike

Create an empty disposable Fly app, then create an app-scoped deploy token. Do not use an organization-wide token.

```powershell
fly apps create <unique-runner-spike-app>
fly tokens create deploy -a <unique-runner-spike-app>
$env:FLY_APP_NAME = '<unique-runner-spike-app>'
$env:FLY_API_TOKEN = '<app-scoped-token>'
python lifecycle.py
```

The guest runs public Alpine with a harmless sleep command and receives no secrets, environment variables, services, volumes, or network credentials. `finally` cleanup force-deletes a Machine if an intermediate step fails. After the test, revoke the token and delete the empty app.

