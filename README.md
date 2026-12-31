# GTM OS

The GTM OS dashboard: one page behind a shared password.

**What is real:** Leads and Do not contact load from the database and save to it. **Every other screen shows sample data**, and the bar at the bottom right says so.

## Files
| File | What it does |
|---|---|
| `app.py` | Server and sign-in |
| `leads.py` | Builds the page; loads and saves leads and Do not contact |
| `contacts.py` | Contact records |
| `db.py`, `schema.sql` | Database connection and tables |
| `web/design.dc.html` | The design. Replace it with a newer export, then run `python web/build.py` |
| `web/logic.js`, `web/template.json` | Made by `web/build.py`. Do not edit by hand |
| `web/runtime.js`, `web/save.js` | Draws the design in the browser; sends changes to the server |

## Run it
Set the three variables in `.env.example`, then:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python db.py                      # creates any missing tables
.venv/bin/uvicorn app:app --port 8000
```

Tests need no database: `.venv/bin/python -m unittest discover tests`

## Deploy
Its own Railway project, with its own Postgres database in the same project. On the gtm-os service set:

| Variable | Value |
|---|---|
| `APP_PASSWORD` | The sign-in password |
| `APP_SECRET` | A long random string |
| `SUPABASE_DB_URL` | `${{Postgres.DATABASE_URL}}` (any Postgres address works) |

`railway.json` runs `python db.py` before each deploy, which creates missing tables and never changes existing data. If the database cannot be reached, the deploy stops.

## Good to know
- Removing a lead hides it here. The contact or LinkedIn record is kept.
- Do not contact also unsubscribes matching emails (`mail_unsub`) and marks matching LinkedIn people `not_icp`. Taking an entry off the list does not undo that.
- Contacts are in `gtm.os_documents` (`crm_contacts`). LinkedIn leads are rows in `gtm.li_connections` with status `icp`.
