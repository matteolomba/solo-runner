# Laptop install (CachyOS / Arch)

Installs this fork of solo-runner on a dedicated laptop as a 1-slot ephemeral
GitHub Actions runner host: one job at a time, each in a fresh container,
with automatic fallback to GitHub-hosted runners when the laptop is off or
busy (the `STATE_VARIABLE` heartbeat, see the main README's "Falling back to
GitHub-hosted runners").

## Before you start

On the laptop, once:

- clone this fork: `git clone https://github.com/matteolomba/solo-runner.git`
- create the credential (one of the two below)

### Option A: GitHub App (recommended)

1. https://github.com/settings/apps/new — any name/homepage, webhook **off**.
2. Repository permissions: **Administration: Read and write**, **Actions: Read**.
3. Create the app, generate a private key (.pem), note the App ID.
4. *Install App* on your account, only on the private repos to serve; note the
   installation ID if you ever create a second installation.

### Option B: fine-grained PAT

Settings → Developer settings → Fine-grained tokens, only on the repos to
serve, permissions: **Administration: Read and write**, **Actions: Read**,
**Variables: Read and write** (the last one powers the fallback heartbeat).
Give it an expiry date.

## Install

Dry-run first (prints the plan and every rendered file, changes nothing):

```bash
./deploy/laptop/install.sh --dry-run
```

Interactive install (asks for credential, repos, limits, optional extras):

```bash
sudo ./deploy/laptop/install.sh
```

Non-interactive equivalent:

```bash
sudo ./deploy/laptop/install.sh --yes \
  --app-id 123456 --app-key-file ~/app.pem \
  --repos "me/a,me/b" \
  --job-docker-repos "me/needs-docker" \
  --cpus 12 --memory 10g
# or: --token-file ~/token.txt instead of the App flags
```

`install.py --help` lists every flag. The script:

- installs Docker with pacman if missing, enables the service;
- creates user `gh-runner` with uid 1001 (the container user), in `docker`;
- writes `/opt/solo-runner/` (`compose.yaml`, `config.yaml`, `.env` without
  secrets, `secrets/` at 0600, `work/`), builds the image `solo-runner:laptop`
  from this checkout;
- installs and enables `solo-runner.service` (systemd, starts at boot);
- optionally (prompted): lid-close/sleep ignore via logind drop-in, sleep
  targets masked, battery charge limit via sysfs when the kernel exposes one
  (`conservation` mode or 80% threshold) — check the BIOS too if available.

Re-running against an existing install stops unless `--force` is given;
secrets are only replaced when a new token/key is provided.

## Verify

```bash
sudo -u gh-runner docker compose -f /opt/solo-runner/compose.yaml ps
journalctl -u solo-runner -n 50
```

Then add the router snippet to one private test repo workflow (main README,
"Falling back to GitHub-hosted runners", with `STATE_VARIABLE=LAPTOP_STATE`),
push, and confirm the job runs on the laptop; then switch the laptop off and
push again: the job must run on `ubuntu-latest` instead.

## Uninstall

```bash
sudo systemctl disable --now solo-runner
sudo rm -rf /opt/solo-runner /etc/systemd/system/solo-runner.service
sudo systemctl daemon-reload
# optional: unmask sleep targets, remove the logind drop-in, delete the user
```
