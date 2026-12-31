"""Contacts: one record per email in gtm.os_documents, coll 'crm_contacts'."""
import re, json, datetime
from db import conn

EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[A-Za-z]{2,}$")
STAGES = ("New", "Contacted", "Replied", "Meeting", "Pilot", "Customer", "Not now")


def listing():
    with conn() as c: rows = c.execute("select data from gtm.os_documents where coll='crm_contacts' order by updated_at desc limit 20000").fetchall()
    return [r["data"] for r in rows]


def add(people, source, tag=""):
    """Adds new people; for existing ones only fills blank fields, so stage and notes are kept."""
    if not people: return 0
    today = datetime.date.today().isoformat()
    docs = [(p["email"], json.dumps({**{k: p.get(k, "") for k in ("email", "first_name", "last_name", "company", "title")}, "stage": "New", "note": "", "source": source, "added": today})) for p in people]
    with conn() as c, c.cursor() as cur:
        cur.executemany("""insert into gtm.os_documents(coll,id,data,updated_by) values('crm_contacts',%s,%s::jsonb,'dashboard')
            on conflict(coll,id) do update set data = gtm.os_documents.data || coalesce((select jsonb_object_agg(key,value) from jsonb_each(excluded.data)
              where key in ('first_name','last_name','company','title') and value <> '""'::jsonb and coalesce(gtm.os_documents.data->>key,'')=''), '{}'::jsonb)""", docs)
    if tag:
        with conn() as c:
            c.execute("""update gtm.os_documents set data = data || jsonb_build_object('tags', coalesce(data->'tags','[]'::jsonb) || to_jsonb(%s::text))
                where coll='crm_contacts' and id = any(%s) and not coalesce(data->'tags','[]'::jsonb) ? %s""", (tag, [p["email"] for p in people], tag))
    return len(docs)


def update(email, fields):
    patch = {}
    if fields.get("stage") in STAGES: patch["stage"] = fields["stage"]
    if fields.get("note") is not None: patch["note"] = str(fields["note"])[:2000]
    if not patch: return {"error": "nothing to change"}
    with conn() as c:
        n = c.execute("update gtm.os_documents set data = data || %s::jsonb, updated_at=clock_timestamp() where coll='crm_contacts' and id=%s", (json.dumps(patch), str(email))).rowcount
    return {"ok": True} if n else {"error": "no such contact"}
