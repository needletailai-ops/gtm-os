"""The GTM OS dashboard page (web/) and its leads. Leads are real and save: contacts and ICP LinkedIn connections, with
edits kept in gtm.os_documents ('next_leads', 'next_dnc'). Every other screen still shows the design's sample data, and
the bar says so."""
import hashlib, json, pathlib, secrets, datetime
from fastapi.responses import HTMLResponse
import contacts as contacts_db
from db import conn

FIELDS = ("name", "title", "role", "co", "dom", "loc", "pms", "st", "status", "owner", "src", "email")
STAGE = {"Contacted": "Contacted", "Replied": "Replied", "Meeting booked": "Meeting", "Customer": "Customer"}

HERE = pathlib.Path(__file__).parent / "web"
STATUS = {"New": "New", "Contacted": "Contacted", "Replied": "Replied", "Meeting": "Meeting booked",
          "Pilot": "Meeting booked", "Customer": "Customer", "Not now": "Nurture"}


def lead_rows(contacts, today=None):
    """Our contact records as the arguments of the design's mk(): id, name, title, role, company, domain, locations,
    software, state, status, owner, source, days ago, email. Unknown values stay blank rather than invented."""
    today = today or datetime.date.today()
    rows = []
    for i, c in enumerate(contacts):
        email = c.get("email", "")
        name = " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x) or email.split("@")[0]
        dom = email.partition("@")[2]
        try: ago = (today - datetime.date.fromisoformat(c.get("added", ""))).days
        except ValueError: ago = 0
        rows.append([f"c:{email}", name, c.get("title", ""), "", c.get("company") or dom, dom, 1, "", "",
                     STATUS.get(c.get("stage"), "New"), "Unassigned", c.get("source", ""), ago, email])
    return rows


def short(text, n=60): return text if len(text) <= n else text[:n - 1].rstrip() + "\u2026"


def linkedin_rows(people):
    """Reviewed LinkedIn connections that match our ICP, in the same shape. No email or location count is known."""
    rows = []
    for p in people:
        company = p.get("company") or ""
        key = "".join(ch for ch in company.lower() if ch.isalnum()) or f"person{p['id']}"
        rows.append([f"n:{p['id']}", p.get("name") or "Unnamed", short(p.get("title") or p.get("headline") or ""), "",
                     company or "Practice not listed", key, 0, "", "", "New", "Unassigned", "LinkedIn", 0, ""])
    return rows


def icp_connections(limit=500, keep=()):
    """The best ICP matches, plus any connection we have saved something about (`keep`), whatever its status now."""
    with conn() as c:
        top = c.execute("""select id,name,headline,title,company from gtm.li_connections
            where status='icp' and not is_customer order by icp_score desc, name limit %s""", (limit,)).fetchall()
        have = {r["id"] for r in top}
        more = [i for i in keep if i not in have]
        if more: top += c.execute("select id,name,headline,title,company from gtm.li_connections where id = any(%s)", (more,)).fetchall()
    return top


def key_of(lead):
    """A lead's lasting key: its own id once saved, else its email, else name and practice."""
    i, email = str(lead.get("id", "")), str(lead.get("email", "")).strip().lower()
    if i.startswith(("n:", "c:", "u:")): return i
    if contacts_db.EMAIL_RE.match(email): return "c:" + email
    return "u:" + f"{lead.get('name', '')}|{lead.get('co', '')}".lower()[:200]


def merge(rows, saved, today=None):
    """Base rows (contacts and connections) with what was saved over them, in mk() order. `saved` is key -> record.
    Removed leads are left out; leads that exist only here are added at the top."""
    today = today or datetime.date.today()
    order = ("id", "name", "title", "role", "co", "dom", "loc", "pms", "st", "status", "owner", "src", "ago", "email")
    base = {r[0]: dict(zip(order, r)) for r in rows}
    new = []
    for key, rec in saved.items():
        if key not in base:
            # A contact deleted from the contacts table stays deleted here.
            if not (key.startswith("u:") or (key.startswith("c:") and rec.get("created"))): continue
            base[key] = {"id": key, "ago": 0}
            try: base[key]["ago"] = (today - datetime.date.fromisoformat(rec.get("created", ""))).days
            except ValueError: pass
            new.append(key)
        if rec.get("deleted"): del base[key]
        else: base[key].update({f: rec[f] for f in FIELDS if f in rec})
    keys = [k for k in new if k in base] + [k for k in base if k not in new]
    return [[base[k].get(f, "") for f in order] for k in keys]


def _docs(coll):
    with conn() as c: return {r["id"]: r["data"] for r in c.execute("select id,data from gtm.os_documents where coll=%s", (coll,)).fetchall()}


def _put(coll, key, data):
    with conn() as c:
        c.execute("""insert into gtm.os_documents(coll,id,data,updated_by) values(%s,%s,%s::jsonb,'gtm-os')
            on conflict(coll,id) do update set data = gtm.os_documents.data || excluded.data, updated_at = clock_timestamp()""",
                  (coll, key, json.dumps(data)))


