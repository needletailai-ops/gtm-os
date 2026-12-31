/* Draws the design's template: {{holes}}, <sc-if>, <sc-for> and the DCLogic base class the screens are written for. */
"use strict";
class DCLogic {
  constructor(props) { this.props = props || {}; this.state = {}; }
  setState(next, done) {
    Object.assign(this.state, typeof next === "function" ? next(this.state, this.props) : next);
    if (done) (this._after = this._after || []).push(done);
    this.forceUpdate();
  }
  forceUpdate() { if (!this._queued) { this._queued = true; queueMicrotask(() => { this._queued = false; dcRender(this); }); } }
}

const SVGNS = "http://www.w3.org/2000/svg";
const HOLE = /\{\{\s*([^}]*?)\s*\}\}/g;
const ONE = /^\{\{\s*([^}]*?)\s*\}\}$/;

function dcLookup(scope, path) {
  if (path === "true") return true;
  if (path === "false") return false;
  if (/^-?\d+(\.\d+)?$/.test(path)) return Number(path);
  let v = scope;
  for (const k of path.split(".")) { if (v == null) return undefined; v = v[k]; }
  return v;
}
function dcValue(raw, scope) {
  const one = ONE.exec(raw);
  if (one) return dcLookup(scope, one[1]);
  return raw.replace(HOLE, (_, p) => { const v = dcLookup(scope, p); return v == null || v === false ? "" : String(v); });
}

function dcExpand(node, scope, svg, out) {
  if (typeof node === "string") {
    const v = dcValue(node, scope);
    if (v != null && v !== false && v !== true && v !== "") out.push(String(v));
    return;
  }
  if (node.t === "sc-if") {
    if (dcValue(node.a.value || "", scope)) for (const c of node.c) dcExpand(c, scope, svg, out);
    return;
  }
  if (node.t === "sc-for") {
    const list = dcValue(node.a.list || "", scope) || [];
    Array.from(list).forEach((item, i) => {
      const inner = Object.create(scope);
      inner[node.a.as] = item; inner.$index = i;
      for (const c of node.c) dcExpand(c, inner, svg, out);
    });
    return;
  }
  const isSvg = svg || node.t === "svg";
  const props = {};
  for (const k in node.a) props[k] = dcValue(node.a[k], scope);
  const kids = [];
  for (const c of node.c) dcExpand(c, scope, isSvg, kids);
  out.push({ t: node.t, svg: isSvg, a: props, c: kids, mark: (node.a.class || "") + "|" + (node.a["aria-label"] || "") + "|" + (node.a.type || "") });
}

function dcEventName(el, name) {
  if (name !== "onchange") return name.slice(2);
  if (el.tagName === "TEXTAREA") return "input";
  if (el.tagName === "INPUT" && !["checkbox", "radio", "file", "date", "time"].includes(el.type)) return "input";
  return "change";
}

function dcApply(el, v) {
  const old = el._a || {};
  for (const k in old) if (!(k in v.a)) {
    if (k.startsWith("on")) el._h && delete el._h[dcEventName(el, k)];
    else if (k !== "ref") el.removeAttribute(k);
  }
  for (const k in v.a) {
    const val = v.a[k];
    if (k.startsWith("on")) {
      const ev = dcEventName(el, k);
      el._h = el._h || {};
      if (!(ev in el._h)) el.addEventListener(ev, (e) => { const f = el._h && el._h[ev]; if (f) f(e); });
      el._h[ev] = val;
    } else if (k === "ref") {
      if (typeof val === "function" && el._ref !== val) { el._ref = val; val(el); }
    } else if (k === "value") {
      if (el.tagName !== "SELECT") { const s = val == null ? "" : String(val); if (el.value !== s) el.value = s; if (el.tagName === "OPTION") el.setAttribute("value", s); }
    } else if (k === "checked") {
      el.checked = !!val;
    } else if (k === "disabled") {
      el.disabled = val !== false && val !== "false" && val != null && val !== 0;
    } else if (val == null || val === false) {
      el.removeAttribute(k);
    } else if (old[k] !== val) {
      el.setAttribute(k, val === true ? "true" : String(val));
    }
  }
  el._a = v.a;
}

function dcNode(v) {
  if (typeof v === "string") return document.createTextNode(v);
  const el = v.svg ? document.createElementNS(SVGNS, v.t) : document.createElement(v.t);
  el._mark = v.mark;
  if (v.a.type) el.setAttribute("type", v.a.type);
  dcPatch(el, v);
  return el;
}
function dcPatch(el, v) {
  dcApply(el, v);
  dcChildren(el, v.c);
  if (v.t === "select" && "value" in v.a) el.value = v.a.value == null ? "" : String(v.a.value);
}
function dcChildren(parent, kids) {
  for (let i = 0; i < kids.length; i++) {
    const v = kids[i], cur = parent.childNodes[i];
    if (!cur) parent.appendChild(dcNode(v));
    else if (typeof v === "string") {
      if (cur.nodeType !== 3) parent.replaceChild(dcNode(v), cur);
      else if (cur.nodeValue !== v) cur.nodeValue = v;
    } else if (cur.nodeType !== 1 || cur.localName !== v.t || cur._mark !== v.mark) parent.replaceChild(dcNode(v), cur);
    else dcPatch(cur, v);
  }
  while (parent.childNodes.length > kids.length) parent.removeChild(parent.lastChild);
}

let dcTree, dcRoot;
function dcRender(c) {
  const out = [];
  const scope = Object.assign(Object.create(null), c.props, c.renderVals());
  for (const n of dcTree.c) dcExpand(n, scope, false, out);
  dcChildren(dcRoot, out);
  if (c._mounted) c.componentDidUpdate && c.componentDidUpdate();
  else { c._mounted = true; c.componentDidMount && c.componentDidMount(); }
  const after = c._after; c._after = null; after && after.forEach((f) => f());
}
function dcStart(Component, tpl, props, root) {
  dcTree = tpl.tree; dcRoot = root;
  document.head.insertAdjacentHTML("beforeend", tpl.helmet);
  const c = new Component(props);
  dcRender(c);
  return c;
}
