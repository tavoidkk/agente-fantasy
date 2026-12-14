# AGENTS.md

Local, read-only LALIGA Fantasy advisor. Python stdlib backend + vanilla HTML/CSS/JS UI.
No npm, bundler, framework, or build step. Only runtime dependency is `keyring`.
User-facing copy is Spanish; keep it that way. Roadmap lives in `docs/plan-mejoras.md`.

## Commands (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
fantasy-advisor web --no-browser          # http://127.0.0.1:8765
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m unittest tests/test_decisions.py -v   # single file
```

- Tests are stdlib `unittest`; there is no pytest, lint, typecheck, or CI. The suite is the only gate.
- Frontend files are read from disk per request: refresh the browser for JS/CSS/HTML edits.
  Restart the server only after Python changes.
- New web files must be registered in the asset map in `web.py` (`do_GET`); new file
  extensions also go in `pyproject.toml` `package-data`, or installed builds 404.

## Architecture: where to change what

- `web.py` is the entire HTTP server + API + dashboard builder. `/api/dashboard` returns one
  large snapshot assembled by `dashboard_data()`; the frontend keeps it in the global `data`
  object and renders whole sections from it.
- `dashboard_data()` synchronously calls several LALIGA endpoints, loops activity pages
  `0..100`, runs the FF sync, and computes every derived field. `/api/refresh` rebuilds it in
  a background thread; `_dashboard_state` holds `loading/data/error`. Add dashboard data there
  or in a dedicated endpoint, never with one LALIGA request per card.
- `_dashboard_context` (built at the end of `dashboard_data`) is reused by
  `/api/player/{masterId}` for 15 minutes. It stores raw team/market/catalog payloads.
- `cli.py:_sync_prices` / `_sync_lineups` enforce `FF_CACHE_SECONDS` (30 min). Only
  `--force` / `/api/refresh` should bypass this; FF scraping also enforces a 1.2 s request gap.
- `sources/laliga.py` is GET-only and refreshes JWT automatically. Tokens live in Windows
  Credential Manager via `keyring`, never in SQLite. Do not add write operations to LALIGA.
- `storage.py` auto-creates and migrates SQLite in `%LOCALAPPDATA%\LaligaFantasyAdvisor\
  advisor.sqlite3` (override with `FANTASY_ADVISOR_HOME`, used by tests). Migrations are
  idempotent `CREATE TABLE IF NOT EXISTS` + `PRAGMA table_info` checks in `connect_db()`.
- `matching.py` is deliberately conservative: LALIGA `nickname` is preferred over `name`;
  short/ambiguous matches are rejected; explicit aliases live in `_PLAYER_NAME_ALIASES`.
  A wrong match silently attaches another player's price. Add a test before loosening it.
- Identity: `masterId` is the global player id (use it across sections and for player detail);
  `id` is the owned/listing instance. Managers use `_manager_key()`; the own manager may appear
  under several IDs (`ownManagerIds`).
- Fixtures come from scraping FutbolFantasy (`ff_fixtures` + `ff_lineups`), not from LALIGA
  rounds. They carry kickoff time but **no round number**.

## Frontend gotchas

- `app.js` is a single global script: `data`, `selectedIds`, `currentFormation`, etc. Renders
  replace `innerHTML`. Every dynamic string must pass through `esc()`.
- Re-rendering destroys listeners. After `innerHTML`, re-run `wirePlayerCards`,
  `wireWatchButtons`, and/or `wireInsightCards`; `dataset.wired` prevents duplicates.
- `styles.css` is now an organised design system (v2): numbered sections, `oklch()` tokens,
  `light-dark()` themes and native motion. Add new rules inside the matching section instead
  of appending overrides. The theme is chosen with `data-theme` on `<html>` (persisted in
  `fantasy-advisor-theme`); `color-scheme` on `:root` flips every `light-dark()` token.
- `app.js` drives modern UI: `withViewTransition()` wraps filter re-renders (the grid ids have
  `view-transition-name` in CSS), `animateValue()` counts KPIs up, `toast()` uses the
  `popover="manual"` `#toast` element, and `sparkline()` draws inline SVG from `ffHistory`/
  `priceDays`. Keep the helper signatures; `money()` is compact (`1,2 M €`) and `moneyExact()`
  is the full figure for tables and detail stats.
- `app.js` also appends behaviour at the bottom (filters, modals, 5-minute polling). Keep that
  wiring style instead of introducing modules.
- The sidebar active state is updated only by the click handler at `app.js` bottom. There is no
  `hashchange`/scroll spy, so deep links and card links leave the wrong item highlighted.
- Dashboard snapshots are cached in `localStorage` under versioned keys
  (`fantasy-advisor-dashboard-cache-v2`, watchlist/reserve keys). Bump the version whenever the
  snapshot shape changes, or stale caches will render wrong fields.
- `/api/ai-advice` and `/api/ai-test` intentionally return HTTP 410 even though
  `web/settings.html` and `ai.py` still exist. Re-enabling AI is a deliberate product change.

## Data rules

- Treat the LALIGA API as undocumented and unstable. Do not invent fields; verify raw payloads
  with a local dump first. Market listings are used as-is; no expiry timestamp is parsed today.
- Values are integer euros. FF daily change = `current_value - value_1d`; FF also publishes
  `pct_1d`, `pct_7d`, etc. LALIGA `marketValue`/`teamValue`/`teamMoney` are the game's euros.
- Price movement and team-value movement are different things: the code may compare
  `teamValue` against yesterday's stored snapshot (transfers included) or sum FF per-player
  changes. Label the source; never present one as the other.
- Countdowns must use server time (or a server/client offset), format `hh:mm:ss`, and show
  `X d hh:mm:ss` only when at least one day remains. Do not trust the local clock alone.
- Tests should use temporary SQLite homes and mock network responses. Integration paths that
  need a live session are manual.

## Verification checklist

1. `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`
2. `fantasy-advisor web --no-browser`, then check the affected section in the browser and the
   `/api/dashboard` payload (`Ctrl+Shift+I` → Network) for the fields the UI expects.
3. For matching changes: confirm the player's FF name, value, and daily change in the detail
   modal, not just that a card appears.
