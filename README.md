# apply-pilot-Updated

A customized version of [ApplyPilot](https://github.com/Pickle-Pixel/ApplyPilot) v0.3.0, an AI-powered end-to-end job application pipeline (discover → enrich → score → tailor → apply).

## Changes from upstream

Modified modules:

- `applypilot/llm.py`
- `applypilot/apply/launcher.py`
- `applypilot/apply/prompt.py`
- `applypilot/discovery/jobspy.py`
- `applypilot/scoring/pdf.py`
- `applypilot/scoring/scorer.py`
- `applypilot/scoring/tailor.py`

## Setup

```bash
git clone https://github.com/rjeevan2304/apply-pilot-Updated.git
cd apply-pilot-Updated
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
pip install 'python-jobspy>=1.4.1'   # job discovery backend (Indeed, LinkedIn, Naukri)
playwright install chromium
```

## Configuration

ApplyPilot reads its config from `~/.applypilot/`:

```bash
mkdir -p ~/.applypilot
cp config/profile.example.json  ~/.applypilot/profile.json
cp config/searches.example.yaml ~/.applypilot/searches.yaml
cp config/.env.example          ~/.applypilot/.env
```

Then fill in `profile.json` (personal details, skills, resume facts), edit `searches.yaml` (queries, locations, sites), add your API key to `.env`, and place your resume at `~/.applypilot/resume.pdf` / `resume.txt`.

Personal data (profile, resume, database, logs, tailored resumes) is never committed — see `.gitignore`.

## Making it yours (if you're using this for your own job search)

This repo was built for one person's search. To use it for yours, change the items below. Nothing
else needs to change for the job search itself. Start with the first four: they decide what you
get shown.

### 1. Your details (required)

| File on your machine or VM | What to put in it |
|---|---|
| `~/.applypilot/profile.json` | Your name, contact details, work authorisation, salary expectations, and the facts about your experience the AI may use. Start from `config/profile.example.json`. |
| `~/.applypilot/resume.txt` | Your resume as plain text. The tailored resumes are built from this, so keep it accurate. |
| `~/.applypilot/.env` | Your API keys: `GEMINI_API_KEY`, and optionally `ANTHROPIC_API_KEY`. Start from `config/.env.example`. Never commit this file. |

### 2. What to search for

| File | What to change |
|---|---|
| `~/.applypilot/searches.yaml` | `queries` (job titles, with a tier 1 or 2 for priority), `locations` (cities, plus a remote entry if you want one), `sites` (LinkedIn, Indeed, Naukri), `location_accept` (places that count as yours), and the search limits (`time_budget_minutes`, `recheck_after_hours`). Start from `config/searches.example.yaml`. |
| `~/.applypilot/searches_uae.yaml` | A second search region. Delete the file to turn it off, or change the places and titles. Start from `config/searches_uae.example.yaml`. |
| `applypilot/config/companies.yaml` | Your target companies, the ATS (Greenhouse, Lever, Ashby, Workable or Atlassian) and board name for each, and the title words to keep or drop. You can copy it to `~/.applypilot/companies.yaml` to keep your list out of the repo. |
| `applypilot/config/excluded_companies.yaml` | Companies to leave out everywhere. Or put your own list in `~/.applypilot/excluded_companies.yaml`. |

### 3. Where you're willing to work (code)

These are set in code, not in a config file, so change them in the places listed:

- **Places that count as "yours"**: `_INDIA_PLACES` and `_UAE_PLACES` in `applypilot/discovery/filters.py`. Add your city or country, or remove the UAE if you're not looking there.
- **Maximum experience**: `MAX_YEARS_REQUIRED` in `applypilot/scoring/scorer.py` (currently 3). Postings asking for more years are skipped before scoring (no LLM call) and left out of the shortlist.
- **Minimum pay**: `MIN_ANNUAL_INR` (7 lakh a year) and `MIN_MONTHLY_INR` (50,000 a month) in `applypilot/salary.py`. Jobs whose stated pay is below these are skipped before scoring and left out of the shortlist. A range counts by its top; jobs with no stated pay, or pay in another currency, are kept.
- **Start date for application tracking**: `SINCE` in `applypilot/gmail_sync.py`, `APP_SINCE` in `applypilot/ui/server.py`, and the `"2026-10-01"` date in `applypilot/ui/static/index.html`. Set all three to your own start date.
- **Job title filter**: `title_ok` in `applypilot/discovery/filters.py` drops senior, lead, intern and sales-type titles. Change these if your level is different.

### 4. Workday career sites (optional)

`applypilot/config/employers.yaml` lists about 40 large employers that use Workday. Each entry has
the company's Workday address. Remove the ones you don't want, and add your own. A company whose
roles are all outside your location produces no results (the location rule drops them), so
removing it only saves search time.

### 5. Your own cloud setup (only if you use the VM, dashboard or Gmail)

Everything in this section is tied to the project, bucket and account of the original owner, so
use your own:

- **Google Cloud project and bucket**: pass your own `gs://your-bucket/folder` to `deploy/gcp/setup.sh`,
  `deploy/cloudrun/deploy.sh` and `applypilot cycle --gcs`. Don't reuse the example names.
- **Gmail sign-in**: create your own OAuth client in your Google Cloud project, and add your
  own Gmail address as a test user. See "Gmail access" below.
- **Repo links**: the `git clone` commands point to the original repository. Replace them with
  your fork's address.
- **Dashboard password**: choose your own when you deploy. It's never stored in the repo.

### 6. Check before your first run

```bash
.venv/bin/applypilot doctor          # checks your files and keys
.venv/bin/applypilot companies       # shows matching roles at your target companies
bash deploy/gcp/test_run.sh          # small end-to-end test in a separate folder
```

Keep `TEST_MIN_SCORE` at 7 for real runs. Lower it only for the test.

## Usage: shortlist + tailored resumes (apply manually)

This fork is set up to **find jobs and tailor resumes only**; you apply yourself.

```bash
applypilot cycle                 # search, score, tailor, publish (see "How a run works")
applypilot export                # just refresh the shortlist from what's already done
applypilot export --min-score 6  # include weaker matches
```

### How a run works

1. **Fast searches:** India job boards → UAE job boards → your target companies.
2. **Process them:** fetch details, then score in batches of 50; after every batch the 7+ jobs
   get tailored resumes and PDFs, and the shortlist (CSV, resumes, bucket, dashboard) is updated.
3. **Slow searches:** other job sites, then **Workday last** (no time limit). If a run is
   interrupted, Workday continues from the employer where it stopped.
4. **Process those** the same way.

Everything is saved as it happens (each search, each job's details, each score, each tailored
resume), so stopping a run never loses finished work. A new scheduled run never starts while
one is still going.

Searches already done recently aren't repeated: a job-board search (title + city) waits 12 hours
(`recheck_after_hours`) and a completed Workday pass waits 24 hours (`workday_recheck_hours`).
Jobs already found are never scored or tailored twice.

**Skip searching for one run** (process the jobs already found first):

```bash
touch ~/.applypilot/skip-search-once && sudo systemctl start --no-block applypilot-cycle.service
```

The run deletes that file when it starts, so later runs search normally. From the command line,
`applypilot cycle --skip-search` does the same.

Output (updated in place on every run):

```
~/.applypilot/shortlist/
  shortlist.csv     company, title, location, score, apply_url, ... (open in Sheets/Excel)
  shortlist.md      same list as a table
  jobs/<Company - Title [id]>/
    Resume.pdf      tailored resume for this job
    Cover_Letter.*  only with `cycle --cover`
    job.txt         apply link, why it fits, full job description
```

### Target companies (remote roles open to India)

Besides job-board searches, discovery pulls openings straight from a list of companies'
own job boards (Greenhouse, Lever, Ashby, Workable, Atlassian), configured in
[`applypilot/config/companies.yaml`](applypilot/config/companies.yaml). Copy it to
`~/.applypilot/companies.yaml` to edit the list.

Only roles someone in India can take are kept: India locations, or remote roles marked
worldwide / global / APAC, or plain "Remote" with no region. Roles limited to other regions
(US, EMEA, "Americas only", ...), senior titles, managers (except Product Manager) and
non-engineering/product functions are dropped. These roles come with full descriptions, so
they go straight to scoring and tailoring.

```bash
applypilot companies                 # show matching roles per company (nothing saved)
applypilot companies --csv roles.csv # also write them to a CSV
applypilot companies --save          # add them to the database now (cycle does this too)
```

### UAE as a second region

Copy `config/searches_uae.example.yaml` to `~/.applypilot/searches_uae.yaml` to also search
Dubai / Abu Dhabi (delete the file to stop). Those jobs get `region = UAE` in the database and
the shortlist CSV, and scoring doesn't penalise the visa sponsorship they need. UAE roles on
the target-company boards are kept too.

### Scoring and filtering rules

- Titles: Business Analyst and Program/Project Manager are allowed; interns, trainees, sales,
  recruiting, HR, marketing, data entry and senior titles (Senior/Snr/Lead/Staff/Principal/…, II+)
  are dropped before scoring.
- Years rule: if the smallest experience figure in a posting (text or Naukri URL, e.g.
  `...-9-to-14-years-...`) is 5+ years, the score is capped at 3.

### Rate limits (job boards)

Searches run in batches with pauses, cool off after a 429/captcha and retry once. Tune in
`searches.yaml` / `searches_uae.yaml`:

```yaml
batch_size: 5                     # searches per batch
search_pause_seconds: 10          # pause between searches
batch_pause_seconds: 120          # pause between batches
rate_limit_cooldown_seconds: 300  # cool-off after a 429 / captcha
max_total_cooldown_seconds: 3600  # cap on total cool-off per run
time_budget_minutes: 180          # stop searching after this long; the next run resumes
                                  # with the skipped searches (per region)
```

LinkedIn detail pages are fetched at most 15 per pass with random delays; the pass stops at the
first block or login wall, and a failed page is retried at most twice on later runs.

### LLM: Gemini free tier first, Claude API as fallback

In `~/.applypilot/.env`:

```
GEMINI_API_KEY=...                 # main LLM (free tier), model gemini-3.5-flash
ANTHROPIC_API_KEY=...              # fallback LLM (Claude API, paid per use)
# ANTHROPIC_MODEL=claude-haiku-5-5 # default; claude-sonnet-5-5 / claude-opus-5-5 are stronger, cost more
# ANTHROPIC_EFFORT=medium          # low | medium | high | xhigh | max
```

With both keys set, every request goes to Gemini first. Claude is used:

- for the rest of the run once Gemini's daily/monthly quota is used up;
- for a single request when Gemini is still rate limited after one retry, times out, or
  returns 404 (usually a retired `LLM_MODEL`).

If Claude is also out of credit, scoring stops and the remaining jobs stay pending for the
next run.

**Using a Claude Pro/Max subscription instead of API credit:** install Claude Code on the VM
(`curl -fsSL https://claude.ai/install.sh | bash`), run `claude` once and log in with your
Claude account, then set `LLM_FALLBACK_PROVIDER=claude_cli` in `.env` (optionally
`CLAUDE_MODEL=haiku|sonnet|opus`, default `haiku`). Requests then count against your
subscription's usage limits; when a limit is hit, scoring stops until the next run. Set `LLM_FALLBACK_PROVIDER=none` to turn the fallback off, or leave out
`GEMINI_API_KEY` to use Claude only. `applypilot doctor` shows which is active.

### LLM: kie.ai with a fallback model

In `~/.applypilot/.env`:

```
LLM_PROVIDER=kie
KIE_API_KEY=...
LLM_MODEL=claude-haiku-5-5        # main model
LLM_FALLBACK_MODEL=deepseek-v4    # used when the main model hits a limit
# optional per-stage models: LLM_SCORE_MODEL=..., LLM_ENRICH_MODEL=...
```

The fallback is used immediately when kie.ai reports a token, context-length, credit or quota
limit (or the answer is cut off at the output-token limit), and after retries are exhausted on
rate limits or server errors. At most 2 requests are in flight at once (`KIE_MAX_CONCURRENCY`).

`applypilot cycle` never submits applications. The `apply` command (Claude Code + Chrome
auto-apply) is still there but isn't needed.

## Gmail access (application statuses)

`applypilot` can read your application emails (read-only) and keep the Applications tab up to date:
applied, interview, offer, rejected. Only company, role, date, status and a short note are stored.

**One-time setup in Google Cloud** (project shown at the top of the console):
1. **APIs & Services → Library →** search **Gmail API** → **Enable**.
2. **APIs & Services → OAuth consent screen →** user type **External** → app name `ApplyPilot`,
   your email as support and developer contact → **Scopes → Add** `.../auth/gmail.readonly` →
   **Test users → Add** your Gmail address → **Save**. Then **Publish app**, so the link doesn't
   expire every 7 days. Google may show an "unverified app" screen; that's expected for your own app.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID →** type **Desktop app**
   → **Create** → **Download JSON**.

**On the VM** (after `git pull` and `bash deploy/gcp/setup.sh ...`):
```bash
.venv/bin/applypilot gmail-login
```
Open the link it prints in your browser and approve. The browser then shows an error page; copy the
whole address from its address bar and paste it into the VM. The sign-in is saved on the VM only.

Test it:
```bash
.venv/bin/applypilot gmail-sync --gcs gs://YOUR_BUCKET/applypilot
```
After that, every scheduled run refreshes the statuses automatically.

## Local dashboard (`applypilot ui`)

A page on your own computer with the pipeline status and every shortlisted job: details,
apply/listing links, the tailored resume (PDF), and a colour label you set per job:
green = apply, yellow = retry, red = cannot apply / not relevant / closed,
pink = low pay / do not apply. Labels are saved in `~/.applypilot-ui/decisions.json` (and in
the bucket as `decisions.json`, so they survive reinstalls).

The VM writes `status.json` next to `shortlist.csv` during and after every run; the dashboard
reads both straight from your bucket. On your Mac (Python 3.11+):

```bash
git clone https://github.com/rjeevan2304/apply-pilot-Updated.git && cd apply-pilot-Updated
python3 -m venv .venv && .venv/bin/pip install google-cloud-storage
gcloud auth application-default login     # once; needs the Google Cloud CLI
.venv/bin/python -m applypilot.ui --gcs gs://YOUR_BUCKET/applypilot
```

It opens http://127.0.0.1:8765 (only reachable from your own computer). Without the Cloud
CLI, download the bucket's `applypilot/` folder and use `--dir path/to/applypilot` instead.
If ApplyPilot is fully installed, `applypilot ui --gcs gs://...` does the same.

### Hosting the dashboard (Cloud Run, password protected)

To open the dashboard from any browser or your phone without running anything locally, deploy it
to Cloud Run in your own Google Cloud project. Only `applypilot/ui` is uploaded, not the rest of
the repository. In **Cloud Shell** (the `>_` button at the top of the Cloud Console):

```bash
git clone https://github.com/rjeevan2304/apply-pilot-Updated.git && cd apply-pilot-Updated
bash deploy/cloudrun/deploy.sh gs://YOUR_BUCKET/applypilot
```

The script asks for a password, enables Cloud Run / Cloud Build / Artifact Registry, creates a
service account that can only use your bucket, builds and deploys, then prints the URL. Log in
once per device (30-day cookie). To update: `git pull`, then run the same command (press Enter
to keep the password). It scales to zero when idle, so normally stays in the free tier.

## Running on a Google Cloud VM

Everything runs headless; no display or local machine needed.

1. Create a Compute Engine VM (Debian 12 or Ubuntu 24.04; e2-small is enough). If you want
   the CSV in Cloud Storage too, give the VM's service account **Storage Object Admin** on
   your bucket and set the VM's access scope for Storage to **Read Write**.
2. On the VM:

   ```bash
   git clone https://github.com/rjeevan2304/apply-pilot-Updated.git
   cd apply-pilot-Updated
   bash deploy/gcp/setup.sh gs://YOUR_BUCKET/applypilot   # bucket is optional
   ```

   This installs dependencies and headless Chromium, creates `~/.applypilot/`, and enables a
   systemd timer that runs `applypilot cycle` every 6 hours (missed runs catch up after a reboot).
3. Fill in `~/.applypilot/profile.json`, `resume.txt`, `searches.yaml` and `.env`
   (`GEMINI_API_KEY=...`). Optionally do a quick test first: `bash deploy/gcp/test_run.sh`
   (2 searches, 2 companies, up to 6 jobs scored and 2 resumes tailored, in a separate
   `~/.applypilot-test` folder; add `gs://BUCKET/test-run` to test the upload too).
   Then start a first run:

   ```bash
   sudo systemctl start --no-block applypilot-cycle.service
   journalctl -fu applypilot-cycle
   ```

Where the results are:

- On the VM: `~/.applypilot/shortlist/shortlist.csv`. Fetch it with
  `gcloud compute scp VM_NAME:~/.applypilot/shortlist/shortlist.csv .`
- In Cloud Storage (if configured): `gs://YOUR_BUCKET/applypilot/shortlist.csv` plus each job's
  folder. Browse it in the Cloud Console, or `gcloud storage cp -r gs://YOUR_BUCKET/applypilot .`

Settings: change the bucket or add flags (`--min-score 6`, `--cover`, `--workers 2`) in
`/etc/default/applypilot`; change the schedule in
`/etc/systemd/system/applypilot-cycle.timer` and then run `sudo systemctl daemon-reload`.
`shortlist.csv` is regenerated each run, so keep your own "applied" notes in a copy
(e.g. a Google Sheet that imports it), not in the file itself.

Without systemd (e.g. inside `tmux`): `applypilot cycle --loop-hours 6 --gcs gs://YOUR_BUCKET/applypilot`.

## License

AGPL-3.0, same as upstream. See [LICENSE](LICENSE).
