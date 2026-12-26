# Contabo staging

Select branch `contabo-staging`, Compose build pack, `/compose.contabo-staging.yaml`, base directory `/`, **Coolify-managed** Compose (not Raw), no predefined shared network. Select the listed service and its internal port for a NEW staging-only HTTPS hostname; restrict access before using seeded/demo accounts. No host ports are published. Use separate random staging secrets and fresh volumes. Never connect production DBs or use live API credentials/payments.

2 backend domains: identity-api:8080 and smartschool-api:8080; pgvector 18, Redis; signing cert file/secret, client credentials, issuer/API/portal HTTPS, staging SMTP and optional permitted Ollama endpoint; review migration and bootstrap before live.

Generate independent URL-safe secrets locally (e.g. `openssl rand -hex 32`) and configure required environment variables in Coolify. For encryption keys requiring a particular format, follow the product README. Verify schema/bootstrap, application logs, container health, HTTPS/API/browser functionality, resource usage, and backup restoration before production approval. These files are statically validated, not live-tested. Do not change production DNS, stop AWS, or remove volumes. Keep staging access gated; use synthetic data only. Build and deploy one product at a time.
