# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `docs/testing-plan.md` — maps stack claims to unit vs integration tests and CI scope.
- `tests/integration/` — Podman Compose integration suite (Postgres migration, Garage upgrade, monitoring, bus, optional profiles).
- `.github/workflows/integration.yml` — matrix integration jobs on PRs (compose/scripts/bots), weekly schedule, and `workflow_dispatch`.
- Example bot bus hooks: `connect_nats_with_retry`, JetStream pull consume behind `BUS_DEMO_CONSUME`, and unit tests.
- Compose: optional `POSTGRES_SYNAPSE_IMAGE` / `POSTGRES_SYNAPSE_MOUNT` (and telegram equivalents) for integration PG16 legacy layouts.

### Fixed

- Dependabot can update Synapse: the image was a YAML alias, which it cannot edit, so its runs failed and v1.164 to v1.167 were never proposed. The image is now written out in both services.
- Garage and Ollama health checks could never pass: they called `wget`, which neither image contains (Garage has no shell either). They now run `garage status` and `ollama list`.
- Qdrant's container health check is removed for the same reason; its image also loses its shell in 1.22. `scripts/bootstrap-vectors.sh` now waits for `/readyz` instead of reporting ready at once.
- `scripts/upgrade-postgres.sh` and `scripts/bootstrap-telegram.sh` read the image from `compose.yaml` (`scripts/compose_image.py`) instead of repeating a tag that went stale. The README no longer lists versions.
- Dependabot can check the Telegram bridge image: `dock.mau.dev` and `mau.dev` are declared in `.github/dependabot.yml`.
- `podman-compose` 1.5 ignores `COMPOSE_PROFILES` and reports profiled services as missing. `scripts/compose_stack.sh` (and the integration helper) pass `--profile` when that flag exists. The systemd user unit now starts and stops through `compose_stack.sh`.
- `podman-compose` 1.5 also defaults to a shared pod, which Podman rejects together with `userns_mode: keep-id`. `compose.yaml` sets `x-podman.in_pod: false` (the 1.0.x default).
- `upgrade-postgres.sh` exports the Postgres 18 image and mount. `podman-compose` 1.5 prefers that process environment over `--env-file`, so a sourced `.env` pinning Postgres 16 no longer wins.
- Valkey keeps `CAP_KILL` so its tini init can forward stop signals after `cap_drop: ALL`.
- `upgrade-postgres.sh` ignores `POSTGRES_*_IMAGE` / `POSTGRES_*_MOUNT` overrides in `.env` so restores always run on Postgres 18; stops/removes dependent containers before dump; fails if post-restore major is not 18.
- Integration CI uses `podman-compose` via `scripts/compose_stack.sh` (avoids docker-compose plugin failures on GitHub Actions).
- NATS monitoring HTTP listener binds `0.0.0.0:8222` so host port maps and Prometheus-style checks work from the host.
- `scripts/verify-synapse-postgres.sh` — smoke test Synapse `/health` against Postgres 18 (see `docs/postgres-upgrade.md`).

### Changed

- **Synapse** `v1.163.2` → `v1.167.1`. A security release for servers that federate or use Synapse's built-in SSO; the default configuration of this stack does neither. Back up Postgres first, because Synapse migrates the database on start.
- Example bot: **nats-py** `2.10.0` → `2.16.0`, **redis** (Valkey client) `5.2.1` → `8.1.0`; bus hooks use `nc.drain()` and explicit `Redis.close()`.
- **Valkey** `9.1.2-alpine` → `9.1.3-alpine`, **Garage** `v2.4.1` → `v2.5.0`, **Ollama** `0.40.10` → `0.40.11` (patch/minor within current majors; optional profiles).
- **Postgres** image `16.15-bookworm` → **`18.6-bookworm`** (`postgres-synapse`, `postgres-telegram`). Volume mount is now `/var/lib/postgresql` (PGDATA at `18/docker` on the host). New installs init automatically; existing 16 data requires `./scripts/upgrade-postgres.sh` (see `docs/postgres-upgrade.md`).
- **Grafana** image `11.5.2` → `13.2.4` (monitoring profile; env vars unchanged; SQLite data under `DATA_DIR/grafana` migrates on first start).
- Dependabot: ignore semver-major updates for `library/postgres` (patch/minor 18.x updates still proposed).

