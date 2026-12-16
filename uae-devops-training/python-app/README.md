# DevOps Colour Lab application

Python standard-library threaded HTTP server + pymongo + a single colourful HTML page.
It is intentionally small so beginners can inspect it without learning a frontend build system.
No real user authentication: classroom/host-only network and synthetic data only.

| Setting | Default / purpose |
|---|---|
| APP_TITLE | Dashboard heading |
| WELCOME_MESSAGE | Visible welcome text |
| THEME_COLOR | blue, purple, green, orange, or a six-digit hex colour |
| APP_ENV | development / staging / training badge |
| RELEASE_TRACK | stable / canary badge |
| FEATURE_BANNER | true or false |
| MONGO_URI | Required connection string, injected from Secret in Kubernetes |
| POD_NAME | Downward API value, falls back to container hostname |
| PORT | 8080 |
| LIVE_CONFIG_PATH | /config/banner.json, reread on each info request |
| ENABLE_DEMO_FAILURES | false; opt in only for the controlled liveness lab |

VERSION is an image file, not a runtime setting. Build a new tag for a new version.
/api/info exposes only selected public settings, never MONGO_URI or credentials.

GET / = UI; GET /api/info = release/configuration identity.
GET /api/tasks, POST /api/tasks = list/create task.
PATCH /api/tasks/ID with {"done":true}, DELETE /api/tasks/ID = update/delete task.
GET /healthz = process liveness; GET /readyz = database readiness.
POST /demo/fail = opt-in process failure until restart.

The traffic explorer sends 20 requests to /api/info. The standard-library handler
uses HTTP/1.0 responses, encouraging fresh connections in this classroom demo.
Service routing is still approximate and should never be advertised as exact weighting.
Info remains accessible for diagnosis even when database readiness fails; a Kubernetes
Service stops routing to an unready Pod, so inspect Pod-local endpoints when necessary.

Tests: `python3 -m unittest discover -s tests -v` from course root. No external Python
packages are needed for these HTTP tests because the database is injected as a double.
Runtime MongoDB integration still requires pymongo and a real MongoDB rehearsal.
Production extensions: authentication/authorization, CSRF protection, least-privilege
database user, pagination, request limits, TLS, backups and integration/security tests.
