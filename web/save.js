/* Saves changes to real leads (never the design's sample people) and to Do not contact. */
"use strict";
function nextSave(app, saved, note) {
  app.state.log = { ...app.state.log, ...saved.log };
  app.state.dnc = [...saved.dnc, ...app.state.dnc];
  const fake = (v) => /\.example$/i.test(v || "");
  const real = (l) => !window.SAMPLE_IDS.has(l.id) && !fake(l.email) && !fake(l.dom);
  const pack = (l, log) => ({ ...l, log: log[l.id] || [] });
  const snap = () => ({
    leads: new Map(app.state.leads.filter(real).map((l) => [l.id, pack(l, app.state.log)])),
    dnc: app.state.dnc.filter((d) => d.v && !fake(d.v)),
  });
  let last = snap(), seen = [app.state.leads, app.state.log, app.state.dnc], queue = Promise.resolve(), waiting = 0;
  const send = (body) => {
    waiting++;
    queue = queue.then(async () => {
      const r = await fetch("/api/leads/save", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      if (!r.ok) throw new Error(r.status === 401 ? "sign in again" : "error " + r.status);
      note("");
    }).catch((e) => note("A change was not saved (" + e.message + "). Reload before going on.")).finally(() => waiting--);
  };
  const before = app.componentDidUpdate;
  app.componentDidUpdate = function () {
    before && before.call(this);
    const s = this.state;
    if (s.leads === seen[0] && s.log === seen[1] && s.dnc === seen[2]) return;
    seen = [s.leads, s.log, s.dnc];
    const now = snap();
    const upsert = [...now.leads].filter(([id, l]) => JSON.stringify(l) !== JSON.stringify(last.leads.get(id))).map(([, l]) => l);
    const remove = [...last.leads].filter(([id]) => !now.leads.has(id)).map(([, l]) => l);
    const dnc = JSON.stringify(now.dnc) === JSON.stringify(last.dnc) ? null : now.dnc;
    last = now;
    if (upsert.length || remove.length || dnc) send({ upsert, remove, dnc });
  };
  addEventListener("beforeunload", (e) => { if (waiting) e.preventDefault(); });
}
