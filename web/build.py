"""Turns design.dc.html (the GTM OS design canvas, copied unchanged) into template.json and logic.js.
Run again after replacing design.dc.html with a newer export."""
import json, pathlib, re
from html.parser import HTMLParser

HERE = pathlib.Path(__file__).parent
VOID = {"br", "input", "img", "hr", "meta", "link", "source", "wbr", "col"}
CASE = {"viewbox": "viewBox", "preserveaspectratio": "preserveAspectRatio"}


class Tree(HTMLParser):
    """Keeps the nesting as written (a browser would move <sc-for> out of a <table>)."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = {"t": "div", "a": {}, "c": []}; self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = {"t": tag, "a": {CASE.get(k, k): v or "" for k, v in attrs if not k.startswith("hint-")}, "c": []}
        self.stack[-1]["c"].append(node)
        if tag not in VOID: self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.stack.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i]["t"] == tag: del self.stack[i:]; return

    def handle_data(self, data):
        if data.strip() == "" and "\n" in data: return
        self.stack[-1]["c"].append(data)


src = (HERE / "design.dc.html").read_text(encoding="utf-8")
body = src[src.index("<x-dc>") + 6:src.index("</x-dc>")]
helmet = body[body.index("<helmet>") + 8:body.index("</helmet>")]
tree = Tree(); tree.feed(body[body.index("</helmet>") + 9:])
(HERE / "template.json").write_text(json.dumps({"helmet": helmet, "tree": tree.root}, separators=(",", ":")), encoding="utf-8")

m = re.search(r'<script type="text/x-dc" data-dc-script[^>]*>(.*)</script>', src, re.S)
js = m.group(1)
# Real contacts are added beside the sample leads, which the other screens' sample data points at;
# the Leads table then shows only the real ones. Their ids start with "r", and they keep their real email.
def swap(old, new):
    global js
    assert old in js, "the design changed, update build.py: " + old
    js = js.replace(old, new, 1)


swap("const LEADS = [", "const SAMPLE = [")
start = js.index("const SAMPLE = [")
end = js.index("const FILE = [")
js = js[:end] + "const REAL = (window.REAL_LEADS || []).map((x) => ({ ...mk(...x.slice(0, 13)), email: x[13] }));\nconst LEADS = [...REAL, ...SAMPLE];\nwindow.SAMPLE_IDS = new Set(SAMPLE.map((l) => l.id));\n" + js[end:]
# "All leads" (no list chosen) is the real people only, when there are any.
swap("inList(x) { return !x ? this.state.leads :", "allLeads() { const r = this.state.leads.filter((l) => !window.SAMPLE_IDS.has(l.id)); return REAL.length ? r : this.state.leads; }\n  inList(x) { return !x ? this.allLeads() :")
swap("n: x.id === 'all' ? s.leads.length :", "n: x.id === 'all' ? this.allLeads().length :")
swap("pCnt: s.leads.length,", "pCnt: this.allLeads().length,")
# A person with no email (LinkedIn) is blocked by their own id, never by a blank that matches everyone.
swap("this.state.dnc.find((d) => d.v === l.email || d.v === l.dom)", "this.state.dnc.find((d) => d.v && (d.v === l.email || d.v === l.dom || d.v === l.id))")
swap("dnc: [{ v: L0.email,", "dnc: [{ v: L0.email || L0.id,")
(HERE / "logic.js").write_text(js, encoding="utf-8")
print("ok", len(js))
