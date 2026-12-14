# ArenaAI — API-ready frontend

26 purpose-specific HTML pages. HTML, CSS and vanilla JavaScript ES modules; no dependencies, no fake records, no simulated AI, no local database. The only localStorage entry is a non-sensitive sidebar preference. The server owns users, bookings, match data, permissions, AI output and emails.

## Run locally

1. Open this directory in VS Code.
2. Run `python -m http.server 8080` from this directory (ES modules require HTTP).
3. Open `http://localhost:8080/index.html`.
4. Start your FastAPI backend and expose the API contract in `API_CONTRACT.md`. Edit `assets/config.js` to use `http://localhost:8000/api/v1` for a separate development server. Configure backend CORS to allow the exact frontend origin and credentials. For deployment, serve static frontend and `/api/v1` from the same HTTPS origin (the default config).

Without the API, public pages and navigation render, but protected pages cannot load real data or submit actions. No sample admin account, mock booking, dummy room password or pretend AI output is supplied. The sidebar can be opened and fully closed on desktop and mobile; desktop state is remembered. User-facing times are formatted in Indian Standard Time, AM/PM; timestamps sent to the API are ISO 8601 UTC instants.

## Workflow

Admin signs in → creates a tournament (manual or AI plan + approval) → defines rounds and match starts → opens registration → player registers a four-person squad and chooses a numbered tournament slot → admin manages advancing squads → publishes room credentials per match → server sends emails to eligible registered recipients → player views credentials → admin enters scores or requests AI extraction, reviews draft and publishes → server calculates standings → player submits dispute → admin retrieves evidence and resolves.

Tournament booking is once per squad per tournament, not once per match. The frontend allows up to 100 matches per round, with as many rounds as needed, and generates start times at a specified interval. Qualification is manual; no group brackets or automatic advancement are assumed. Scoring defaults are configured in settings; server must snapshot the rules for each tournament. The tournament creation form validates duplicate starts within an event; server must validate all business rules and schedule constraints.

## Source structure

- `index.html`, `login.html`, `register.html`: public pages
- `admin-*.html`: 13 admin pages, including dedicated tournament creation
- `player-*.html`: 10 player pages
- `assets/style.css`: responsive layout, colors, sidebar and reusable component styling
- `assets/app.js`: page handlers, form validation, time conversion, API data rendering and navigation
- `assets/api.js`: HTTP transport, credentials, errors and CSRF header
- `assets/config.js`: API base URL
- `API_CONTRACT.md`: expected endpoints, fields and security requirements

## Boundaries

This package is frontend source, not the FastAPI backend. Authentication, database transaction safety, authorization, email delivery, AI orchestration, screenshot extraction and evidence retrieval must be implemented server-side. Admin accounts must be provisioned on the server; public registration creates player accounts only. Do not expose room credentials to unqualified squads; frontend hiding is not an authorization mechanism. The frontend supports cancellation if permitted by the API. Payments and automatic group brackets are outside the current scope.