def save(body):
    """Stores changed and removed leads, and the Do not contact list, and keeps the contact records in step."""
    upsert, remove, dnc = body.get("upsert") or [], body.get("remove") or [], body.get("dnc")
    if len(upsert) + len(remove) > 5000 or len(dnc or []) > 5000: raise ValueError("too many changes at once")
    contacts = {c["email"] for c in contacts_db.listing()}
    today = datetime.date.today().isoformat()
    for lead in upsert:
        key = key_of(lead)
        rec = {f: (lead[f] if isinstance(lead[f], (int, float)) else str(lead[f])[:300]) for f in FIELDS if f in lead}
        rec.update(deleted=False, log=list(lead.get("log") or [])[:200])
        email = key[2:] if key.startswith("c:") else ""
        if email and email not in contacts:
            first, _, last = str(lead.get("name", "")).partition(" ")
            contacts_db.add([{"email": email, "first_name": first, "last_name": last, "company": lead.get("co", ""), "title": lead.get("title", "")}], "GTM OS")
            rec["created"] = today
        if key.startswith("u:") and key not in _docs("next_leads"): rec["created"] = today
        _put("next_leads", key, rec)
        if email and lead.get("status") in STAGE: contacts_db.update(email, {"stage": STAGE[lead["status"]]})
    # Removing only hides the person in GTM OS; the contact and the LinkedIn connection are kept.
    for lead in remove: _put("next_leads", key_of(lead), {"deleted": True})
    if dnc is not None: block(dnc)
    return {"ok": True, "saved": len(upsert), "removed": len(remove)}


def unsubscribe(email, why):
    """One record per address (its id is a hash of the address). Never overwritten, so the first reason is kept."""
    email = email.lower()
    with conn() as c:
        c.execute("insert into gtm.os_documents(coll,id,data,updated_by) values('mail_unsub',%s,%s::jsonb,'gtm-os') on conflict do nothing",
                  (hashlib.sha256(email.encode()).hexdigest()[:24],
                   json.dumps({"email": email, "why": why, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")})))


def block(dnc):
    """Keeps the list, unsubscribes the emails and marks LinkedIn people not to be approached, so anything that sends
    from this database skips them. Taking an entry off the list does not undo either."""
    entries = [{k: str(d.get(k, ""))[:200] for k in ("v", "r", "by")} for d in dnc if d.get("v")]
    _put("next_dnc", "list", {"entries": entries})
    values = {e["v"].lower() for e in entries}
    contacts = [c["email"] for c in contacts_db.listing()]
    for email in set(contacts) | {v for v in values if "@" in v}:
        if email in values or email.partition("@")[2] in values: unsubscribe(email, "Do not contact (GTM OS)")
    ids = [int(v[2:]) for v in values if v.startswith("n:") and v[2:].isdigit()]
    companies = [v for v in values if "@" not in v and "." not in v and not v.startswith("n:")]
    if ids or companies:
        with conn() as c:
            c.execute("""update gtm.li_connections set override='not_icp', status='not_icp'
                where id = any(%s) or lower(regexp_replace(coalesce(company,''), '[^a-zA-Z0-9]', '', 'g')) = any(%s)""", (ids, companies))


def _safe(text): return text.replace("</", "<\\/")


def render(rows, start="home", saved=None):
    saved = saved or {"log": {}, "dnc": []}
    nonce = secrets.token_hex(16)
    real = f"window.REAL_LEADS={_safe(json.dumps(rows))};" if rows else ""
    note = ("Leads are real and save" if rows else "No real leads loaded, so leads are samples") + "; other screens show sample data."
    boot = "window.APP=dcStart(Component," + _safe((HERE / "template.json").read_text(encoding="utf-8")) + \
           ",{pal:'ocean',start:" + _safe(json.dumps(start)) + "},document.getElementById('app'));" + \
           "nextSave(APP," + _safe(json.dumps(saved)) + ",(t)=>{const e=document.getElementById('err');e.textContent=t;e.hidden=!t;});" + \
           "document.getElementById('signout').onclick=async(e)=>{e.preventDefault();await fetch('/api/logout',{method:'POST'});location.reload();};"
    scripts = "".join(f'<script nonce="{nonce}">{s}</script>' for s in (
        (HERE / "runtime.js").read_text(encoding="utf-8"), (HERE / "save.js").read_text(encoding="utf-8"), real + (HERE / "logic.js").read_text(encoding="utf-8"), boot))
    html = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>GTM OS</title><style>body{margin:0}#bar{position:fixed;bottom:12px;right:12px;z-index:9999;background:#12263f;color:#fff;'
            'font:12px system-ui;padding:8px 12px;border-radius:8px;box-shadow:0 2px 10px #0004}#bar a{color:#9dbfe9;margin-left:10px}</style></head>'
            f'<body><div id="app"></div><div id="err" hidden style="position:fixed;bottom:60px;right:12px;z-index:9999;background:#b3261e;color:#fff;font:13px system-ui;padding:10px 14px;border-radius:8px"></div><div id="bar">{note}<a href="#" id="signout">Sign out</a></div>{scripts}</body></html>')
    csp = (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
           "img-src 'self' data: blob:; connect-src 'self'; form-action 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'self'")
    return HTMLResponse(html, headers={"Content-Security-Policy": csp, "Cache-Control": "no-store"})


def load():
    saved = _docs("next_leads")
    base = lead_rows(contacts_db.listing())
    keep = [int(k[2:]) for k in saved if k.startswith("n:") and k[2:].isdigit()]
    rows = merge(base + linkedin_rows(icp_connections(keep=keep)), saved)
    dnc = (_docs("next_dnc").get("list") or {}).get("entries", [])
    return rows, {"log": {k: v["log"] for k, v in saved.items() if v.get("log")}, "dnc": dnc}


def page():
    rows, saved = load()
    return render(rows, saved=saved)
