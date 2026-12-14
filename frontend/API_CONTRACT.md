# ArenaAI frontend API contract

Base `/api/v1`. JSON unless specified; list endpoints return arrays, not `{items:[]}`. Object IDs may be strings or integers (use stable IDs). Timestamps are ISO 8601 with offsets or `Z`. Use 204 for successful mutation without data. Error response `{ "detail": "Human-readable reason" }` and HTTP status. All authenticated endpoints use HttpOnly session cookies; `/auth/me` returns `csrf_token` which frontend sends as `X-CSRF-Token` for writes. Backend must enforce authorization, CSRF, secure cookie settings, request validation, rate limits, idempotency where needed and audit logs. For cross-origin local development, explicitly allow the frontend origin, credentials and required headers.

## Authentication and dashboard

| Method | Path | Body / response |
|---|---|---|
| POST | `/auth/register` | `{name,email,password}` → player account only |
| POST | `/auth/login` | `{email,password}` → `{role:"admin" or "player"}` plus session cookie |
| GET | `/auth/me` | `{id,name,email,role,csrf_token}`; 401 if unauthenticated |
| POST | `/auth/logout` | revoke session |
| GET | `/admin/dashboard` | `{metrics:{tournaments,bookings,upcoming_matches,open_disputes},upcoming_matches:[],recent_bookings:[]}` |
| GET | `/me/dashboard` | `{metrics:{active_bookings,upcoming_matches,open_disputes},upcoming_matches:[],active_bookings:[]}` |

Upcoming match row: `{id,tournament_id,tournament_name,round_name,number,starts_at,map,room_status}`. Booking row: `{id,tournament_id,tournament_name,team_name,slot,status,starts_at,created_at,can_cancel,captain_name,captain_email}`. Server returns only records accessible to current user.

## Tournaments and rounds

| Method | Path | Body / response |
|---|---|---|
| GET | `/tournaments` | tournament summaries: `{id,name,type,capacity,booked_count,round_count,match_count,starts_at,registration_status}` |
| POST | `/tournaments` | `{name,type,capacity,registration_status,rules,rounds:[{name,matches:[{starts_at,map}]}]}` → `{id}` |
| GET | `/tournaments/{id}` | summary plus `{rules,rounds:[{id,name,matches:[{id,number,starts_at,map,room_status}]}]}` |
| PATCH | `/tournaments/{id}` | `{registration_status}` |
| POST | `/tournaments/{id}/rounds` | `{name,matches:[{starts_at,map}]}` |
| POST | `/rounds/{id}/matches` | `{matches:[{starts_at,map}]}` |
| GET | `/rounds/{id}/qualification` | `{bookings:[{id,team_name,eligible}]}` |
| PUT | `/rounds/{id}/qualification` | `{booking_ids:[...]}` |

`type` is `scrim` or `tournament`; registration status is `draft`, `open`, `closed`, `completed` or `cancelled`. New tournaments are created atomically, with numbered slots and rounds/matches. Validate role, schedule, tournament capacity, qualification and lifecycle transitions; do not allow changes that invalidate published results or room access.

## Slots, teams and profiles

| Method | Path | Body / response |
|---|---|---|
| GET | `/tournaments/{id}/slots` | `[{number,status,team_name?}]`; status `available`, `booked`, or `blocked` |
| GET | `/tournaments/{id}/bookings` | admin booking rows |
| POST | `/tournaments/{id}/bookings` | `{slot,team_id}` → confirmed booking; 409 if unavailable or conflicting registration |
| DELETE | `/bookings/{id}` | authorized admin cancellation |
| GET | `/me/bookings` | own booking rows |
| DELETE | `/me/bookings/{id}` | authorized player cancellation if allowed |
| GET | `/teams` | `[{id,name,captain_name,captain_email,player_count,status}]` |
| GET | `/teams/{id}` | squad detail with `players` |
| GET | `/me/team` | squad detail or JSON null if no team |
| PUT | `/me/team` | `{name,captain_name,captain_email,players:[{name,uid,email}]}` |
| GET / PUT | `/me/profile` | `{name,email,email_notifications}` |

