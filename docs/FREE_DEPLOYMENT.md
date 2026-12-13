# Deploy Skedio RC2 for zero monthly hosting cost

**For synthetic demo only. Never enter real personal data or use as an official school journal.**

## 1. Windows prerequisites / publish

Install Python 3.12, Git and GitHub CLI if missing. The source branch is `release/skedio-v1.0-rc2`. Check that the public repo is yours and contributors have approved code publication and licensing. Nothing in this package grants a license on their behalf. Do not add a license without agreement.

```powershell
$ErrorActionPreference = 'Stop'
$root = "$HOME\Downloads\skedio-rc2-$(Get-Date -Format yyyyMMdd-HHmmss)"
Expand-Archive -LiteralPath "$HOME\Downloads\skedio-v1.0-rc2-free.zip" -DestinationPath $root
Set-Location "$root\otwarta-szkola"
$repo = 'Fonterwastaken/otwarta-szkola'
$branch = 'release/skedio-v1.0-rc2'
$checkout = "$root\github"
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
gh auth refresh -h github.com -s workflow
python publish_repo.py --checkout $checkout --push
if ($LASTEXITCODE -ne 0) { throw 'Import failed. Inspect output; do not overwrite existing branches.' }
Set-Location $checkout
gh pr create --repo $repo --base main --head $branch --title 'Skedio v1.0 RC2: free public preview' --body 'Synthetic data only. Review code and license; require CI before merge.'
```

Use `git config user.name` and `git config user.email` if Git has no identity (or `--global` before cloning). `publish_repo.py` copies only permitted source files into a fresh clone; never uploads local databases/keys. If the branch already exists inspect it with `gh pr list --repo $repo --head $branch`; do not force-push. If a local clone was created before a failed push, enter it and inspect `git status` before `git push -u origin $branch`.

```powershell
gh pr checks $branch --repo $repo --watch --fail-fast
```

Review all six jobs (full-engineering, preview-tls, free-host, ux-acceptance Chromium, Firefox and WebKit) in https://github.com/Fonterwastaken/otwarta-szkola/actions. Resolve failures; do not bypass CI. After review and all required jobs pass:

```powershell
gh pr merge $branch --repo $repo --merge --delete-branch
git switch main
git pull --ff-only origin main
gh run list --repo $repo --branch main --limit 5
```

Wait for the main-branch CI run to succeed. Render's initial deployment is not a substitute for this check.

## 2. Render dashboard — one-time account authorization

1. Sign in at https://dashboard.render.com/ using GitHub; authorize the repository. Use a Free/Hobby workspace. Do not enter payment information if you want excess usage to suspend rather than bill; do not buy paid add-ons or plans.
2. New > Blueprint. Select `Fonterwastaken/otwarta-szkola`, branch `main`, root `render.yaml`. Review the plan before applying: exactly one Web Service `skedio-preview`, Docker, Frankfurt, Free, health `/api/ready`. No database, paid disk, worker, domain or additional resources.
3. Deploy Blueprint. If the free plan is unavailable in the selected workspace/region, cancel rather than upgrading. Alternatively choose New > Web Service, connect the repo and main, Docker runtime, Free, Dockerfile path `./Dockerfile.free`, health check `/api/ready`, auto-deploy after CI checks pass.
4. Copy the actual HTTPS URL Render assigns (not a guessed hostname). The launcher relies on provider-set `RENDER_EXTERNAL_HOSTNAME` and `PORT`.

After an idle period of 15 min the instance may sleep, then take about a minute to wake; all demo state may be lost at sleep/restart/deploy. Free quota is workspace-wide; check bandwidth and build quotas in Billing. Do not create keepalive automation to evade the free tier.

Provider docs: https://render.com/docs/free ; https://render.com/docs/infrastructure-as-code ; https://render.com/docs/blueprint-spec .

## 3. Check actual deployment before sharing

From the cloned source in PowerShell, replace the example by your **assigned** URL. Open it in your browser first if the free service is asleep.

```powershell
$url = 'https://YOUR-ASSIGNED-HOST.onrender.com'
Invoke-RestMethod "$url/api/ready"
$sha = (git rev-parse HEAD).Trim()
python deploy/free_smoke.py $url --expected-sha $sha --probe-only
python deploy/free_smoke.py $url --expected-sha $sha
```

Expected: `PASS: managed origin, Secure cookies, isolation, grades, MILP schedule, health`. This uses two disposable synthetic workspaces, validates an actual generated schedule, and resets both. On failure inspect service Logs and correct cause; do not publish just because the health endpoint responds.

Manual checks: real mobile Safari and desktop browser; teacher -> grade -> student; director -> generate timetable; second private browsing session -> no access to first demo; reset; repeat after provider restarts and confirm fresh synthetic data. Review CPU/RAM, restarts, errors and quota in dashboard. Perform independent security review and load test before wider public sharing. 16 simultaneous workspaces is a configured ceiling (not a load guarantee), 8 workers and 1 solve at a time; each workspace expires within two hours. Avoid real data; binary scanning and background push are not enabled in the free profile.

## 4. Updating and rollback

Work through PRs. When checks pass, merge; `autoDeployTrigger: checksPass` applies to subsequent commits. Confirm the new version is healthy in Render, run smoke again. Roll back to a previously reviewed commit by Git revert + green CI (or provider deployment rollback where available); demo data resets on a new process. No real production backup promise. Local encrypted synthetic backup commands remain in `docs/DEPLOYMENT.md`.

## Real school

Do not change this deployment to production simply by supplying a DB URL. The free launcher intentionally ignores it. A durable PostgreSQL instance, verified native CI/identity, backup/restore, official MEN exports, access review, DPIA, independent security audit, school/operator agreement and acceptance are outstanding. They cannot be replaced by an ephemeral host. See `docs/RELEASE_GATES.md`.