### Breaking

- **Postgres 16 → 18:** Do not pull Postgres 18 and restart on an existing `DATA_DIR` without running the migration script. Legacy PGDATA at the volume root is incompatible with the Postgres 18 image layout.

### Upgrade notes

- **Postgres 16 → 18:** Stop Synapse (and optional Telegram bridge), run `./scripts/upgrade-postgres.sh`, then `podman compose up -d`. Backups are kept as `postgres-*.pg16-backup-*` until you remove them.

### Security

- Harden `compose.yaml`: `cap_drop`/`cap_add`, `security_opt: no-new-privileges`, `pids_limit`, internal `matrix-db` network for Postgres, required secrets for Telegram Postgres and Grafana admin, rootless `userns_mode: keep-id` for volume-writing services.
- Synapse bootstrap: URL preview IP blacklist, dedicated metrics listener on port `9000` (not on client `:8008`); Prometheus scrapes `synapse:9000`.
- CI: least-privilege `permissions`, GitHub Actions pinned by commit SHA, Trivy config scan job.
- `load_bot_config.py`: treat empty `BOT_NAME_PREFIX` in `.env` as unset so pattern mode still works.

### Changed

- **matrix-nio** `0.25.2` → `0.26.0` (vodozemac replaces python-olm for optional E2EE; the example bot does not enable encryption).
- **pytest** `8.3.4` → `9.1.1` and **pytest-asyncio** `0.24.0` → `1.4.0` (bumped together; existing `asyncio_mode` / fixture scope settings in `pyproject.toml` retained).
- **Valkey** image `8.1.2-alpine` → `9.1.2-alpine` (Redis-compatible; existing AOF/RDB under `DATA_DIR/valkey` upgrades in place).
- **Garage** image `v1.1.0` → `v2.4.1` (admin API v2, `garage layout apply` after assign, health check on `/health`, bootstrap uses `/garage` in the container).
- **Migration (existing deployments):** patch `data/synapse/homeserver.yaml` to move `metrics` off the `:8008` listener and add a `:9000` metrics listener (see `docs/SECURITY-AUDIT.md`), or re-bootstrap on a fresh data dir. Ensure nginx blocks `/_synapse/admin` and `/_synapse/metrics` on public vhosts.

### Upgrade notes

- **Garage v1 → v2:** Back up `DATA_DIR/garage/` first. Ensure `garage.toml` uses `replication_factor` (not legacy `replication_mode`). Stop all Garage nodes, switch the image tag, and start them together. Follow the [official Garage 1.x → 2.x migration guide](https://garagehq.deuxfleurs.fr/documentation/working-documents/migration-2/). Admin HTTP calls should use `/v2/…` (for example `GetClusterStatus`) instead of most `/v1/…` endpoints.
- **Valkey 8 → 9:** Stop Valkey, pull the new image, start again; auth and persistence settings in generated `valkey.conf` are unchanged.

## [1.0.0] - 2026-10-26

### Added

- Podman Compose stack for a private Matrix homeserver: Synapse, Postgres, and Element Web with localhost-only bindings and host nginx TLS termination documented in README.
- Optional Compose profiles: Telegram bridge (mautrix-telegram), NATS/Valkey bot bus, Prometheus/Grafana monitoring, Garage object storage, Qdrant vectors, and Ollama LLM.
- Bootstrap and operator scripts: Synapse/Element config generation, bot provisioning from `bots.yaml`, persistence verification, optional systemd unit installer, and resource stats helper.
- Example `matrix-nio` bot with duo mode, config-driven bot lists, and Python utilities (`load_bot_config`, `matrix_testutil`, render scripts).
- CI workflow: compose validation, shellcheck, ruff, pytest with branch coverage gate (`fail_under` in `pyproject.toml`), and bats tests for systemd installer.
- Contributor documentation: `AGENT.md`, `.env.example`, and `bots.example.yaml` templates without committed secrets.

[1.0.0]: https://github.com/carlok/matrix-podman-stack/tree/main