Use atomic database transactions, uniqueness for active tournament/slot and tournament/team bookings, and ownership checks. For a conflict, return 409; never double-book. Do not trust team ID or slot passed by client. Check team roster and distinct UIDs. Team detail includes `id`. Protect personal email addresses; player slot lists should omit other teams' private data.

## Room credentials and scores

| Method | Path | Body / response |
|---|---|---|
| GET | `/matches/{id}/room` | `{status,room_id,published_at,recipients:[{team_name,email,status,updated_at}]}`; pending room returns object with empty recipients |
| PUT | `/matches/{id}/room` | `{room_id,password,notify}`; persist securely and enqueue eligible recipients' emails if notify |
| GET | `/me/room-credentials` | `[{match_id,tournament_name,round_name,number,starts_at,slot,room_id,password}]` only eligible published credentials |
| GET | `/matches/{id}/results` | `{eligible:[{booking_id,team_name}],results:[{booking_id,placement,kills}]}` |
| POST | `/matches/{id}/results/extract` | multipart `screenshot` → `{results:[{booking_id,placement,kills}]}`; incomplete extraction is allowed; no auto-publication |
| PUT | `/matches/{id}/results` | `{results:[{booking_id,placement,kills}]}`; validate unique placements, match eligibility, nonnegative kills and rules; publish transactionally |
| GET | `/tournaments/{id}/leaderboard?round_id=...` | `[{rank,team_name,matches,booyahs,kills,placement_points,total_points}]`; omit round_id for overall ranking |

Credential endpoints are sensitive; enforce server-side eligibility and authorization on every request, avoid logging credentials, and return `Cache-Control: no-store`. Never email all users indiscriminately. Track actual delivery states (`queued`, `sent`, `failed`) and avoid duplicate sends. AI extraction output is not trusted until human verification. Compute points and rankings deterministically on the backend.

## AI plans, disputes, analytics, settings

| Method | Path | Body / response |
|---|---|---|
| POST | `/ai/tournament-plans` | `{instruction}` → `{id,approvable,message,tournaments:[{name,type,capacity,rounds:[{name,matches:[{starts_at,map}]}]}]}` |
| POST | `/ai/tournament-plans/{id}/approve` | create stored validated plan atomically; idempotent; server must check ownership, approval and expiry |
| GET | `/disputes` | admin dispute rows `{id,tournament_name,team_name,subject,status,resolution}` |
| GET | `/disputes/{id}` | dispute row plus `{match_label,description}` |
| POST | `/disputes/{id}/analysis` | `{recommendation,evidence:[{source,excerpt}]}`; evidence-based suggestion only |
| POST | `/disputes/{id}/resolve` | `{resolution}`; authorized decision |
| GET | `/me/disputes` | own dispute rows |
| POST | `/me/disputes` | multipart `match_id`, `subject`, `description`, optional `evidence` image |
| GET | `/admin/analytics?from=YYYY-MM-DD&to=YYYY-MM-DD` | `{metrics:{total_tournaments,confirmed_bookings,occupancy_percent,completed_matches},tournaments:[{name,capacity,bookings,occupancy_percent,completed_matches,disputes}]}`; dates optional |
| GET / PUT | `/admin/settings` | `{organizer_name,contact_email,kill_points,reminder_minutes,placement_points:[...]}` |

AI must ask for clarification when dates or AM/PM are ambiguous. The frontend displays `message` and only exposes approve if `approvable` is true and an ID exists. Never let model-generated text directly update the database or send credentials. Use controlled tools, approval, validation, audit and server-side idempotency. Snapshot tournament scoring rules; defaults do not retroactively alter published results. Validate image size/content server-side and keep uploaded evidence private.
