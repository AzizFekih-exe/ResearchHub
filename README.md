# ResearchHub 1.5

ResearchHub ranks CiteULike-a papers, explains recommendations and lets you inspect evidence from abstracts. The current React build is in `dist/`.

## Launch on this Windows machine

Stop any previous ResearchHub process with Ctrl+C first. Use a fresh PowerShell window without production variables.

```powershell
Set-Location 'C:\Users\LENOVO\Desktop\ResearchHub\ResearchHub'
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8876 --no-access-log
```

Visit http://127.0.0.1:8876 and check http://127.0.0.1:8876/health. Wait for startup to finish. No API key, Node or database service is needed for local use. Run in the project root. Environment variables come from the process. The app does not automatically read .env.

For a fresh installation use Python 3.13 and run these steps first.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe fetch.py
```

The download uses a pinned commit and checks SHA-256. Keep a verified local dataset for an offline presentation. Existing files with unexpected hashes cause a failure. Never replace the data just to fix an error.

## Accounts and rollback

SQLite uses `profiles.db` unless `SQLITE_PATH` is set. Stop other workers before upgrading. First startup snapshots a pre-1.5 database with SQLite backup and an integrity check beside the original as `profiles.db.pre15-<random>.db`. The schema adds a unique sign-in name and password cost field. Existing internal owner keys remain stable. Session tokens move to SHA-256 digests. A successful legacy login upgrades scrypt from p=1 to p=5 at N=16384, r=8. Do not run an older binary on upgraded data. Protect snapshots like the live database. Never serve them or put them in Git.

To roll back, stop the server, keep a separate copy of all newer data, and use the previous source and matching snapshot in a separate directory. Point SQLITE_PATH at a working copy of that snapshot. Reuse the verified dataset and install the older requirements. Newer changes are absent in that snapshot. Do not overwrite the current database. Hosted upgrades require a provider backup first.

## Development and checks

In a fresh local shell run the following. Tests create their own temporary profiles. Setting SQLITE_PATH also isolates import-time schema setup. The browser smoke test creates accounts, so always use a disposable server.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:SQLITE_PATH = Join-Path $env:TEMP ("rh-" + [guid]::NewGuid() + ".db")
.\.venv\Scripts\python.exe -m unittest -v test_hub test_v12 test_v13 test_v15 test_conversations
.\.venv\Scripts\python.exe evaluate_retrieval.py
.\.venv\Scripts\python.exe enhanced_benchmark.py
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 18876 --no-access-log
```

In a second terminal from the project root run the following. For Chromium instead of installed Chrome, omit CHROME_BIN and run `.\.venv\Scripts\python.exe -m playwright install chromium` first.

```powershell
$env:PORT = '18876'
$env:CHROME_BIN = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
.\.venv\Scripts\python.exe smoke.py
```

Stop the test server and close the test shell before using your normal profile. The benchmarks are experimental. To rerun the full recommendation comparison, copy the Python sources and verified data into an isolated working directory, create an empty results folder and run `python enhanced_evaluate.py` followed by `python enhanced_analysis.py` using the project interpreter. These write new results, including selection weights. Keep the original results intact.

For UI changes use Node 22.14 and npm. The optional Vite development server proxies requests to FastAPI on 8876. Use it locally only. Building replaces dist.

```powershell
Push-Location frontend
npm.cmd ci
npm.cmd audit
npm.cmd run build
Pop-Location
```

## Assistant controls

Ask a topic question, inspect numbered sources and expand a preview. Choose one or two papers from the library or local results. For example, ask “Compare [1] and [2]” after a local search. Numbers refer to the last successful response. Selections apply to the next question. Conversations and cited evidence persist under the authenticated owner. Open History on the assistant page to resume, rename or delete one. A live record opens its DOI. Explicit comparison by number is local only.

