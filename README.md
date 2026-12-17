# eSchool

## CI/CD

- **CI** (`.github/workflows/ci.yml`): every pull request and every branch except `main` is linted and built.
- **Deploy** (`.github/workflows/deploy.yml`): every push to `main` is linted and built on GitHub, packaged, and sent over SSH to the server, which publishes it as a new release behind `https://educore.novulabs.net`. A smoke test then checks the live site is serving the new build. It can also be run by hand from the Actions tab.
- The deploy key can only run `/opt/eschool/receive-release.sh` on the server (unpack a release, switch `current`). It has no shell.
- The last 5 releases stay in `/var/www/eschool/releases`. **Rollback:** `ln -sfn /var/www/eschool/releases/<older> /var/www/eschool/current.new && mv -T /var/www/eschool/current.new /var/www/eschool/current`.
- Secrets used: `VPS_HOST`, `VPS_USER`, `VPS_SSH_KEY`, `VPS_KNOWN_HOSTS`.

## Online checkout (Safepay)

Off by default. It needs the payments backend (`/api/accounts/safepay/*`), which is not deployed. Enable only after it is, with `VITE_ENABLE_CHECKOUT=true` at build time.