- Default behavior is extractive. A lexical shortlist, exact abstract passages, computed terms and a small teaching glossary work offline. Common wording can produce partial matches. Some local abstracts end at 6,000 characters. There is no full-text access.
- Optional live search sends topic words to [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/). Up to four journal or conference records, up to six author names per record, a year and DOI appear where available. No signup required. Requests are serialized with one start per second per worker and a 12-second HTTPX timeout. Rate limits, missing abstracts and outages are possible. Interest searches stay local.
- Optional `RAG_ENDPOINT` and `RAG_MODEL` configure a trusted chat-completions endpoint. A remote host requires HTTPS and `RAG_API_KEY`. A loopback service may run without a key. Only a server operator should set these. Never configure VITE_ secrets. No provider is enabled by default. A local model keeps queries on the host but needs additional RAM. A hosted model may involve retention, quota and billing terms. Obtain approval before enabling one.
- The adapter sends a question and bounded, labelled passages to the model on eligible requests. It accepts a generated JSON reading outline of passage IDs and renders only exact associated quotes. Arbitrary generated prose is discarded because citation numbers alone cannot establish truth. `generated` indicates a model-selected outline. The UI explicitly identifies that mode. The model has no tools. An invalid response, timeout or 429 falls back to extraction. This limits fabrication but cannot establish whether a source is correct or a chosen quote is relevant. No streaming. Local citation links and bold labels use a restricted Markdown subset with React text escaping.

## PostgreSQL and deployment

For a small demonstration, consider [Neon Free](https://neon.com/docs/introduction/plans). Check current quotas, region and backup support before committing. Account data goes in PostgreSQL. The corpus, matrices and evaluation artifacts stay with the application. Chat turns and citation snapshots are stored with the account. Keep local SQLite as the exam fallback.

1. With approval, create a dedicated empty PostgreSQL database and back it up. Use the direct endpoint for migration. Use a provider-managed session pool when appropriate. The application uses one short-lived psycopg connection per database context with commit, rollback and close. Check the provider's connection limit. No second ORM or permanent application pool is required for a small demo.
2. Configure secrets outside the repository. Production needs `APP_ENV=production`, `APP_ORIGIN=https://your-real-host` with no path and `DATABASE_URL` with a DNS hostname, `sslmode=verify-full` and trusted roots, e.g. `sslrootcert=system` with compatible libpq. See [PostgreSQL TLS](https://www.postgresql.org/docs/current/libpq-ssl.html). HTTPS termination must preserve the public origin. Never use the development URL in production.
3. To transfer real accounts only after choosing and approving the target, stop local writes. Run the following once in a private shell with DATABASE_URL configured. The unique backup path must be new. The script snapshots SQLite read-only, upgrades a temporary copy and checks counts in a single PostgreSQL transaction. Existing target records abort the import. Sessions are intentionally omitted. Check a known login, photo, interests and saved paper before switching traffic. If verification fails, keep using the original local database.
   
```powershell
$env:APP_ENV = 'production'
$backup = Join-Path $PWD ("pre-transfer-" + [guid]::NewGuid() + ".db")
.\.venv\Scripts\python.exe migrate_profiles.py --source .\profiles.db --backup $backup --apply
```

4. Build with `docker build -t researchhub:1.5 .` using a Linux container engine. The Dockerfile builds React, verifies the dataset and runs Uvicorn as a non-root user. Set PORT at the host, default 8000. Alternatively install requirements, run fetch.py and use the checked-in frontend with `python -m uvicorn app:app --host 0.0.0.0 --port 8000 --no-access-log --limit-concurrency 32`. Configure `/health` as a readiness probe. It checks a database round trip after model startup.
5. Start with one worker and at least 1 GiB of application RAM as a planning estimate. Measure Linux startup and concurrent logins before downsizing. Require HTTPS and set trusted proxy addresses explicitly. Serve UI and API together. No cross-origin access is enabled. Limit JSON bodies to 2 MB at the edge. Buffer uploads to a fixed Content-Length. Production limits per client IP per minute are 15 auth calls, 12 assistant calls and 240 other API requests per worker. Use edge limits and cost controls across replicas. Keep logs free of request bodies, cookies, credentials and search query strings. Apply backups, uptime monitoring, privacy review, load tests and dataset licensing review before public use.

See [Starlette TestClient](https://www.starlette.io/testclient/) for the development-only httpx2 dependency. HTTPX remains the runtime scholarly client. The production image and a managed TLS database still require environment-specific verification.


## Account administration

From the project directory in PowerShell, use the same database configuration as the app.

```powershell
.\.venv\Scripts\python.exe accounts.py list
.\.venv\Scripts\python.exe accounts.py delete "LOGIN_NAME"
```

The delete command requires typing DELETE followed by a space and the exact login name. It removes the selected application profile and associated records. Existing offline backups have their own retention lifecycle.
