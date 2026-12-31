var fi = Object.defineProperty;
var di = (e, t, s) => t in e ? fi(e, t, { enumerable: !0, configurable: !0, writable: !0, value: s }) : e[t] = s;
var N = (e, t, s) => di(e, typeof t != "symbol" ? t + "" : t, s);
/**
* @vue/shared v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
/*! #__NO_SIDE_EFFECTS__ */
// @__NO_SIDE_EFFECTS__
function Gs(e) {
  const t = /* @__PURE__ */ Object.create(null);
  for (const s of e.split(",")) t[s] = 1;
  return (s) => s in t;
}
const J = {}, ft = [], Oe = () => {
}, hi = () => !1, os = (e) => e.charCodeAt(0) === 111 && e.charCodeAt(1) === 110 && // uppercase letter
(e.charCodeAt(2) > 122 || e.charCodeAt(2) < 97), Js = (e) => e.startsWith("onUpdate:"), ie = Object.assign, qs = (e, t) => {
  const s = e.indexOf(t);
  s > -1 && e.splice(s, 1);
}, pi = Object.prototype.hasOwnProperty, B = (e, t) => pi.call(e, t), P = Array.isArray, dt = (e) => ls(e) === "[object Map]", Yn = (e) => ls(e) === "[object Set]", F = (e) => typeof e == "function", Q = (e) => typeof e == "string", qe = (e) => typeof e == "symbol", Y = (e) => e !== null && typeof e == "object", Xn = (e) => (Y(e) || F(e)) && F(e.then) && F(e.catch), Zn = Object.prototype.toString, ls = (e) => Zn.call(e), gi = (e) => ls(e).slice(8, -1), Qn = (e) => ls(e) === "[object Object]", zs = (e) => Q(e) && e !== "NaN" && e[0] !== "-" && "" + parseInt(e, 10) === e, It = /* @__PURE__ */ Gs(
  // the leading comma is intentional so empty string "" is also included
  ",key,ref,ref_for,ref_key,onVnodeBeforeMount,onVnodeMounted,onVnodeBeforeUpdate,onVnodeUpdated,onVnodeBeforeUnmount,onVnodeUnmounted"
), as = (e) => {
  const t = /* @__PURE__ */ Object.create(null);
  return (s) => t[s] || (t[s] = e(s));
}, mi = /-(\w)/g, Je = as(
  (e) => e.replace(mi, (t, s) => s ? s.toUpperCase() : "")
), bi = /\B([A-Z])/g, at = as(
  (e) => e.replace(bi, "-$1").toLowerCase()
), er = as((e) => e.charAt(0).toUpperCase() + e.slice(1)), _s = as(
  (e) => e ? `on${er(e)}` : ""
), Ge = (e, t) => !Object.is(e, t), vs = (e, ...t) => {
  for (let s = 0; s < e.length; s++)
    e[s](...t);
}, tr = (e, t, s, n = !1) => {
  Object.defineProperty(e, t, {
    configurable: !0,
    enumerable: !1,
    writable: n,
    value: s
  });
}, _i = (e) => {
  const t = parseFloat(e);
  return isNaN(t) ? e : t;
};
let _n;
const cs = () => _n || (_n = typeof globalThis < "u" ? globalThis : typeof self < "u" ? self : typeof window < "u" ? window : typeof global < "u" ? global : {});
function ge(e) {
  if (P(e)) {
    const t = {};
    for (let s = 0; s < e.length; s++) {
      const n = e[s], r = Q(n) ? Si(n) : ge(n);
      if (r)
        for (const i in r)
          t[i] = r[i];
    }
    return t;
  } else if (Q(e) || Y(e))
    return e;
}
const vi = /;(?![^(]*\))/g, wi = /:([^]+)/, yi = /\/\*[^]*?\*\//g;
function Si(e) {
  const t = {};
  return e.replace(yi, "").split(vi).forEach((s) => {
    if (s) {
      const n = s.split(wi);
      n.length > 1 && (t[n[0].trim()] = n[1].trim());
    }
  }), t;
}
function ze(e) {
  let t = "";
  if (Q(e))
    t = e;
  else if (P(e))
    for (let s = 0; s < e.length; s++) {
      const n = ze(e[s]);
      n && (t += n + " ");
    }
  else if (Y(e))
    for (const s in e)
      e[s] && (t += s + " ");
  return t.trim();
}
const xi = "itemscope,allowfullscreen,formnovalidate,ismap,nomodule,novalidate,readonly", Ai = /* @__PURE__ */ Gs(xi);
function sr(e) {
  return !!e || e === "";
}
const nr = (e) => !!(e && e.__v_isRef === !0), O = (e) => Q(e) ? e : e == null ? "" : P(e) || Y(e) && (e.toString === Zn || !F(e.toString)) ? nr(e) ? O(e.value) : JSON.stringify(e, rr, 2) : String(e), rr = (e, t) => nr(t) ? rr(e, t.value) : dt(t) ? {
  [`Map(${t.size})`]: [...t.entries()].reduce(
    (s, [n, r], i) => (s[ws(n, i) + " =>"] = r, s),
    {}
  )
} : Yn(t) ? {
  [`Set(${t.size})`]: [...t.values()].map((s) => ws(s))
} : qe(t) ? ws(t) : Y(t) && !P(t) && !Qn(t) ? String(t) : t, ws = (e, t = "") => {
  var s;
  return (
    // Symbol.description in es2019+ so we need to cast here to pass
    // the lib: es2016 check
    qe(e) ? `Symbol(${(s = e.description) != null ? s : t})` : e
  );
};
/**
* @vue/reactivity v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
let pe;
class Ii {
  constructor(t = !1) {
    this.detached = t, this._active = !0, this.effects = [], this.cleanups = [], this._isPaused = !1, this.parent = pe, !t && pe && (this.index = (pe.scopes || (pe.scopes = [])).push(
      this
    ) - 1);
  }
  get active() {
    return this._active;
  }
  pause() {
    if (this._active) {
      this._isPaused = !0;
      let t, s;
      if (this.scopes)
        for (t = 0, s = this.scopes.length; t < s; t++)
          this.scopes[t].pause();
      for (t = 0, s = this.effects.length; t < s; t++)
        this.effects[t].pause();
    }
  }
  /**
   * Resumes the effect scope, including all child scopes and effects.
   */
  resume() {
    if (this._active && this._isPaused) {
      this._isPaused = !1;
      let t, s;
      if (this.scopes)
        for (t = 0, s = this.scopes.length; t < s; t++)
          this.scopes[t].resume();
      for (t = 0, s = this.effects.length; t < s; t++)
        this.effects[t].resume();
    }
  }
  run(t) {
    if (this._active) {
      const s = pe;
      try {
        return pe = this, t();
      } finally {
        pe = s;
      }
    }
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  on() {
    pe = this;
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  off() {
    pe = this.parent;
  }
  stop(t) {
    if (this._active) {
      this._active = !1;
      let s, n;
      for (s = 0, n = this.effects.length; s < n; s++)
        this.effects[s].stop();
      for (this.effects.length = 0, s = 0, n = this.cleanups.length; s < n; s++)
        this.cleanups[s]();
      if (this.cleanups.length = 0, this.scopes) {
        for (s = 0, n = this.scopes.length; s < n; s++)
          this.scopes[s].stop(!0);
        this.scopes.length = 0;
      }
      if (!this.detached && this.parent && !t) {
        const r = this.parent.scopes.pop();
        r && r !== this && (this.parent.scopes[this.index] = r, r.index = this.index);
      }
      this.parent = void 0;
    }
  }
}
function Ci() {
  return pe;
}
let G;
const ys = /* @__PURE__ */ new WeakSet();
class ir {
  constructor(t) {
    this.fn = t, this.deps = void 0, this.depsTail = void 0, this.flags = 5, this.next = void 0, this.cleanup = void 0, this.scheduler = void 0, pe && pe.active && pe.effects.push(this);
  }
  pause() {
    this.flags |= 64;
  }
  resume() {
    this.flags & 64 && (this.flags &= -65, ys.has(this) && (ys.delete(this), this.trigger()));
  }
  /**
   * @internal
   */
  notify() {
    this.flags & 2 && !(this.flags & 32) || this.flags & 8 || lr(this);
  }
  run() {
    if (!(this.flags & 1))
      return this.fn();
    this.flags |= 2, vn(this), ar(this);
    const t = G, s = we;
    G = this, we = !0;
    try {
      return this.fn();
    } finally {
      cr(this), G = t, we = s, this.flags &= -3;
    }
  }
  stop() {
    if (this.flags & 1) {
      for (let t = this.deps; t; t = t.nextDep)
        Zs(t);
      this.deps = this.depsTail = void 0, vn(this), this.onStop && this.onStop(), this.flags &= -2;
    }
  }
  trigger() {
    this.flags & 64 ? ys.add(this) : this.scheduler ? this.scheduler() : this.runIfDirty();
  }
  /**
   * @internal
   */
  runIfDirty() {
    Rs(this) && this.run();
  }
  get dirty() {
    return Rs(this);
  }
}
let or = 0, Ct, $t;
function lr(e, t = !1) {
  if (e.flags |= 8, t) {
    e.next = $t, $t = e;
    return;
  }
  e.next = Ct, Ct = e;
}
function Ys() {
  or++;
}
function Xs() {
  if (--or > 0)
    return;
  if ($t) {
    let t = $t;
    for ($t = void 0; t; ) {
      const s = t.next;
      t.next = void 0, t.flags &= -9, t = s;
    }
  }
  let e;
  for (; Ct; ) {
    let t = Ct;
    for (Ct = void 0; t; ) {
      const s = t.next;
      if (t.next = void 0, t.flags &= -9, t.flags & 1)
        try {
          t.trigger();
        } catch (n) {
          e || (e = n);
        }
      t = s;
    }
  }
  if (e) throw e;
}
function ar(e) {
  for (let t = e.deps; t; t = t.nextDep)
    t.version = -1, t.prevActiveLink = t.dep.activeLink, t.dep.activeLink = t;
}
function cr(e) {
  let t, s = e.depsTail, n = s;
  for (; n; ) {
    const r = n.prevDep;
    n.version === -1 ? (n === s && (s = r), Zs(n), $i(n)) : t = n, n.dep.activeLink = n.prevActiveLink, n.prevActiveLink = void 0, n = r;
  }
  e.deps = t, e.depsTail = s;
}
function Rs(e) {
  for (let t = e.deps; t; t = t.nextDep)
    if (t.dep.version !== t.version || t.dep.computed && (ur(t.dep.computed) || t.dep.version !== t.version))
      return !0;
  return !!e._dirty;
}
function ur(e) {
  if (e.flags & 4 && !(e.flags & 16) || (e.flags &= -17, e.globalVersion === Rt))
    return;
  e.globalVersion = Rt;
  const t = e.dep;
  if (e.flags |= 2, t.version > 0 && !e.isSSR && e.deps && !Rs(e)) {
    e.flags &= -3;
    return;
  }
  const s = G, n = we;
  G = e, we = !0;
  try {
    ar(e);
    const r = e.fn(e._value);
    (t.version === 0 || Ge(r, e._value)) && (e._value = r, t.version++);
  } catch (r) {
    throw t.version++, r;
  } finally {
    G = s, we = n, cr(e), e.flags &= -3;
  }
}
function Zs(e, t = !1) {
  const { dep: s, prevSub: n, nextSub: r } = e;
  if (n && (n.nextSub = r, e.prevSub = void 0), r && (r.prevSub = n, e.nextSub = void 0), s.subs === e && (s.subs = n, !n && s.computed)) {
    s.computed.flags &= -5;
    for (let i = s.computed.deps; i; i = i.nextDep)
      Zs(i, !0);
  }
  !t && !--s.sc && s.map && s.map.delete(s.key);
}
function $i(e) {
  const { prevDep: t, nextDep: s } = e;
  t && (t.nextDep = s, e.prevDep = void 0), s && (s.prevDep = t, e.nextDep = void 0);
}
let we = !0;
const fr = [];
function Ye() {
  fr.push(we), we = !1;
}
function Xe() {
  const e = fr.pop();
  we = e === void 0 ? !0 : e;
}
function vn(e) {
  const { cleanup: t } = e;
  if (e.cleanup = void 0, t) {
    const s = G;
    G = void 0;
    try {
      t();
    } finally {
      G = s;
    }
  }
}
let Rt = 0;
class Mi {
  constructor(t, s) {
    this.sub = t, this.dep = s, this.version = s.version, this.nextDep = this.prevDep = this.nextSub = this.prevSub = this.prevActiveLink = void 0;
  }
}
class Qs {
  constructor(t) {
    this.computed = t, this.version = 0, this.activeLink = void 0, this.subs = void 0, this.map = void 0, this.key = void 0, this.sc = 0;
  }
  track(t) {
    if (!G || !we || G === this.computed)
      return;
    let s = this.activeLink;
    if (s === void 0 || s.sub !== G)
      s = this.activeLink = new Mi(G, this), G.deps ? (s.prevDep = G.depsTail, G.depsTail.nextDep = s, G.depsTail = s) : G.deps = G.depsTail = s, dr(s);
    else if (s.version === -1 && (s.version = this.version, s.nextDep)) {
      const n = s.nextDep;
      n.prevDep = s.prevDep, s.prevDep && (s.prevDep.nextDep = n), s.prevDep = G.depsTail, s.nextDep = void 0, G.depsTail.nextDep = s, G.depsTail = s, G.deps === s && (G.deps = n);
    }
    return s;
  }
  trigger(t) {
    this.version++, Rt++, this.notify(t);
  }
  notify(t) {
    Ys();
    try {
      for (let s = this.subs; s; s = s.prevSub)
        s.sub.notify() && s.sub.dep.notify();
    } finally {
      Xs();
    }
  }
}
function dr(e) {
  if (e.dep.sc++, e.sub.flags & 4) {
    const t = e.dep.computed;
    if (t && !e.dep.subs) {
      t.flags |= 20;
      for (let n = t.deps; n; n = n.nextDep)
        dr(n);
    }
    const s = e.dep.subs;
    s !== e && (e.prevSub = s, s && (s.nextSub = e)), e.dep.subs = e;
  }
}
const Ds = /* @__PURE__ */ new WeakMap(), rt = Symbol(
  ""
), ks = Symbol(
  ""
), Dt = Symbol(
  ""
);
function se(e, t, s) {
  if (we && G) {
    let n = Ds.get(e);
    n || Ds.set(e, n = /* @__PURE__ */ new Map());
    let r = n.get(s);
    r || (n.set(s, r = new Qs()), r.map = n, r.key = s), r.track();
  }
}
function Pe(e, t, s, n, r, i) {
  const o = Ds.get(e);
  if (!o) {
    Rt++;
    return;
  }
  const l = (a) => {
    a && a.trigger();
  };
  if (Ys(), t === "clear")
    o.forEach(l);
  else {
    const a = P(e), f = a && zs(s);
    if (a && s === "length") {
      const u = Number(n);
      o.forEach((p, g) => {
        (g === "length" || g === Dt || !qe(g) && g >= u) && l(p);
      });
    } else
      switch ((s !== void 0 || o.has(void 0)) && l(o.get(s)), f && l(o.get(Dt)), t) {
        case "add":
          a ? f && l(o.get("length")) : (l(o.get(rt)), dt(e) && l(o.get(ks)));
          break;
        case "delete":
          a || (l(o.get(rt)), dt(e) && l(o.get(ks)));
          break;
        case "set":
          dt(e) && l(o.get(rt));
          break;
      }
  }
  Xs();
}
function ct(e) {
  const t = j(e);
  return t === e ? t : (se(t, "iterate", Dt), be(e) ? t : t.map(ne));
}
function us(e) {
  return se(e = j(e), "iterate", Dt), e;
}
const Ei = {
  __proto__: null,
  [Symbol.iterator]() {
    return Ss(this, Symbol.iterator, ne);
  },
  concat(...e) {
    return ct(this).concat(
      ...e.map((t) => P(t) ? ct(t) : t)
    );
  },
  entries() {
    return Ss(this, "entries", (e) => (e[1] = ne(e[1]), e));
  },
  every(e, t) {
    return De(this, "every", e, t, void 0, arguments);
  },
  filter(e, t) {
    return De(this, "filter", e, t, (s) => s.map(ne), arguments);
  },
  find(e, t) {
    return De(this, "find", e, t, ne, arguments);
  },
  findIndex(e, t) {
    return De(this, "findIndex", e, t, void 0, arguments);
  },
  findLast(e, t) {
    return De(this, "findLast", e, t, ne, arguments);
  },
  findLastIndex(e, t) {
    return De(this, "findLastIndex", e, t, void 0, arguments);
  },
  // flat, flatMap could benefit from ARRAY_ITERATE but are not straight-forward to implement
  forEach(e, t) {
    return De(this, "forEach", e, t, void 0, arguments);
  },
  includes(...e) {
    return xs(this, "includes", e);
  },
  indexOf(...e) {
    return xs(this, "indexOf", e);
  },
  join(e) {
    return ct(this).join(e);
  },
  // keys() iterator only reads `length`, no optimisation required
  lastIndexOf(...e) {
    return xs(this, "lastIndexOf", e);
  },
  map(e, t) {
    return De(this, "map", e, t, void 0, arguments);
  },
  pop() {
    return yt(this, "pop");
  },
  push(...e) {
    return yt(this, "push", e);
  },
  reduce(e, ...t) {
    return wn(this, "reduce", e, t);
  },
  reduceRight(e, ...t) {
    return wn(this, "reduceRight", e, t);
  },
  shift() {
    return yt(this, "shift");
  },
  // slice could use ARRAY_ITERATE but also seems to beg for range tracking
  some(e, t) {
    return De(this, "some", e, t, void 0, arguments);
  },
  splice(...e) {
    return yt(this, "splice", e);
  },
  toReversed() {
    return ct(this).toReversed();
  },
  toSorted(e) {
    return ct(this).toSorted(e);
  },
  toSpliced(...e) {
    return ct(this).toSpliced(...e);
  },
  unshift(...e) {
    return yt(this, "unshift", e);
  },
  values() {
    return Ss(this, "values", ne);
  }
};
function Ss(e, t, s) {
  const n = us(e), r = n[t]();
  return n !== e && !be(e) && (r._next = r.next, r.next = () => {
    const i = r._next();
    return i.value && (i.value = s(i.value)), i;
  }), r;
}
const Ti = Array.prototype;
function De(e, t, s, n, r, i) {
  const o = us(e), l = o !== e && !be(e), a = o[t];
  if (a !== Ti[t]) {
    const p = a.apply(e, i);
    return l ? ne(p) : p;
  }
  let f = s;
  o !== e && (l ? f = function(p, g) {
    return s.call(this, ne(p), g, e);
  } : s.length > 2 && (f = function(p, g) {
    return s.call(this, p, g, e);
  }));
  const u = a.call(o, f, n);
  return l && r ? r(u) : u;
}
function wn(e, t, s, n) {
  const r = us(e);
  let i = s;
  return r !== e && (be(e) ? s.length > 3 && (i = function(o, l, a) {
    return s.call(this, o, l, a, e);
  }) : i = function(o, l, a) {
    return s.call(this, o, ne(l), a, e);
  }), r[t](i, ...n);
}
function xs(e, t, s) {
  const n = j(e);
  se(n, "iterate", Dt);
  const r = n[t](...s);
  return (r === -1 || r === !1) && nn(s[0]) ? (s[0] = j(s[0]), n[t](...s)) : r;
}
function yt(e, t, s = []) {
  Ye(), Ys();
  const n = j(e)[t].apply(e, s);
  return Xs(), Xe(), n;
}
const Oi = /* @__PURE__ */ Gs("__proto__,__v_isRef,__isVue"), hr = new Set(
  /* @__PURE__ */ Object.getOwnPropertyNames(Symbol).filter((e) => e !== "arguments" && e !== "caller").map((e) => Symbol[e]).filter(qe)
);
function Ri(e) {
  qe(e) || (e = String(e));
  const t = j(this);
  return se(t, "has", e), t.hasOwnProperty(e);
}
class pr {
  constructor(t = !1, s = !1) {
    this._isReadonly = t, this._isShallow = s;
  }
  get(t, s, n) {
    if (s === "__v_skip") return t.__v_skip;
    const r = this._isReadonly, i = this._isShallow;
    if (s === "__v_isReactive")
      return !r;
    if (s === "__v_isReadonly")
      return r;
    if (s === "__v_isShallow")
      return i;
    if (s === "__v_raw")
      return n === (r ? i ? Wi : _r : i ? br : mr).get(t) || // receiver is not the reactive proxy, but has the same prototype
      // this means the receiver is a user proxy of the reactive proxy
      Object.getPrototypeOf(t) === Object.getPrototypeOf(n) ? t : void 0;
    const o = P(t);
    if (!r) {
      let a;
      if (o && (a = Ei[s]))
        return a;
      if (s === "hasOwnProperty")
        return Ri;
    }
    const l = Reflect.get(
      t,
      s,
      // if this is a proxy wrapping a ref, return methods using the raw ref
      // as receiver so that we don't have to call `toRaw` on the ref in all
      // its class methods
      re(t) ? t : n
    );
    return (qe(s) ? hr.has(s) : Oi(s)) || (r || se(t, "get", s), i) ? l : re(l) ? o && zs(s) ? l : l.value : Y(l) ? r ? vr(l) : tn(l) : l;
  }
}
class gr extends pr {
  constructor(t = !1) {
    super(!1, t);
  }
  set(t, s, n, r) {
    let i = t[s];
    if (!this._isShallow) {
      const a = ot(i);
      if (!be(n) && !ot(n) && (i = j(i), n = j(n)), !P(t) && re(i) && !re(n))
        return a ? !1 : (i.value = n, !0);
    }
    const o = P(t) && zs(s) ? Number(s) < t.length : B(t, s), l = Reflect.set(
      t,
      s,
      n,
      re(t) ? t : r
    );
    return t === j(r) && (o ? Ge(n, i) && Pe(t, "set", s, n) : Pe(t, "add", s, n)), l;
  }
  deleteProperty(t, s) {
    const n = B(t, s);
    t[s];
    const r = Reflect.deleteProperty(t, s);
    return r && n && Pe(t, "delete", s, void 0), r;
  }
  has(t, s) {
    const n = Reflect.has(t, s);
    return (!qe(s) || !hr.has(s)) && se(t, "has", s), n;
  }
  ownKeys(t) {
    return se(
      t,
      "iterate",
      P(t) ? "length" : rt
    ), Reflect.ownKeys(t);
  }
}
class Di extends pr {
  constructor(t = !1) {
    super(!0, t);
  }
  set(t, s) {
    return !0;
  }
  deleteProperty(t, s) {
    return !0;
  }
}
const ki = /* @__PURE__ */ new gr(), Pi = /* @__PURE__ */ new Di(), Fi = /* @__PURE__ */ new gr(!0);
const Ps = (e) => e, Kt = (e) => Reflect.getPrototypeOf(e);
function Ni(e, t, s) {
  return function(...n) {
    const r = this.__v_raw, i = j(r), o = dt(i), l = e === "entries" || e === Symbol.iterator && o, a = e === "keys" && o, f = r[e](...n), u = s ? Ps : t ? Fs : ne;
    return !t && se(
      i,
      "iterate",
      a ? ks : rt
    ), {
      // iterator protocol
      next() {
        const { value: p, done: g } = f.next();
        return g ? { value: p, done: g } : {
          value: l ? [u(p[0]), u(p[1])] : u(p),
          done: g
        };
      },
      // iterable protocol
      [Symbol.iterator]() {
        return this;
      }
    };
  };
}
function Gt(e) {
  return function(...t) {
    return e === "delete" ? !1 : e === "clear" ? void 0 : this;
  };
}
function Li(e, t) {
  const s = {
    get(r) {
      const i = this.__v_raw, o = j(i), l = j(r);
      e || (Ge(r, l) && se(o, "get", r), se(o, "get", l));
      const { has: a } = Kt(o), f = t ? Ps : e ? Fs : ne;
      if (a.call(o, r))
        return f(i.get(r));
      if (a.call(o, l))
        return f(i.get(l));
      i !== o && i.get(r);
    },
    get size() {
      const r = this.__v_raw;
      return !e && se(j(r), "iterate", rt), Reflect.get(r, "size", r);
    },
    has(r) {
      const i = this.__v_raw, o = j(i), l = j(r);
      return e || (Ge(r, l) && se(o, "has", r), se(o, "has", l)), r === l ? i.has(r) : i.has(r) || i.has(l);
    },
    forEach(r, i) {
      const o = this, l = o.__v_raw, a = j(l), f = t ? Ps : e ? Fs : ne;
      return !e && se(a, "iterate", rt), l.forEach((u, p) => r.call(i, f(u), f(p), o));
    }
  };
  return ie(
    s,
    e ? {
      add: Gt("add"),
      set: Gt("set"),
      delete: Gt("delete"),
      clear: Gt("clear")
    } : {
      add(r) {
        !t && !be(r) && !ot(r) && (r = j(r));
        const i = j(this);
        return Kt(i).has.call(i, r) || (i.add(r), Pe(i, "add", r, r)), this;
      },
      set(r, i) {
        !t && !be(i) && !ot(i) && (i = j(i));
        const o = j(this), { has: l, get: a } = Kt(o);
        let f = l.call(o, r);
        f || (r = j(r), f = l.call(o, r));
        const u = a.call(o, r);
        return o.set(r, i), f ? Ge(i, u) && Pe(o, "set", r, i) : Pe(o, "add", r, i), this;
      },
      delete(r) {
        const i = j(this), { has: o, get: l } = Kt(i);
        let a = o.call(i, r);
        a || (r = j(r), a = o.call(i, r)), l && l.call(i, r);
        const f = i.delete(r);
        return a && Pe(i, "delete", r, void 0), f;
      },
      clear() {
        const r = j(this), i = r.size !== 0, o = r.clear();
        return i && Pe(
          r,
          "clear",
          void 0,
          void 0
        ), o;
      }
    }
  ), [
    "keys",
    "values",
    "entries",
    Symbol.iterator
  ].forEach((r) => {
    s[r] = Ni(r, e, t);
  }), s;
}
function en(e, t) {
  const s = Li(e, t);
  return (n, r, i) => r === "__v_isReactive" ? !e : r === "__v_isReadonly" ? e : r === "__v_raw" ? n : Reflect.get(
    B(s, r) && r in n ? s : n,
    r,
    i
  );
}
const Hi = {
  get: /* @__PURE__ */ en(!1, !1)
}, ji = {
  get: /* @__PURE__ */ en(!1, !0)
}, Bi = {
  get: /* @__PURE__ */ en(!0, !1)
};
const mr = /* @__PURE__ */ new WeakMap(), br = /* @__PURE__ */ new WeakMap(), _r = /* @__PURE__ */ new WeakMap(), Wi = /* @__PURE__ */ new WeakMap();
function Ui(e) {
  switch (e) {
    case "Object":
    case "Array":
      return 1;
    case "Map":
    case "Set":
    case "WeakMap":
    case "WeakSet":
      return 2;
    default:
      return 0;
  }
}
function Vi(e) {
  return e.__v_skip || !Object.isExtensible(e) ? 0 : Ui(gi(e));
}
function tn(e) {
  return ot(e) ? e : sn(
    e,
    !1,
    ki,
    Hi,
    mr
  );
}
function Ki(e) {
  return sn(
    e,
    !1,
    Fi,
    ji,
    br
  );
}
function vr(e) {
  return sn(
    e,
    !0,
    Pi,
    Bi,
    _r
  );
}
function sn(e, t, s, n, r) {
  if (!Y(e) || e.__v_raw && !(t && e.__v_isReactive))
    return e;
  const i = r.get(e);
  if (i)
    return i;
  const o = Vi(e);
  if (o === 0)
    return e;
  const l = new Proxy(
    e,
    o === 2 ? n : s
  );
  return r.set(e, l), l;
}
function ht(e) {
  return ot(e) ? ht(e.__v_raw) : !!(e && e.__v_isReactive);
}
function ot(e) {
  return !!(e && e.__v_isReadonly);
}
function be(e) {
  return !!(e && e.__v_isShallow);
}
function nn(e) {
  return e ? !!e.__v_raw : !1;
}
function j(e) {
  const t = e && e.__v_raw;
  return t ? j(t) : e;
}
function Gi(e) {
  return !B(e, "__v_skip") && Object.isExtensible(e) && tr(e, "__v_skip", !0), e;
}
const ne = (e) => Y(e) ? tn(e) : e, Fs = (e) => Y(e) ? vr(e) : e;
function re(e) {
  return e ? e.__v_isRef === !0 : !1;
}
function Ve(e) {
  return wr(e, !1);
}
function Ji(e) {
  return wr(e, !0);
}
function wr(e, t) {
  return re(e) ? e : new qi(e, t);
}
class qi {
  constructor(t, s) {
    this.dep = new Qs(), this.__v_isRef = !0, this.__v_isShallow = !1, this._rawValue = s ? t : j(t), this._value = s ? t : ne(t), this.__v_isShallow = s;
  }
  get value() {
    return this.dep.track(), this._value;
  }
  set value(t) {
    const s = this._rawValue, n = this.__v_isShallow || be(t) || ot(t);
    t = n ? t : j(t), Ge(t, s) && (this._rawValue = t, this._value = n ? t : ne(t), this.dep.trigger());
  }
}
function We(e) {
  return re(e) ? e.value : e;
}
const zi = {
  get: (e, t, s) => t === "__v_raw" ? e : We(Reflect.get(e, t, s)),
  set: (e, t, s, n) => {
    const r = e[t];
    return re(r) && !re(s) ? (r.value = s, !0) : Reflect.set(e, t, s, n);
  }
};
function yr(e) {
  return ht(e) ? e : new Proxy(e, zi);
}
class Yi {
  constructor(t, s, n) {
    this.fn = t, this.setter = s, this._value = void 0, this.dep = new Qs(this), this.__v_isRef = !0, this.deps = void 0, this.depsTail = void 0, this.flags = 16, this.globalVersion = Rt - 1, this.next = void 0, this.effect = this, this.__v_isReadonly = !s, this.isSSR = n;
  }
  /**
   * @internal
   */
  notify() {
    if (this.flags |= 16, !(this.flags & 8) && // avoid infinite self recursion
    G !== this)
      return lr(this, !0), !0;
  }
  get value() {
    const t = this.dep.track();
    return ur(this), t && (t.version = this.dep.version), this._value;
  }
  set value(t) {
    this.setter && this.setter(t);
  }
}
function Xi(e, t, s = !1) {
  let n, r;
  return F(e) ? n = e : (n = e.get, r = e.set), new Yi(n, r, s);
}
const Jt = {}, Zt = /* @__PURE__ */ new WeakMap();
let nt;
function Zi(e, t = !1, s = nt) {
  if (s) {
    let n = Zt.get(s);
    n || Zt.set(s, n = []), n.push(e);
  }
}
function Qi(e, t, s = J) {
  const { immediate: n, deep: r, once: i, scheduler: o, augmentJob: l, call: a } = s, f = (D) => r ? D : be(D) || r === !1 || r === 0 ? Ue(D, 1) : Ue(D);
  let u, p, g, w, E = !1, I = !1;
  if (re(e) ? (p = () => e.value, E = be(e)) : ht(e) ? (p = () => f(e), E = !0) : P(e) ? (I = !0, E = e.some((D) => ht(D) || be(D)), p = () => e.map((D) => {
    if (re(D))
      return D.value;
    if (ht(D))
      return f(D);
    if (F(D))
      return a ? a(D, 2) : D();
  })) : F(e) ? t ? p = a ? () => a(e, 2) : e : p = () => {
    if (g) {
      Ye();
      try {
        g();
      } finally {
        Xe();
      }
    }
    const D = nt;
    nt = u;
    try {
      return a ? a(e, 3, [w]) : e(w);
    } finally {
      nt = D;
    }
  } : p = Oe, t && r) {
    const D = p, ee = r === !0 ? 1 / 0 : r;
    p = () => Ue(D(), ee);
  }
  const U = Ci(), L = () => {
    u.stop(), U && U.active && qs(U.effects, u);
  };
  if (i && t) {
    const D = t;
    t = (...ee) => {
      D(...ee), L();
    };
  }
  let X = I ? new Array(e.length).fill(Jt) : Jt;
  const Z = (D) => {
    if (!(!(u.flags & 1) || !u.dirty && !D))
      if (t) {
        const ee = u.run();
        if (r || E || (I ? ee.some((Le, Se) => Ge(Le, X[Se])) : Ge(ee, X))) {
          g && g();
          const Le = nt;
          nt = u;
          try {
            const Se = [
              ee,
              // pass undefined as the old value when it's changed for the first time
              X === Jt ? void 0 : I && X[0] === Jt ? [] : X,
              w
            ];
            a ? a(t, 3, Se) : (
              // @ts-expect-error
              t(...Se)
            ), X = ee;
          } finally {
            nt = Le;
          }
        }
      } else
        u.run();
  };
  return l && l(Z), u = new ir(p), u.scheduler = o ? () => o(Z, !1) : Z, w = (D) => Zi(D, !1, u), g = u.onStop = () => {
    const D = Zt.get(u);
    if (D) {
      if (a)
        a(D, 4);
      else
        for (const ee of D) ee();
      Zt.delete(u);
    }
  }, t ? n ? Z(!0) : X = u.run() : o ? o(Z.bind(null, !0), !0) : u.run(), L.pause = u.pause.bind(u), L.resume = u.resume.bind(u), L.stop = L, L;
}
function Ue(e, t = 1 / 0, s) {
  if (t <= 0 || !Y(e) || e.__v_skip || (s = s || /* @__PURE__ */ new Set(), s.has(e)))
    return e;
  if (s.add(e), t--, re(e))
    Ue(e.value, t, s);
  else if (P(e))
    for (let n = 0; n < e.length; n++)
      Ue(e[n], t, s);
  else if (Yn(e) || dt(e))
    e.forEach((n) => {
      Ue(n, t, s);
    });
  else if (Qn(e)) {
    for (const n in e)
      Ue(e[n], t, s);
    for (const n of Object.getOwnPropertySymbols(e))
      Object.prototype.propertyIsEnumerable.call(e, n) && Ue(e[n], t, s);
  }
  return e;
}
/**
* @vue/runtime-core v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
function Lt(e, t, s, n) {
  try {
    return n ? e(...n) : e();
  } catch (r) {
    fs(r, t, s);
  }
}
function Re(e, t, s, n) {
  if (F(e)) {
    const r = Lt(e, t, s, n);
    return r && Xn(r) && r.catch((i) => {
      fs(i, t, s);
    }), r;
  }
  if (P(e)) {
    const r = [];
    for (let i = 0; i < e.length; i++)
      r.push(Re(e[i], t, s, n));
    return r;
  }
}
function fs(e, t, s, n = !0) {
  const r = t ? t.vnode : null, { errorHandler: i, throwUnhandledErrorInProduction: o } = t && t.appContext.config || J;
  if (t) {
    let l = t.parent;
    const a = t.proxy, f = `https://vuejs.org/error-reference/#runtime-${s}`;
    for (; l; ) {
      const u = l.ec;
      if (u) {
        for (let p = 0; p < u.length; p++)
          if (u[p](e, a, f) === !1)
            return;
      }
      l = l.parent;
    }
    if (i) {
      Ye(), Lt(i, null, 10, [
        e,
        a,
        f
      ]), Xe();
      return;
    }
  }
  eo(e, s, r, n, o);
}
function eo(e, t, s, n = !0, r = !1) {
  if (r)
    throw e;
  console.error(e);
}
const ae = [];
let Me = -1;
const pt = [];
let je = null, ut = 0;
const Sr = /* @__PURE__ */ Promise.resolve();
let Qt = null;
function rn(e) {
  const t = Qt || Sr;
  return e ? t.then(this ? e.bind(this) : e) : t;
}
function to(e) {
  let t = Me + 1, s = ae.length;
  for (; t < s; ) {
    const n = t + s >>> 1, r = ae[n], i = kt(r);
    i < e || i === e && r.flags & 2 ? t = n + 1 : s = n;
  }
  return t;
}
function on(e) {
  if (!(e.flags & 1)) {
    const t = kt(e), s = ae[ae.length - 1];
    !s || // fast path when the job id is larger than the tail
    !(e.flags & 2) && t >= kt(s) ? ae.push(e) : ae.splice(to(t), 0, e), e.flags |= 1, xr();
  }
}
function xr() {
  Qt || (Qt = Sr.then(Ir));
}
function so(e) {
  P(e) ? pt.push(...e) : je && e.id === -1 ? je.splice(ut + 1, 0, e) : e.flags & 1 || (pt.push(e), e.flags |= 1), xr();
}
function yn(e, t, s = Me + 1) {
  for (; s < ae.length; s++) {
    const n = ae[s];
    if (n && n.flags & 2) {
      if (e && n.id !== e.uid)
        continue;
      ae.splice(s, 1), s--, n.flags & 4 && (n.flags &= -2), n(), n.flags & 4 || (n.flags &= -2);
    }
  }
}
function Ar(e) {
  if (pt.length) {
    const t = [...new Set(pt)].sort(
      (s, n) => kt(s) - kt(n)
    );
    if (pt.length = 0, je) {
      je.push(...t);
      return;
    }
    for (je = t, ut = 0; ut < je.length; ut++) {
      const s = je[ut];
      s.flags & 4 && (s.flags &= -2), s.flags & 8 || s(), s.flags &= -2;
    }
    je = null, ut = 0;
  }
}
const kt = (e) => e.id == null ? e.flags & 2 ? -1 : 1 / 0 : e.id;
function Ir(e) {
  try {
    for (Me = 0; Me < ae.length; Me++) {
      const t = ae[Me];
      t && !(t.flags & 8) && (t.flags & 4 && (t.flags &= -2), Lt(
        t,
        t.i,
        t.i ? 15 : 14
      ), t.flags & 4 || (t.flags &= -2));
    }
  } finally {
    for (; Me < ae.length; Me++) {
      const t = ae[Me];
      t && (t.flags &= -2);
    }
    Me = -1, ae.length = 0, Ar(), Qt = null, (ae.length || pt.length) && Ir();
  }
}
let Te = null, Cr = null;
function es(e) {
  const t = Te;
  return Te = e, Cr = e && e.type.__scopeId || null, t;
}
function no(e, t = Te, s) {
  if (!t || e._n)
    return e;
  const n = (...r) => {
    n._d && Tn(-1);
    const i = es(t);
    let o;
    try {
      o = e(...r);
    } finally {
      es(i), n._d && Tn(1);
    }
    return o;
  };
  return n._n = !0, n._c = !0, n._d = !0, n;
}
function tt(e, t, s, n) {
  const r = e.dirs, i = t && t.dirs;
  for (let o = 0; o < r.length; o++) {
    const l = r[o];
    i && (l.oldValue = i[o].value);
    let a = l.dir[n];
    a && (Ye(), Re(a, s, 8, [
      e.el,
      l,
      e,
      t
    ]), Xe());
  }
}
const ro = Symbol("_vte"), io = (e) => e.__isTeleport;
function ln(e, t) {
  e.shapeFlag & 6 && e.component ? (e.transition = t, ln(e.component.subTree, t)) : e.shapeFlag & 128 ? (e.ssContent.transition = t.clone(e.ssContent), e.ssFallback.transition = t.clone(e.ssFallback)) : e.transition = t;
}
/*! #__NO_SIDE_EFFECTS__ */
// @__NO_SIDE_EFFECTS__
function Fe(e, t) {
  return F(e) ? (
    // #8236: extend call and options.name access are considered side-effects
    // by Rollup, so we have to wrap it in a pure-annotated IIFE.
    ie({ name: e.name }, t, { setup: e })
  ) : e;
}
function $r(e) {
  e.ids = [e.ids[0] + e.ids[2]++ + "-", 0, 0];
}
function ts(e, t, s, n, r = !1) {
  if (P(e)) {
    e.forEach(
      (E, I) => ts(
        E,
        t && (P(t) ? t[I] : t),
        s,
        n,
        r
      )
    );
    return;
  }
  if (Mt(n) && !r) {
    n.shapeFlag & 512 && n.type.__asyncResolved && n.component.subTree.component && ts(e, t, s, n.component.subTree);
    return;
  }
  const i = n.shapeFlag & 4 ? fn(n.component) : n.el, o = r ? null : i, { i: l, r: a } = e, f = t && t.r, u = l.refs === J ? l.refs = {} : l.refs, p = l.setupState, g = j(p), w = p === J ? () => !1 : (E) => B(g, E);
  if (f != null && f !== a && (Q(f) ? (u[f] = null, w(f) && (p[f] = null)) : re(f) && (f.value = null)), F(a))
    Lt(a, l, 12, [o, u]);
  else {
    const E = Q(a), I = re(a);
    if (E || I) {
      const U = () => {
        if (e.f) {
          const L = E ? w(a) ? p[a] : u[a] : a.value;
          r ? P(L) && qs(L, i) : P(L) ? L.includes(i) || L.push(i) : E ? (u[a] = [i], w(a) && (p[a] = u[a])) : (a.value = [i], e.k && (u[e.k] = a.value));
        } else E ? (u[a] = o, w(a) && (p[a] = o)) : I && (a.value = o, e.k && (u[e.k] = o));
      };
      o ? (U.id = -1, he(U, s)) : U();
    }
  }
}
cs().requestIdleCallback;
cs().cancelIdleCallback;
const Mt = (e) => !!e.type.__asyncLoader, Mr = (e) => e.type.__isKeepAlive;
function oo(e, t) {
  Er(e, "a", t);
}
function lo(e, t) {
  Er(e, "da", t);
}
function Er(e, t, s = ce) {
  const n = e.__wdc || (e.__wdc = () => {
    let r = s;
    for (; r; ) {
      if (r.isDeactivated)
        return;
      r = r.parent;
    }
    return e();
  });
  if (ds(t, n, s), s) {
    let r = s.parent;
    for (; r && r.parent; )
      Mr(r.parent.vnode) && ao(n, t, s, r), r = r.parent;
  }
}
function ao(e, t, s, n) {
  const r = ds(
    t,
    e,
    n,
    !0
    /* prepend */
  );
  Or(() => {
    qs(n[t], r);
  }, s);
}
function ds(e, t, s = ce, n = !1) {
  if (s) {
    const r = s[e] || (s[e] = []), i = t.__weh || (t.__weh = (...o) => {
      Ye();
      const l = Ht(s), a = Re(t, s, e, o);
      return l(), Xe(), a;
    });
    return n ? r.unshift(i) : r.push(i), i;
  }
}
const Ne = (e) => (t, s = ce) => {
  (!Ft || e === "sp") && ds(e, (...n) => t(...n), s);
}, co = Ne("bm"), Tr = Ne("m"), uo = Ne(
  "bu"
), fo = Ne("u"), an = Ne(
  "bum"
), Or = Ne("um"), ho = Ne(
  "sp"
), po = Ne("rtg"), go = Ne("rtc");
function Rr(e, t = ce) {
  ds("ec", e, t);
}
const mo = Symbol.for("v-ndc");
function _e(e, t, s, n) {
  let r;
  const i = s, o = P(e);
  if (o || Q(e)) {
    const l = o && ht(e);
    let a = !1;
    l && (a = !be(e), e = us(e)), r = new Array(e.length);
    for (let f = 0, u = e.length; f < u; f++)
      r[f] = t(
        a ? ne(e[f]) : e[f],
        f,
        void 0,
        i
      );
  } else if (typeof e == "number") {
    r = new Array(e);
    for (let l = 0; l < e; l++)
      r[l] = t(l + 1, l, void 0, i);
  } else if (Y(e))
    if (e[Symbol.iterator])
      r = Array.from(
        e,
        (l, a) => t(l, a, void 0, i)
      );
    else {
      const l = Object.keys(e);
      r = new Array(l.length);
      for (let a = 0, f = l.length; a < f; a++) {
        const u = l[a];
        r[a] = t(e[u], u, a, i);
      }
    }
  else
    r = [];
  return r;
}
const Ns = (e) => e ? ei(e) ? fn(e) : Ns(e.parent) : null, Et = (
  // Move PURE marker to new line to workaround compiler discarding it
  // due to type annotation
  /* @__PURE__ */ ie(/* @__PURE__ */ Object.create(null), {
    $: (e) => e,
    $el: (e) => e.vnode.el,
    $data: (e) => e.data,
    $props: (e) => e.props,
    $attrs: (e) => e.attrs,
    $slots: (e) => e.slots,
    $refs: (e) => e.refs,
    $parent: (e) => Ns(e.parent),
    $root: (e) => Ns(e.root),
    $host: (e) => e.ce,
    $emit: (e) => e.emit,
    $options: (e) => kr(e),
    $forceUpdate: (e) => e.f || (e.f = () => {
      on(e.update);
    }),
    $nextTick: (e) => e.n || (e.n = rn.bind(e.proxy)),
    $watch: (e) => Lo.bind(e)
  })
), As = (e, t) => e !== J && !e.__isScriptSetup && B(e, t), bo = {
  get({ _: e }, t) {
    if (t === "__v_skip")
      return !0;
    const { ctx: s, setupState: n, data: r, props: i, accessCache: o, type: l, appContext: a } = e;
    let f;
    if (t[0] !== "$") {
      const w = o[t];
      if (w !== void 0)
        switch (w) {
          case 1:
            return n[t];
          case 2:
            return r[t];
          case 4:
            return s[t];
          case 3:
            return i[t];
        }
      else {
        if (As(n, t))
          return o[t] = 1, n[t];
        if (r !== J && B(r, t))
          return o[t] = 2, r[t];
        if (
          // only cache other properties when instance has declared (thus stable)
          // props
          (f = e.propsOptions[0]) && B(f, t)
        )
          return o[t] = 3, i[t];
        if (s !== J && B(s, t))
          return o[t] = 4, s[t];
        Ls && (o[t] = 0);
      }
    }
    const u = Et[t];
    let p, g;
    if (u)
      return t === "$attrs" && se(e.attrs, "get", ""), u(e);
    if (
      // css module (injected by vue-loader)
      (p = l.__cssModules) && (p = p[t])
    )
      return p;
    if (s !== J && B(s, t))
      return o[t] = 4, s[t];
    if (
      // global properties
      g = a.config.globalProperties, B(g, t)
    )
      return g[t];
  },
  set({ _: e }, t, s) {
    const { data: n, setupState: r, ctx: i } = e;
    return As(r, t) ? (r[t] = s, !0) : n !== J && B(n, t) ? (n[t] = s, !0) : B(e.props, t) || t[0] === "$" && t.slice(1) in e ? !1 : (i[t] = s, !0);
  },
  has({
    _: { data: e, setupState: t, accessCache: s, ctx: n, appContext: r, propsOptions: i }
  }, o) {
    let l;
    return !!s[o] || e !== J && B(e, o) || As(t, o) || (l = i[0]) && B(l, o) || B(n, o) || B(Et, o) || B(r.config.globalProperties, o);
  },
  defineProperty(e, t, s) {
    return s.get != null ? e._.accessCache[t] = 0 : B(s, "value") && this.set(e, t, s.value, null), Reflect.defineProperty(e, t, s);
  }
};
function Sn(e) {
  return P(e) ? e.reduce(
    (t, s) => (t[s] = null, t),
    {}
  ) : e;
}
let Ls = !0;
function _o(e) {
  const t = kr(e), s = e.proxy, n = e.ctx;
  Ls = !1, t.beforeCreate && xn(t.beforeCreate, e, "bc");
  const {
    // state
    data: r,
    computed: i,
    methods: o,
    watch: l,
    provide: a,
    inject: f,
    // lifecycle
    created: u,
    beforeMount: p,
    mounted: g,
    beforeUpdate: w,
    updated: E,
    activated: I,
    deactivated: U,
    beforeDestroy: L,
    beforeUnmount: X,
    destroyed: Z,
    unmounted: D,
    render: ee,
    renderTracked: Le,
    renderTriggered: Se,
    errorCaptured: He,
    serverPrefetch: jt,
    // public API
    expose: Ze,
    inheritAttrs: bt,
    // assets
    components: Bt,
    directives: Wt,
    filters: ms
  } = t;
  if (f && vo(f, n, null), o)
    for (const z in o) {
      const V = o[z];
      F(V) && (n[z] = V.bind(s));
    }
  if (r) {
    const z = r.call(s, s);
    Y(z) && (e.data = tn(z));
  }
  if (Ls = !0, i)
    for (const z in i) {
      const V = i[z], Qe = F(V) ? V.bind(s, s) : F(V.get) ? V.get.bind(s, s) : Oe, Ut = !F(V) && F(V.set) ? V.set.bind(s) : Oe, et = it({
        get: Qe,
        set: Ut
      });
      Object.defineProperty(n, z, {
        enumerable: !0,
        configurable: !0,
        get: () => et.value,
        set: (xe) => et.value = xe
      });
    }
  if (l)
    for (const z in l)
      Dr(l[z], n, s, z);
  if (a) {
    const z = F(a) ? a.call(s) : a;
    Reflect.ownKeys(z).forEach((V) => {
      Io(V, z[V]);
    });
  }
  u && xn(u, e, "c");
  function oe(z, V) {
    P(V) ? V.forEach((Qe) => z(Qe.bind(s))) : V && z(V.bind(s));
  }
  if (oe(co, p), oe(Tr, g), oe(uo, w), oe(fo, E), oe(oo, I), oe(lo, U), oe(Rr, He), oe(go, Le), oe(po, Se), oe(an, X), oe(Or, D), oe(ho, jt), P(Ze))
    if (Ze.length) {
      const z = e.exposed || (e.exposed = {});
      Ze.forEach((V) => {
        Object.defineProperty(z, V, {
          get: () => s[V],
          set: (Qe) => s[V] = Qe
        });
      });
    } else e.exposed || (e.exposed = {});
  ee && e.render === Oe && (e.render = ee), bt != null && (e.inheritAttrs = bt), Bt && (e.components = Bt), Wt && (e.directives = Wt), jt && $r(e);
}
function vo(e, t, s = Oe) {
  P(e) && (e = Hs(e));
  for (const n in e) {
    const r = e[n];
    let i;
    Y(r) ? "default" in r ? i = zt(
      r.from || n,
      r.default,
      !0
    ) : i = zt(r.from || n) : i = zt(r), re(i) ? Object.defineProperty(t, n, {
      enumerable: !0,
      configurable: !0,
      get: () => i.value,
      set: (o) => i.value = o
    }) : t[n] = i;
  }
}
function xn(e, t, s) {
  Re(
    P(e) ? e.map((n) => n.bind(t.proxy)) : e.bind(t.proxy),
    t,
    s
  );
}
function Dr(e, t, s, n) {
  let r = n.includes(".") ? qr(s, n) : () => s[n];
  if (Q(e)) {
    const i = t[e];
    F(i) && Tt(r, i);
  } else if (F(e))
    Tt(r, e.bind(s));
  else if (Y(e))
    if (P(e))
      e.forEach((i) => Dr(i, t, s, n));
    else {
      const i = F(e.handler) ? e.handler.bind(s) : t[e.handler];
      F(i) && Tt(r, i, e);
    }
}
function kr(e) {
  const t = e.type, { mixins: s, extends: n } = t, {
    mixins: r,
    optionsCache: i,
    config: { optionMergeStrategies: o }
  } = e.appContext, l = i.get(t);
  let a;
  return l ? a = l : !r.length && !s && !n ? a = t : (a = {}, r.length && r.forEach(
    (f) => ss(a, f, o, !0)
  ), ss(a, t, o)), Y(t) && i.set(t, a), a;
}
function ss(e, t, s, n = !1) {
  const { mixins: r, extends: i } = t;
  i && ss(e, i, s, !0), r && r.forEach(
    (o) => ss(e, o, s, !0)
  );
  for (const o in t)
    if (!(n && o === "expose")) {
      const l = wo[o] || s && s[o];
      e[o] = l ? l(e[o], t[o]) : t[o];
    }
  return e;
}
const wo = {
  data: An,
  props: In,
  emits: In,
  // objects
  methods: xt,
  computed: xt,
  // lifecycle
  beforeCreate: le,
  created: le,
  beforeMount: le,
  mounted: le,
  beforeUpdate: le,
  updated: le,
  beforeDestroy: le,
  beforeUnmount: le,
  destroyed: le,
  unmounted: le,
  activated: le,
  deactivated: le,
  errorCaptured: le,
  serverPrefetch: le,
  // assets
  components: xt,
  directives: xt,
  // watch
  watch: So,
  // provide / inject
  provide: An,
  inject: yo
};
function An(e, t) {
  return t ? e ? function() {
    return ie(
      F(e) ? e.call(this, this) : e,
      F(t) ? t.call(this, this) : t
    );
  } : t : e;
}
function yo(e, t) {
  return xt(Hs(e), Hs(t));
}
function Hs(e) {
  if (P(e)) {
    const t = {};
    for (let s = 0; s < e.length; s++)
      t[e[s]] = e[s];
    return t;
  }
  return e;
}
function le(e, t) {
  return e ? [...new Set([].concat(e, t))] : t;
}
function xt(e, t) {
  return e ? ie(/* @__PURE__ */ Object.create(null), e, t) : t;
}
function In(e, t) {
  return e ? P(e) && P(t) ? [.../* @__PURE__ */ new Set([...e, ...t])] : ie(
    /* @__PURE__ */ Object.create(null),
    Sn(e),
    Sn(t ?? {})
  ) : t;
}
function So(e, t) {
  if (!e) return t;
  if (!t) return e;
  const s = ie(/* @__PURE__ */ Object.create(null), e);
  for (const n in t)
    s[n] = le(e[n], t[n]);
  return s;
}
function Pr() {
  return {
    app: null,
    config: {
      isNativeTag: hi,
      performance: !1,
      globalProperties: {},
      optionMergeStrategies: {},
      errorHandler: void 0,
      warnHandler: void 0,
      compilerOptions: {}
    },
    mixins: [],
    components: {},
    directives: {},
    provides: /* @__PURE__ */ Object.create(null),
    optionsCache: /* @__PURE__ */ new WeakMap(),
    propsCache: /* @__PURE__ */ new WeakMap(),
    emitsCache: /* @__PURE__ */ new WeakMap()
  };
}
let xo = 0;
function Ao(e, t) {
  return function(n, r = null) {
    F(n) || (n = ie({}, n)), r != null && !Y(r) && (r = null);
    const i = Pr(), o = /* @__PURE__ */ new WeakSet(), l = [];
    let a = !1;
    const f = i.app = {
      _uid: xo++,
      _component: n,
      _props: r,
      _container: null,
      _context: i,
      _instance: null,
      version: rl,
      get config() {
        return i.config;
      },
      set config(u) {
      },
      use(u, ...p) {
        return o.has(u) || (u && F(u.install) ? (o.add(u), u.install(f, ...p)) : F(u) && (o.add(u), u(f, ...p))), f;
      },
      mixin(u) {
        return i.mixins.includes(u) || i.mixins.push(u), f;
      },
      component(u, p) {
        return p ? (i.components[u] = p, f) : i.components[u];
      },
      directive(u, p) {
        return p ? (i.directives[u] = p, f) : i.directives[u];
      },
      mount(u, p, g) {
        if (!a) {
          const w = f._ceVNode || ye(n, r);
          return w.appContext = i, g === !0 ? g = "svg" : g === !1 && (g = void 0), e(w, u, g), a = !0, f._container = u, u.__vue_app__ = f, fn(w.component);
        }
      },
      onUnmount(u) {
        l.push(u);
      },
      unmount() {
        a && (Re(
          l,
          f._instance,
          16
        ), e(null, f._container), delete f._container.__vue_app__);
      },
      provide(u, p) {
        return i.provides[u] = p, f;
      },
      runWithContext(u) {
        const p = gt;
        gt = f;
        try {
          return u();
        } finally {
          gt = p;
        }
      }
    };
    return f;
  };
}
let gt = null;
function Io(e, t) {
  if (ce) {
    let s = ce.provides;
    const n = ce.parent && ce.parent.provides;
    n === s && (s = ce.provides = Object.create(n)), s[e] = t;
  }
}
function zt(e, t, s = !1) {
  const n = ce || Te;
  if (n || gt) {
    const r = gt ? gt._context.provides : n ? n.parent == null ? n.vnode.appContext && n.vnode.appContext.provides : n.parent.provides : void 0;
    if (r && e in r)
      return r[e];
    if (arguments.length > 1)
      return s && F(t) ? t.call(n && n.proxy) : t;
  }
}
const Fr = {}, Nr = () => Object.create(Fr), Lr = (e) => Object.getPrototypeOf(e) === Fr;
function Co(e, t, s, n = !1) {
  const r = {}, i = Nr();
  e.propsDefaults = /* @__PURE__ */ Object.create(null), Hr(e, t, r, i);
  for (const o in e.propsOptions[0])
    o in r || (r[o] = void 0);
  s ? e.props = n ? r : Ki(r) : e.type.props ? e.props = r : e.props = i, e.attrs = i;
}
function $o(e, t, s, n) {
  const {
    props: r,
    attrs: i,
    vnode: { patchFlag: o }
  } = e, l = j(r), [a] = e.propsOptions;
  let f = !1;
  if (
    // always force full diff in dev
    // - #1942 if hmr is enabled with sfc component
    // - vite#872 non-sfc component used by sfc component
    (n || o > 0) && !(o & 16)
  ) {
    if (o & 8) {
      const u = e.vnode.dynamicProps;
      for (let p = 0; p < u.length; p++) {
        let g = u[p];
        if (hs(e.emitsOptions, g))
          continue;
        const w = t[g];
        if (a)
          if (B(i, g))
            w !== i[g] && (i[g] = w, f = !0);
          else {
            const E = Je(g);
            r[E] = js(
              a,
              l,
              E,
              w,
              e,
              !1
            );
          }
        else
          w !== i[g] && (i[g] = w, f = !0);
      }
    }
  } else {
    Hr(e, t, r, i) && (f = !0);
    let u;
    for (const p in l)
      (!t || // for camelCase
      !B(t, p) && // it's possible the original props was passed in as kebab-case
      // and converted to camelCase (#955)
      ((u = at(p)) === p || !B(t, u))) && (a ? s && // for camelCase
      (s[p] !== void 0 || // for kebab-case
      s[u] !== void 0) && (r[p] = js(
        a,
        l,
        p,
        void 0,
        e,
        !0
      )) : delete r[p]);
    if (i !== l)
      for (const p in i)
        (!t || !B(t, p)) && (delete i[p], f = !0);
  }
  f && Pe(e.attrs, "set", "");
}
function Hr(e, t, s, n) {
  const [r, i] = e.propsOptions;
  let o = !1, l;
  if (t)
    for (let a in t) {
      if (It(a))
        continue;
      const f = t[a];
      let u;
      r && B(r, u = Je(a)) ? !i || !i.includes(u) ? s[u] = f : (l || (l = {}))[u] = f : hs(e.emitsOptions, a) || (!(a in n) || f !== n[a]) && (n[a] = f, o = !0);
    }
  if (i) {
    const a = j(s), f = l || J;
    for (let u = 0; u < i.length; u++) {
      const p = i[u];
      s[p] = js(
        r,
        a,
        p,
        f[p],
        e,
        !B(f, p)
      );
    }
  }
  return o;
}
function js(e, t, s, n, r, i) {
  const o = e[s];
  if (o != null) {
    const l = B(o, "default");
    if (l && n === void 0) {
      const a = o.default;
      if (o.type !== Function && !o.skipFactory && F(a)) {
        const { propsDefaults: f } = r;
        if (s in f)
          n = f[s];
        else {
          const u = Ht(r);
          n = f[s] = a.call(
            null,
            t
          ), u();
        }
      } else
        n = a;
      r.ce && r.ce._setProp(s, n);
    }
    o[
      0
      /* shouldCast */
    ] && (i && !l ? n = !1 : o[
      1
      /* shouldCastTrue */
    ] && (n === "" || n === at(s)) && (n = !0));
  }
  return n;
}
const Mo = /* @__PURE__ */ new WeakMap();
function jr(e, t, s = !1) {
  const n = s ? Mo : t.propsCache, r = n.get(e);
  if (r)
    return r;
  const i = e.props, o = {}, l = [];
  let a = !1;
  if (!F(e)) {
    const u = (p) => {
      a = !0;
      const [g, w] = jr(p, t, !0);
      ie(o, g), w && l.push(...w);
    };
    !s && t.mixins.length && t.mixins.forEach(u), e.extends && u(e.extends), e.mixins && e.mixins.forEach(u);
  }
  if (!i && !a)
    return Y(e) && n.set(e, ft), ft;
  if (P(i))
    for (let u = 0; u < i.length; u++) {
      const p = Je(i[u]);
      Cn(p) && (o[p] = J);
    }
  else if (i)
    for (const u in i) {
      const p = Je(u);
      if (Cn(p)) {
        const g = i[u], w = o[p] = P(g) || F(g) ? { type: g } : ie({}, g), E = w.type;
        let I = !1, U = !0;
        if (P(E))
          for (let L = 0; L < E.length; ++L) {
            const X = E[L], Z = F(X) && X.name;
            if (Z === "Boolean") {
              I = !0;
              break;
            } else Z === "String" && (U = !1);
          }
        else
          I = F(E) && E.name === "Boolean";
        w[
          0
          /* shouldCast */
        ] = I, w[
          1
          /* shouldCastTrue */
        ] = U, (I || B(w, "default")) && l.push(p);
      }
    }
  const f = [o, l];
  return Y(e) && n.set(e, f), f;
}
function Cn(e) {
  return e[0] !== "$" && !It(e);
}
const Br = (e) => e[0] === "_" || e === "$stable", cn = (e) => P(e) ? e.map(Ee) : [Ee(e)], Eo = (e, t, s) => {
  if (t._n)
    return t;
  const n = no((...r) => cn(t(...r)), s);
  return n._c = !1, n;
}, Wr = (e, t, s) => {
  const n = e._ctx;
  for (const r in e) {
    if (Br(r)) continue;
    const i = e[r];
    if (F(i))
      t[r] = Eo(r, i, n);
    else if (i != null) {
      const o = cn(i);
      t[r] = () => o;
    }
  }
}, Ur = (e, t) => {
  const s = cn(t);
  e.slots.default = () => s;
}, Vr = (e, t, s) => {
  for (const n in t)
    (s || n !== "_") && (e[n] = t[n]);
}, To = (e, t, s) => {
  const n = e.slots = Nr();
  if (e.vnode.shapeFlag & 32) {
    const r = t._;
    r ? (Vr(n, t, s), s && tr(n, "_", r, !0)) : Wr(t, n);
  } else t && Ur(e, t);
}, Oo = (e, t, s) => {
  const { vnode: n, slots: r } = e;
  let i = !0, o = J;
  if (n.shapeFlag & 32) {
    const l = t._;
    l ? s && l === 1 ? i = !1 : Vr(r, t, s) : (i = !t.$stable, Wr(t, r)), o = t;
  } else t && (Ur(e, t), o = { default: 1 });
  if (i)
    for (const l in r)
      !Br(l) && o[l] == null && delete r[l];
}, he = Ko;
function Ro(e) {
  return Do(e);
}
function Do(e, t) {
  const s = cs();
  s.__VUE__ = !0;
  const {
    insert: n,
    remove: r,
    patchProp: i,
    createElement: o,
    createText: l,
    createComment: a,
    setText: f,
    setElementText: u,
    parentNode: p,
    nextSibling: g,
    setScopeId: w = Oe,
    insertStaticContent: E
  } = e, I = (c, d, h, _ = null, m = null, b = null, x = void 0, S = null, y = !!d.dynamicChildren) => {
    if (c === d)
      return;
    c && !St(c, d) && (_ = Vt(c), xe(c, m, b, !0), c = null), d.patchFlag === -2 && (y = !1, d.dynamicChildren = null);
    const { type: v, ref: T, shapeFlag: A } = d;
    switch (v) {
      case ps:
        U(c, d, h, _);
        break;
      case lt:
        L(c, d, h, _);
        break;
      case Cs:
        c == null && X(d, h, _, x);
        break;
      case q:
        Bt(
          c,
          d,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        );
        break;
      default:
        A & 1 ? ee(
          c,
          d,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        ) : A & 6 ? Wt(
          c,
          d,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        ) : (A & 64 || A & 128) && v.process(
          c,
          d,
          h,
          _,
          m,
          b,
          x,
          S,
          y,
          vt
        );
    }
    T != null && m && ts(T, c && c.ref, b, d || c, !d);
  }, U = (c, d, h, _) => {
    if (c == null)
      n(
        d.el = l(d.children),
        h,
        _
      );
    else {
      const m = d.el = c.el;
      d.children !== c.children && f(m, d.children);
    }
  }, L = (c, d, h, _) => {
    c == null ? n(
      d.el = a(d.children || ""),
      h,
      _
    ) : d.el = c.el;
  }, X = (c, d, h, _) => {
    [c.el, c.anchor] = E(
      c.children,
      d,
      h,
      _,
      c.el,
      c.anchor
    );
  }, Z = ({ el: c, anchor: d }, h, _) => {
    let m;
    for (; c && c !== d; )
      m = g(c), n(c, h, _), c = m;
    n(d, h, _);
  }, D = ({ el: c, anchor: d }) => {
    let h;
    for (; c && c !== d; )
      h = g(c), r(c), c = h;
    r(d);
  }, ee = (c, d, h, _, m, b, x, S, y) => {
    d.type === "svg" ? x = "svg" : d.type === "math" && (x = "mathml"), c == null ? Le(
      d,
      h,
      _,
      m,
      b,
      x,
      S,
      y
    ) : jt(
      c,
      d,
      m,
      b,
      x,
      S,
      y
    );
  }, Le = (c, d, h, _, m, b, x, S) => {
    let y, v;
    const { props: T, shapeFlag: A, transition: M, dirs: k } = c;
    if (y = c.el = o(
      c.type,
      b,
      T && T.is,
      T
    ), A & 8 ? u(y, c.children) : A & 16 && He(
      c.children,
      y,
      null,
      _,
      m,
      Is(c, b),
      x,
      S
    ), k && tt(c, null, _, "created"), Se(y, c, c.scopeId, x, _), T) {
      for (const K in T)
        K !== "value" && !It(K) && i(y, K, null, T[K], b, _);
      "value" in T && i(y, "value", null, T.value, b), (v = T.onVnodeBeforeMount) && $e(v, _, c);
    }
    k && tt(c, null, _, "beforeMount");
    const H = ko(m, M);
    H && M.beforeEnter(y), n(y, d, h), ((v = T && T.onVnodeMounted) || H || k) && he(() => {
      v && $e(v, _, c), H && M.enter(y), k && tt(c, null, _, "mounted");
    }, m);
  }, Se = (c, d, h, _, m) => {
    if (h && w(c, h), _)
      for (let b = 0; b < _.length; b++)
        w(c, _[b]);
    if (m) {
      let b = m.subTree;
      if (d === b || Yr(b.type) && (b.ssContent === d || b.ssFallback === d)) {
        const x = m.vnode;
        Se(
          c,
          x,
          x.scopeId,
          x.slotScopeIds,
          m.parent
        );
      }
    }
  }, He = (c, d, h, _, m, b, x, S, y = 0) => {
    for (let v = y; v < c.length; v++) {
      const T = c[v] = S ? Be(c[v]) : Ee(c[v]);
      I(
        null,
        T,
        d,
        h,
        _,
        m,
        b,
        x,
        S
      );
    }
  }, jt = (c, d, h, _, m, b, x) => {
    const S = d.el = c.el;
    let { patchFlag: y, dynamicChildren: v, dirs: T } = d;
    y |= c.patchFlag & 16;
    const A = c.props || J, M = d.props || J;
    let k;
    if (h && st(h, !1), (k = M.onVnodeBeforeUpdate) && $e(k, h, d, c), T && tt(d, c, h, "beforeUpdate"), h && st(h, !0), (A.innerHTML && M.innerHTML == null || A.textContent && M.textContent == null) && u(S, ""), v ? Ze(
      c.dynamicChildren,
      v,
      S,
      h,
      _,
      Is(d, m),
      b
    ) : x || V(
      c,
      d,
      S,
      null,
      h,
      _,
      Is(d, m),
      b,
      !1
    ), y > 0) {
      if (y & 16)
        bt(S, A, M, h, m);
      else if (y & 2 && A.class !== M.class && i(S, "class", null, M.class, m), y & 4 && i(S, "style", A.style, M.style, m), y & 8) {
        const H = d.dynamicProps;
        for (let K = 0; K < H.length; K++) {
          const W = H[K], fe = A[W], ue = M[W];
          (ue !== fe || W === "value") && i(S, W, fe, ue, m, h);
        }
      }
      y & 1 && c.children !== d.children && u(S, d.children);
    } else !x && v == null && bt(S, A, M, h, m);
    ((k = M.onVnodeUpdated) || T) && he(() => {
      k && $e(k, h, d, c), T && tt(d, c, h, "updated");
    }, _);
  }, Ze = (c, d, h, _, m, b, x) => {
    for (let S = 0; S < d.length; S++) {
      const y = c[S], v = d[S], T = (
        // oldVNode may be an errored async setup() component inside Suspense
        // which will not have a mounted element
        y.el && // - In the case of a Fragment, we need to provide the actual parent
        // of the Fragment itself so it can move its children.
        (y.type === q || // - In the case of different nodes, there is going to be a replacement
        // which also requires the correct parent container
        !St(y, v) || // - In the case of a component, it could contain anything.
        y.shapeFlag & 70) ? p(y.el) : (
          // In other cases, the parent container is not actually used so we
          // just pass the block element here to avoid a DOM parentNode call.
          h
        )
      );
      I(
        y,
        v,
        T,
        null,
        _,
        m,
        b,
        x,
        !0
      );
    }
  }, bt = (c, d, h, _, m) => {
    if (d !== h) {
      if (d !== J)
        for (const b in d)
          !It(b) && !(b in h) && i(
            c,
            b,
            d[b],
            null,
            m,
            _
          );
      for (const b in h) {
        if (It(b)) continue;
        const x = h[b], S = d[b];
        x !== S && b !== "value" && i(c, b, S, x, m, _);
      }
      "value" in h && i(c, "value", d.value, h.value, m);
    }
  }, Bt = (c, d, h, _, m, b, x, S, y) => {
    const v = d.el = c ? c.el : l(""), T = d.anchor = c ? c.anchor : l("");
    let { patchFlag: A, dynamicChildren: M, slotScopeIds: k } = d;
    k && (S = S ? S.concat(k) : k), c == null ? (n(v, h, _), n(T, h, _), He(
      // #10007
      // such fragment like `<></>` will be compiled into
      // a fragment which doesn't have a children.
      // In this case fallback to an empty array
      d.children || [],
      h,
      T,
      m,
      b,
      x,
      S,
      y
    )) : A > 0 && A & 64 && M && // #2715 the previous fragment could've been a BAILed one as a result
    // of renderSlot() with no valid children
    c.dynamicChildren ? (Ze(
      c.dynamicChildren,
      M,
      h,
      m,
      b,
      x,
      S
    ), // #2080 if the stable fragment has a key, it's a <template v-for> that may
    //  get moved around. Make sure all root level vnodes inherit el.
    // #2134 or if it's a component root, it may also get moved around
    // as the component is being moved.
    (d.key != null || m && d === m.subTree) && Kr(
      c,
      d,
      !0
      /* shallow */
    )) : V(
      c,
      d,
      h,
      T,
      m,
      b,
      x,
      S,
      y
    );
  }, Wt = (c, d, h, _, m, b, x, S, y) => {
    d.slotScopeIds = S, c == null ? d.shapeFlag & 512 ? m.ctx.activate(
      d,
      h,
      _,
      x,
      y
    ) : ms(
      d,
      h,
      _,
      m,
      b,
      x,
      y
    ) : hn(c, d, y);
  }, ms = (c, d, h, _, m, b, x) => {
    const S = c.component = Zo(
      c,
      _,
      m
    );
    if (Mr(c) && (S.ctx.renderer = vt), Qo(S, !1, x), S.asyncDep) {
      if (m && m.registerDep(S, oe, x), !c.el) {
        const y = S.subTree = ye(lt);
        L(null, y, d, h);
      }
    } else
      oe(
        S,
        c,
        d,
        h,
        m,
        b,
        x
      );
  }, hn = (c, d, h) => {
    const _ = d.component = c.component;
    if (Uo(c, d, h))
      if (_.asyncDep && !_.asyncResolved) {
        z(_, d, h);
        return;
      } else
        _.next = d, _.update();
    else
      d.el = c.el, _.vnode = d;
  }, oe = (c, d, h, _, m, b, x) => {
    const S = () => {
      if (c.isMounted) {
        let { next: A, bu: M, u: k, parent: H, vnode: K } = c;
        {
          const Ie = Gr(c);
          if (Ie) {
            A && (A.el = K.el, z(c, A, x)), Ie.asyncDep.then(() => {
              c.isUnmounted || S();
            });
            return;
          }
        }
        let W = A, fe;
        st(c, !1), A ? (A.el = K.el, z(c, A, x)) : A = K, M && vs(M), (fe = A.props && A.props.onVnodeBeforeUpdate) && $e(fe, H, A, K), st(c, !0);
        const ue = Mn(c), Ae = c.subTree;
        c.subTree = ue, I(
          Ae,
          ue,
          // parent may have changed if it's in a teleport
          p(Ae.el),
          // anchor may have changed if it's in a fragment
          Vt(Ae),
          c,
          m,
          b
        ), A.el = ue.el, W === null && Vo(c, ue.el), k && he(k, m), (fe = A.props && A.props.onVnodeUpdated) && he(
          () => $e(fe, H, A, K),
          m
        );
      } else {
        let A;
        const { el: M, props: k } = d, { bm: H, m: K, parent: W, root: fe, type: ue } = c, Ae = Mt(d);
        st(c, !1), H && vs(H), !Ae && (A = k && k.onVnodeBeforeMount) && $e(A, W, d), st(c, !0);
        {
          fe.ce && fe.ce._injectChildStyle(ue);
          const Ie = c.subTree = Mn(c);
          I(
            null,
            Ie,
            h,
            _,
            c,
            m,
            b
          ), d.el = Ie.el;
        }
        if (K && he(K, m), !Ae && (A = k && k.onVnodeMounted)) {
          const Ie = d;
          he(
            () => $e(A, W, Ie),
            m
          );
        }
        (d.shapeFlag & 256 || W && Mt(W.vnode) && W.vnode.shapeFlag & 256) && c.a && he(c.a, m), c.isMounted = !0, d = h = _ = null;
      }
    };
    c.scope.on();
    const y = c.effect = new ir(S);
    c.scope.off();
    const v = c.update = y.run.bind(y), T = c.job = y.runIfDirty.bind(y);
    T.i = c, T.id = c.uid, y.scheduler = () => on(T), st(c, !0), v();
  }, z = (c, d, h) => {
    d.component = c;
    const _ = c.vnode.props;
    c.vnode = d, c.next = null, $o(c, d.props, _, h), Oo(c, d.children, h), Ye(), yn(c), Xe();
  }, V = (c, d, h, _, m, b, x, S, y = !1) => {
    const v = c && c.children, T = c ? c.shapeFlag : 0, A = d.children, { patchFlag: M, shapeFlag: k } = d;
    if (M > 0) {
      if (M & 128) {
        Ut(
          v,
          A,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        );
        return;
      } else if (M & 256) {
        Qe(
          v,
          A,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        );
        return;
      }
    }
    k & 8 ? (T & 16 && _t(v, m, b), A !== v && u(h, A)) : T & 16 ? k & 16 ? Ut(
      v,
      A,
      h,
      _,
      m,
      b,
      x,
      S,
      y
    ) : _t(v, m, b, !0) : (T & 8 && u(h, ""), k & 16 && He(
      A,
      h,
      _,
      m,
      b,
      x,
      S,
      y
    ));
  }, Qe = (c, d, h, _, m, b, x, S, y) => {
    c = c || ft, d = d || ft;
    const v = c.length, T = d.length, A = Math.min(v, T);
    let M;
    for (M = 0; M < A; M++) {
      const k = d[M] = y ? Be(d[M]) : Ee(d[M]);
      I(
        c[M],
        k,
        h,
        null,
        m,
        b,
        x,
        S,
        y
      );
    }
    v > T ? _t(
      c,
      m,
      b,
      !0,
      !1,
      A
    ) : He(
      d,
      h,
      _,
      m,
      b,
      x,
      S,
      y,
      A
    );
  }, Ut = (c, d, h, _, m, b, x, S, y) => {
    let v = 0;
    const T = d.length;
    let A = c.length - 1, M = T - 1;
    for (; v <= A && v <= M; ) {
      const k = c[v], H = d[v] = y ? Be(d[v]) : Ee(d[v]);
      if (St(k, H))
        I(
          k,
          H,
          h,
          null,
          m,
          b,
          x,
          S,
          y
        );
      else
        break;
      v++;
    }
    for (; v <= A && v <= M; ) {
      const k = c[A], H = d[M] = y ? Be(d[M]) : Ee(d[M]);
      if (St(k, H))
        I(
          k,
          H,
          h,
          null,
          m,
          b,
          x,
          S,
          y
        );
      else
        break;
      A--, M--;
    }
    if (v > A) {
      if (v <= M) {
        const k = M + 1, H = k < T ? d[k].el : _;
        for (; v <= M; )
          I(
            null,
            d[v] = y ? Be(d[v]) : Ee(d[v]),
            h,
            H,
            m,
            b,
            x,
            S,
            y
          ), v++;
      }
    } else if (v > M)
      for (; v <= A; )
        xe(c[v], m, b, !0), v++;
    else {
      const k = v, H = v, K = /* @__PURE__ */ new Map();
      for (v = H; v <= M; v++) {
        const de = d[v] = y ? Be(d[v]) : Ee(d[v]);
        de.key != null && K.set(de.key, v);
      }
      let W, fe = 0;
      const ue = M - H + 1;
      let Ae = !1, Ie = 0;
      const wt = new Array(ue);
      for (v = 0; v < ue; v++) wt[v] = 0;
      for (v = k; v <= A; v++) {
        const de = c[v];
        if (fe >= ue) {
          xe(de, m, b, !0);
          continue;
        }
        let Ce;
        if (de.key != null)
          Ce = K.get(de.key);
        else
          for (W = H; W <= M; W++)
            if (wt[W - H] === 0 && St(de, d[W])) {
              Ce = W;
              break;
            }
        Ce === void 0 ? xe(de, m, b, !0) : (wt[Ce - H] = v + 1, Ce >= Ie ? Ie = Ce : Ae = !0, I(
          de,
          d[Ce],
          h,
          null,
          m,
          b,
          x,
          S,
          y
        ), fe++);
      }
      const mn = Ae ? Po(wt) : ft;
      for (W = mn.length - 1, v = ue - 1; v >= 0; v--) {
        const de = H + v, Ce = d[de], bn = de + 1 < T ? d[de + 1].el : _;
        wt[v] === 0 ? I(
          null,
          Ce,
          h,
          bn,
          m,
          b,
          x,
          S,
          y
        ) : Ae && (W < 0 || v !== mn[W] ? et(Ce, h, bn, 2) : W--);
      }
    }
  }, et = (c, d, h, _, m = null) => {
    const { el: b, type: x, transition: S, children: y, shapeFlag: v } = c;
    if (v & 6) {
      et(c.component.subTree, d, h, _);
      return;
    }
    if (v & 128) {
      c.suspense.move(d, h, _);
      return;
    }
    if (v & 64) {
      x.move(c, d, h, vt);
      return;
    }
    if (x === q) {
      n(b, d, h);
      for (let A = 0; A < y.length; A++)
        et(y[A], d, h, _);
      n(c.anchor, d, h);
      return;
    }
    if (x === Cs) {
      Z(c, d, h);
      return;
    }
    if (_ !== 2 && v & 1 && S)
      if (_ === 0)
        S.beforeEnter(b), n(b, d, h), he(() => S.enter(b), m);
      else {
        const { leave: A, delayLeave: M, afterLeave: k } = S, H = () => n(b, d, h), K = () => {
          A(b, () => {
            H(), k && k();
          });
        };
        M ? M(b, H, K) : K();
      }
    else
      n(b, d, h);
  }, xe = (c, d, h, _ = !1, m = !1) => {
    const {
      type: b,
      props: x,
      ref: S,
      children: y,
      dynamicChildren: v,
      shapeFlag: T,
      patchFlag: A,
      dirs: M,
      cacheIndex: k
    } = c;
    if (A === -2 && (m = !1), S != null && ts(S, null, h, c, !0), k != null && (d.renderCache[k] = void 0), T & 256) {
      d.ctx.deactivate(c);
      return;
    }
    const H = T & 1 && M, K = !Mt(c);
    let W;
    if (K && (W = x && x.onVnodeBeforeUnmount) && $e(W, d, c), T & 6)
      ui(c.component, h, _);
    else {
      if (T & 128) {
        c.suspense.unmount(h, _);
        return;
      }
      H && tt(c, null, d, "beforeUnmount"), T & 64 ? c.type.remove(
        c,
        d,
        h,
        vt,
        _
      ) : v && // #5154
      // when v-once is used inside a block, setBlockTracking(-1) marks the
      // parent block with hasOnce: true
      // so that it doesn't take the fast path during unmount - otherwise
      // components nested in v-once are never unmounted.
      !v.hasOnce && // #1153: fast path should not be taken for non-stable (v-for) fragments
      (b !== q || A > 0 && A & 64) ? _t(
        v,
        d,
        h,
        !1,
        !0
      ) : (b === q && A & 384 || !m && T & 16) && _t(y, d, h), _ && pn(c);
    }
    (K && (W = x && x.onVnodeUnmounted) || H) && he(() => {
      W && $e(W, d, c), H && tt(c, null, d, "unmounted");
    }, h);
  }, pn = (c) => {
    const { type: d, el: h, anchor: _, transition: m } = c;
    if (d === q) {
      ci(h, _);
      return;
    }
    if (d === Cs) {
      D(c);
      return;
    }
    const b = () => {
      r(h), m && !m.persisted && m.afterLeave && m.afterLeave();
    };
    if (c.shapeFlag & 1 && m && !m.persisted) {
      const { leave: x, delayLeave: S } = m, y = () => x(h, b);
      S ? S(c.el, b, y) : y();
    } else
      b();
  }, ci = (c, d) => {
    let h;
    for (; c !== d; )
      h = g(c), r(c), c = h;
    r(d);
  }, ui = (c, d, h) => {
    const { bum: _, scope: m, job: b, subTree: x, um: S, m: y, a: v } = c;
    $n(y), $n(v), _ && vs(_), m.stop(), b && (b.flags |= 8, xe(x, c, d, h)), S && he(S, d), he(() => {
      c.isUnmounted = !0;
    }, d), d && d.pendingBranch && !d.isUnmounted && c.asyncDep && !c.asyncResolved && c.suspenseId === d.pendingId && (d.deps--, d.deps === 0 && d.resolve());
  }, _t = (c, d, h, _ = !1, m = !1, b = 0) => {
    for (let x = b; x < c.length; x++)
      xe(c[x], d, h, _, m);
  }, Vt = (c) => {
    if (c.shapeFlag & 6)
      return Vt(c.component.subTree);
    if (c.shapeFlag & 128)
      return c.suspense.next();
    const d = g(c.anchor || c.el), h = d && d[ro];
    return h ? g(h) : d;
  };
  let bs = !1;
  const gn = (c, d, h) => {
    c == null ? d._vnode && xe(d._vnode, null, null, !0) : I(
      d._vnode || null,
      c,
      d,
      null,
      null,
      null,
      h
    ), d._vnode = c, bs || (bs = !0, yn(), Ar(), bs = !1);
  }, vt = {
    p: I,
    um: xe,
    m: et,
    r: pn,
    mt: ms,
    mc: He,
    pc: V,
    pbc: Ze,
    n: Vt,
    o: e
  };
  return {
    render: gn,
    hydrate: void 0,
    createApp: Ao(gn)
  };
}
function Is({ type: e, props: t }, s) {
  return s === "svg" && e === "foreignObject" || s === "mathml" && e === "annotation-xml" && t && t.encoding && t.encoding.includes("html") ? void 0 : s;
}
function st({ effect: e, job: t }, s) {
  s ? (e.flags |= 32, t.flags |= 4) : (e.flags &= -33, t.flags &= -5);
}
function ko(e, t) {
  return (!e || e && !e.pendingBranch) && t && !t.persisted;
}
function Kr(e, t, s = !1) {
  const n = e.children, r = t.children;
  if (P(n) && P(r))
    for (let i = 0; i < n.length; i++) {
      const o = n[i];
      let l = r[i];
      l.shapeFlag & 1 && !l.dynamicChildren && ((l.patchFlag <= 0 || l.patchFlag === 32) && (l = r[i] = Be(r[i]), l.el = o.el), !s && l.patchFlag !== -2 && Kr(o, l)), l.type === ps && (l.el = o.el);
    }
}
function Po(e) {
  const t = e.slice(), s = [0];
  let n, r, i, o, l;
  const a = e.length;
  for (n = 0; n < a; n++) {
    const f = e[n];
    if (f !== 0) {
      if (r = s[s.length - 1], e[r] < f) {
        t[n] = r, s.push(n);
        continue;
      }
      for (i = 0, o = s.length - 1; i < o; )
        l = i + o >> 1, e[s[l]] < f ? i = l + 1 : o = l;
      f < e[s[i]] && (i > 0 && (t[n] = s[i - 1]), s[i] = n);
    }
  }
  for (i = s.length, o = s[i - 1]; i-- > 0; )
    s[i] = o, o = t[o];
  return s;
}
function Gr(e) {
  const t = e.subTree.component;
  if (t)
    return t.asyncDep && !t.asyncResolved ? t : Gr(t);
}
function $n(e) {
  if (e)
    for (let t = 0; t < e.length; t++)
      e[t].flags |= 8;
}
const Fo = Symbol.for("v-scx"), No = () => zt(Fo);
function Tt(e, t, s) {
  return Jr(e, t, s);
}
function Jr(e, t, s = J) {
  const { immediate: n, deep: r, flush: i, once: o } = s, l = ie({}, s), a = t && n || !t && i !== "post";
  let f;
  if (Ft) {
    if (i === "sync") {
      const w = No();
      f = w.__watcherHandles || (w.__watcherHandles = []);
    } else if (!a) {
      const w = () => {
      };
      return w.stop = Oe, w.resume = Oe, w.pause = Oe, w;
    }
  }
  const u = ce;
  l.call = (w, E, I) => Re(w, u, E, I);
  let p = !1;
  i === "post" ? l.scheduler = (w) => {
    he(w, u && u.suspense);
  } : i !== "sync" && (p = !0, l.scheduler = (w, E) => {
    E ? w() : on(w);
  }), l.augmentJob = (w) => {
    t && (w.flags |= 4), p && (w.flags |= 2, u && (w.id = u.uid, w.i = u));
  };
  const g = Qi(e, t, l);
  return Ft && (f ? f.push(g) : a && g()), g;
}
function Lo(e, t, s) {
  const n = this.proxy, r = Q(e) ? e.includes(".") ? qr(n, e) : () => n[e] : e.bind(n, n);
  let i;
  F(t) ? i = t : (i = t.handler, s = t);
  const o = Ht(this), l = Jr(r, i.bind(n), s);
  return o(), l;
}
function qr(e, t) {
  const s = t.split(".");
  return () => {
    let n = e;
    for (let r = 0; r < s.length && n; r++)
      n = n[s[r]];
    return n;
  };
}
const Ho = (e, t) => t === "modelValue" || t === "model-value" ? e.modelModifiers : e[`${t}Modifiers`] || e[`${Je(t)}Modifiers`] || e[`${at(t)}Modifiers`];
function jo(e, t, ...s) {
  if (e.isUnmounted) return;
  const n = e.vnode.props || J;
  let r = s;
  const i = t.startsWith("update:"), o = i && Ho(n, t.slice(7));
  o && (o.trim && (r = s.map((u) => Q(u) ? u.trim() : u)), o.number && (r = s.map(_i)));
  let l, a = n[l = _s(t)] || // also try camelCase event handler (#2249)
  n[l = _s(Je(t))];
  !a && i && (a = n[l = _s(at(t))]), a && Re(
    a,
    e,
    6,
    r
  );
  const f = n[l + "Once"];
  if (f) {
    if (!e.emitted)
      e.emitted = {};
    else if (e.emitted[l])
      return;
    e.emitted[l] = !0, Re(
      f,
      e,
      6,
      r
    );
  }
}
function zr(e, t, s = !1) {
  const n = t.emitsCache, r = n.get(e);
  if (r !== void 0)
    return r;
  const i = e.emits;
  let o = {}, l = !1;
  if (!F(e)) {
    const a = (f) => {
      const u = zr(f, t, !0);
      u && (l = !0, ie(o, u));
    };
    !s && t.mixins.length && t.mixins.forEach(a), e.extends && a(e.extends), e.mixins && e.mixins.forEach(a);
  }
  return !i && !l ? (Y(e) && n.set(e, null), null) : (P(i) ? i.forEach((a) => o[a] = null) : ie(o, i), Y(e) && n.set(e, o), o);
}
function hs(e, t) {
  return !e || !os(t) ? !1 : (t = t.slice(2).replace(/Once$/, ""), B(e, t[0].toLowerCase() + t.slice(1)) || B(e, at(t)) || B(e, t));
}
function Mn(e) {
  const {
    type: t,
    vnode: s,
    proxy: n,
    withProxy: r,
    propsOptions: [i],
    slots: o,
    attrs: l,
    emit: a,
    render: f,
    renderCache: u,
    props: p,
    data: g,
    setupState: w,
    ctx: E,
    inheritAttrs: I
  } = e, U = es(e);
  let L, X;
  try {
    if (s.shapeFlag & 4) {
      const D = r || n, ee = D;
      L = Ee(
        f.call(
          ee,
          D,
          u,
          p,
          w,
          g,
          E
        )
      ), X = l;
    } else {
      const D = t;
      L = Ee(
        D.length > 1 ? D(
          p,
          { attrs: l, slots: o, emit: a }
        ) : D(
          p,
          null
        )
      ), X = t.props ? l : Bo(l);
    }
  } catch (D) {
    Ot.length = 0, fs(D, e, 1), L = ye(lt);
  }
  let Z = L;
  if (X && I !== !1) {
    const D = Object.keys(X), { shapeFlag: ee } = Z;
    D.length && ee & 7 && (i && D.some(Js) && (X = Wo(
      X,
      i
    )), Z = mt(Z, X, !1, !0));
  }
  return s.dirs && (Z = mt(Z, null, !1, !0), Z.dirs = Z.dirs ? Z.dirs.concat(s.dirs) : s.dirs), s.transition && ln(Z, s.transition), L = Z, es(U), L;
}
const Bo = (e) => {
  let t;
  for (const s in e)
    (s === "class" || s === "style" || os(s)) && ((t || (t = {}))[s] = e[s]);
  return t;
}, Wo = (e, t) => {
  const s = {};
  for (const n in e)
    (!Js(n) || !(n.slice(9) in t)) && (s[n] = e[n]);
  return s;
};
function Uo(e, t, s) {
  const { props: n, children: r, component: i } = e, { props: o, children: l, patchFlag: a } = t, f = i.emitsOptions;
  if (t.dirs || t.transition)
    return !0;
  if (s && a >= 0) {
    if (a & 1024)
      return !0;
    if (a & 16)
      return n ? En(n, o, f) : !!o;
    if (a & 8) {
      const u = t.dynamicProps;
      for (let p = 0; p < u.length; p++) {
        const g = u[p];
        if (o[g] !== n[g] && !hs(f, g))
          return !0;
      }
    }
  } else
    return (r || l) && (!l || !l.$stable) ? !0 : n === o ? !1 : n ? o ? En(n, o, f) : !0 : !!o;
  return !1;
}
function En(e, t, s) {
  const n = Object.keys(t);
  if (n.length !== Object.keys(e).length)
    return !0;
  for (let r = 0; r < n.length; r++) {
    const i = n[r];
    if (t[i] !== e[i] && !hs(s, i))
      return !0;
  }
  return !1;
}
function Vo({ vnode: e, parent: t }, s) {
  for (; t; ) {
    const n = t.subTree;
    if (n.suspense && n.suspense.activeBranch === e && (n.el = e.el), n === e)
      (e = t.vnode).el = s, t = t.parent;
    else
      break;
  }
}
const Yr = (e) => e.__isSuspense;
function Ko(e, t) {
  t && t.pendingBranch ? P(e) ? t.effects.push(...e) : t.effects.push(e) : so(e);
}
const q = Symbol.for("v-fgt"), ps = Symbol.for("v-txt"), lt = Symbol.for("v-cmt"), Cs = Symbol.for("v-stc"), Ot = [];
let me = null;
function $(e = !1) {
  Ot.push(me = e ? null : []);
}
function Go() {
  Ot.pop(), me = Ot[Ot.length - 1] || null;
}
let Pt = 1;
function Tn(e, t = !1) {
  Pt += e, e < 0 && me && t && (me.hasOnce = !0);
}
function Xr(e) {
  return e.dynamicChildren = Pt > 0 ? me || ft : null, Go(), Pt > 0 && me && me.push(e), e;
}
function R(e, t, s, n, r, i) {
  return Xr(
    C(
      e,
      t,
      s,
      n,
      r,
      i,
      !0
    )
  );
}
function Ke(e, t, s, n, r) {
  return Xr(
    ye(
      e,
      t,
      s,
      n,
      r,
      !0
    )
  );
}
function Zr(e) {
  return e ? e.__v_isVNode === !0 : !1;
}
function St(e, t) {
  return e.type === t.type && e.key === t.key;
}
const Qr = ({ key: e }) => e ?? null, Yt = ({
  ref: e,
  ref_key: t,
  ref_for: s
}) => (typeof e == "number" && (e = "" + e), e != null ? Q(e) || re(e) || F(e) ? { i: Te, r: e, k: t, f: !!s } : e : null);
function C(e, t = null, s = null, n = 0, r = null, i = e === q ? 0 : 1, o = !1, l = !1) {
  const a = {
    __v_isVNode: !0,
    __v_skip: !0,
    type: e,
    props: t,
    key: t && Qr(t),
    ref: t && Yt(t),
    scopeId: Cr,
    slotScopeIds: null,
    children: s,
    component: null,
    suspense: null,
    ssContent: null,
    ssFallback: null,
    dirs: null,
    transition: null,
    el: null,
    anchor: null,
    target: null,
    targetStart: null,
    targetAnchor: null,
    staticCount: 0,
    shapeFlag: i,
    patchFlag: n,
    dynamicProps: r,
    dynamicChildren: null,
    appContext: null,
    ctx: Te
  };
  return l ? (un(a, s), i & 128 && e.normalize(a)) : s && (a.shapeFlag |= Q(s) ? 8 : 16), Pt > 0 && // avoid a block node from tracking itself
  !o && // has current parent block
  me && // presence of a patch flag indicates this node needs patching on updates.
  // component nodes also should always be patched, because even if the
  // component doesn't need to update, it needs to persist the instance on to
  // the next vnode so that it can be properly unmounted later.
  (a.patchFlag > 0 || i & 6) && // the EVENTS flag is only for hydration and if it is the only flag, the
  // vnode should not be considered dynamic due to handler caching.
  a.patchFlag !== 32 && me.push(a), a;
}
const ye = Jo;
function Jo(e, t = null, s = null, n = 0, r = null, i = !1) {
  if ((!e || e === mo) && (e = lt), Zr(e)) {
    const l = mt(
      e,
      t,
      !0
      /* mergeRef: true */
    );
    return s && un(l, s), Pt > 0 && !i && me && (l.shapeFlag & 6 ? me[me.indexOf(e)] = l : me.push(l)), l.patchFlag = -2, l;
  }
  if (nl(e) && (e = e.__vccOpts), t) {
    t = qo(t);
    let { class: l, style: a } = t;
    l && !Q(l) && (t.class = ze(l)), Y(a) && (nn(a) && !P(a) && (a = ie({}, a)), t.style = ge(a));
  }
  const o = Q(e) ? 1 : Yr(e) ? 128 : io(e) ? 64 : Y(e) ? 4 : F(e) ? 2 : 0;
  return C(
    e,
    t,
    s,
    n,
    r,
    o,
    i,
    !0
  );
}
function qo(e) {
  return e ? nn(e) || Lr(e) ? ie({}, e) : e : null;
}
function mt(e, t, s = !1, n = !1) {
  const { props: r, ref: i, patchFlag: o, children: l, transition: a } = e, f = t ? zo(r || {}, t) : r, u = {
    __v_isVNode: !0,
    __v_skip: !0,
    type: e.type,
    props: f,
    key: f && Qr(f),
    ref: t && t.ref ? (
      // #2078 in the case of <component :is="vnode" ref="extra"/>
      // if the vnode itself already has a ref, cloneVNode will need to merge
      // the refs so the single vnode can be set on multiple refs
      s && i ? P(i) ? i.concat(Yt(t)) : [i, Yt(t)] : Yt(t)
    ) : i,
    scopeId: e.scopeId,
    slotScopeIds: e.slotScopeIds,
    children: l,
    target: e.target,
    targetStart: e.targetStart,
    targetAnchor: e.targetAnchor,
    staticCount: e.staticCount,
    shapeFlag: e.shapeFlag,
    // if the vnode is cloned with extra props, we can no longer assume its
    // existing patch flag to be reliable and need to add the FULL_PROPS flag.
    // note: preserve flag for fragments since they use the flag for children
    // fast paths only.
    patchFlag: t && e.type !== q ? o === -1 ? 16 : o | 16 : o,
    dynamicProps: e.dynamicProps,
    dynamicChildren: e.dynamicChildren,
    appContext: e.appContext,
    dirs: e.dirs,
    transition: a,
    // These should technically only be non-null on mounted VNodes. However,
    // they *should* be copied for kept-alive vnodes. So we just always copy
    // them since them being non-null during a mount doesn't affect the logic as
    // they will simply be overwritten.
    component: e.component,
    suspense: e.suspense,
    ssContent: e.ssContent && mt(e.ssContent),
    ssFallback: e.ssFallback && mt(e.ssFallback),
    el: e.el,
    anchor: e.anchor,
    ctx: e.ctx,
    ce: e.ce
  };
  return a && n && ln(
    u,
    a.clone(u)
  ), u;
}
function ve(e = " ", t = 0) {
  return ye(ps, null, e, t);
}
function te(e = "", t = !1) {
  return t ? ($(), Ke(lt, null, e)) : ye(lt, null, e);
}
function Ee(e) {
  return e == null || typeof e == "boolean" ? ye(lt) : P(e) ? ye(
    q,
    null,
    // #3666, avoid reference pollution when reusing vnode
    e.slice()
  ) : Zr(e) ? Be(e) : ye(ps, null, String(e));
}
function Be(e) {
  return e.el === null && e.patchFlag !== -1 || e.memo ? e : mt(e);
}
function un(e, t) {
  let s = 0;
  const { shapeFlag: n } = e;
  if (t == null)
    t = null;
  else if (P(t))
    s = 16;
  else if (typeof t == "object")
    if (n & 65) {
      const r = t.default;
      r && (r._c && (r._d = !1), un(e, r()), r._c && (r._d = !0));
      return;
    } else {
      s = 32;
      const r = t._;
      !r && !Lr(t) ? t._ctx = Te : r === 3 && Te && (Te.slots._ === 1 ? t._ = 1 : (t._ = 2, e.patchFlag |= 1024));
    }
  else F(t) ? (t = { default: t, _ctx: Te }, s = 32) : (t = String(t), n & 64 ? (s = 16, t = [ve(t)]) : s = 8);
  e.children = t, e.shapeFlag |= s;
}
function zo(...e) {
  const t = {};
  for (let s = 0; s < e.length; s++) {
    const n = e[s];
    for (const r in n)
      if (r === "class")
        t.class !== n.class && (t.class = ze([t.class, n.class]));
      else if (r === "style")
        t.style = ge([t.style, n.style]);
      else if (os(r)) {
        const i = t[r], o = n[r];
        o && i !== o && !(P(i) && i.includes(o)) && (t[r] = i ? [].concat(i, o) : o);
      } else r !== "" && (t[r] = n[r]);
  }
  return t;
}
function $e(e, t, s, n = null) {
  Re(e, t, 7, [
    s,
    n
  ]);
}
const Yo = Pr();
let Xo = 0;
function Zo(e, t, s) {
  const n = e.type, r = (t ? t.appContext : e.appContext) || Yo, i = {
    uid: Xo++,
    vnode: e,
    type: n,
    parent: t,
    appContext: r,
    root: null,
    // to be immediately set
    next: null,
    subTree: null,
    // will be set synchronously right after creation
    effect: null,
    update: null,
    // will be set synchronously right after creation
    job: null,
    scope: new Ii(
      !0
      /* detached */
    ),
    render: null,
    proxy: null,
    exposed: null,
    exposeProxy: null,
    withProxy: null,
    provides: t ? t.provides : Object.create(r.provides),
    ids: t ? t.ids : ["", 0, 0],
    accessCache: null,
    renderCache: [],
    // local resolved assets
    components: null,
    directives: null,
    // resolved props and emits options
    propsOptions: jr(n, r),
    emitsOptions: zr(n, r),
    // emit
    emit: null,
    // to be set immediately
    emitted: null,
    // props default value
    propsDefaults: J,
    // inheritAttrs
    inheritAttrs: n.inheritAttrs,
    // state
    ctx: J,
    data: J,
    props: J,
    attrs: J,
    slots: J,
    refs: J,
    setupState: J,
    setupContext: null,
    // suspense related
    suspense: s,
    suspenseId: s ? s.pendingId : 0,
    asyncDep: null,
    asyncResolved: !1,
    // lifecycle hooks
    // not using enums here because it results in computed properties
    isMounted: !1,
    isUnmounted: !1,
    isDeactivated: !1,
    bc: null,
    c: null,
    bm: null,
    m: null,
    bu: null,
    u: null,
    um: null,
    bum: null,
    da: null,
    a: null,
    rtg: null,
    rtc: null,
    ec: null,
    sp: null
  };
  return i.ctx = { _: i }, i.root = t ? t.root : i, i.emit = jo.bind(null, i), e.ce && e.ce(i), i;
}
let ce = null, ns, Bs;
{
  const e = cs(), t = (s, n) => {
    let r;
    return (r = e[s]) || (r = e[s] = []), r.push(n), (i) => {
      r.length > 1 ? r.forEach((o) => o(i)) : r[0](i);
    };
  };
  ns = t(
    "__VUE_INSTANCE_SETTERS__",
    (s) => ce = s
  ), Bs = t(
    "__VUE_SSR_SETTERS__",
    (s) => Ft = s
  );
}
const Ht = (e) => {
  const t = ce;
  return ns(e), e.scope.on(), () => {
    e.scope.off(), ns(t);
  };
}, On = () => {
  ce && ce.scope.off(), ns(null);
};
function ei(e) {
  return e.vnode.shapeFlag & 4;
}
let Ft = !1;
function Qo(e, t = !1, s = !1) {
  t && Bs(t);
  const { props: n, children: r } = e.vnode, i = ei(e);
  Co(e, n, i, t), To(e, r, s);
  const o = i ? el(e, t) : void 0;
  return t && Bs(!1), o;
}
function el(e, t) {
  const s = e.type;
  e.accessCache = /* @__PURE__ */ Object.create(null), e.proxy = new Proxy(e.ctx, bo);
  const { setup: n } = s;
  if (n) {
    Ye();
    const r = e.setupContext = n.length > 1 ? sl(e) : null, i = Ht(e), o = Lt(
      n,
      e,
      0,
      [
        e.props,
        r
      ]
    ), l = Xn(o);
    if (Xe(), i(), (l || e.sp) && !Mt(e) && $r(e), l) {
      if (o.then(On, On), t)
        return o.then((a) => {
          Rn(e, a);
        }).catch((a) => {
          fs(a, e, 0);
        });
      e.asyncDep = o;
    } else
      Rn(e, o);
  } else
    ti(e);
}
function Rn(e, t, s) {
  F(t) ? e.type.__ssrInlineRender ? e.ssrRender = t : e.render = t : Y(t) && (e.setupState = yr(t)), ti(e);
}
function ti(e, t, s) {
  const n = e.type;
  e.render || (e.render = n.render || Oe);
  {
    const r = Ht(e);
    Ye();
    try {
      _o(e);
    } finally {
      Xe(), r();
    }
  }
}
const tl = {
  get(e, t) {
    return se(e, "get", ""), e[t];
  }
};
function sl(e) {
  const t = (s) => {
    e.exposed = s || {};
  };
  return {
    attrs: new Proxy(e.attrs, tl),
    slots: e.slots,
    emit: e.emit,
    expose: t
  };
}
function fn(e) {
  return e.exposed ? e.exposeProxy || (e.exposeProxy = new Proxy(yr(Gi(e.exposed)), {
    get(t, s) {
      if (s in t)
        return t[s];
      if (s in Et)
        return Et[s](e);
    },
    has(t, s) {
      return s in t || s in Et;
    }
  })) : e.proxy;
}
function nl(e) {
  return F(e) && "__vccOpts" in e;
}
const it = (e, t) => Xi(e, t, Ft), rl = "3.5.13";
/**
* @vue/runtime-dom v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
let Ws;
const Dn = typeof window < "u" && window.trustedTypes;
if (Dn)
  try {
    Ws = /* @__PURE__ */ Dn.createPolicy("vue", {
      createHTML: (e) => e
    });
  } catch {
  }
const si = Ws ? (e) => Ws.createHTML(e) : (e) => e, il = "http://www.w3.org/2000/svg", ol = "http://www.w3.org/1998/Math/MathML", ke = typeof document < "u" ? document : null, kn = ke && /* @__PURE__ */ ke.createElement("template"), ll = {
  insert: (e, t, s) => {
    t.insertBefore(e, s || null);
  },
  remove: (e) => {
    const t = e.parentNode;
    t && t.removeChild(e);
  },
  createElement: (e, t, s, n) => {
    const r = t === "svg" ? ke.createElementNS(il, e) : t === "mathml" ? ke.createElementNS(ol, e) : s ? ke.createElement(e, { is: s }) : ke.createElement(e);
    return e === "select" && n && n.multiple != null && r.setAttribute("multiple", n.multiple), r;
  },
  createText: (e) => ke.createTextNode(e),
  createComment: (e) => ke.createComment(e),
  setText: (e, t) => {
    e.nodeValue = t;
  },
  setElementText: (e, t) => {
    e.textContent = t;
  },
  parentNode: (e) => e.parentNode,
  nextSibling: (e) => e.nextSibling,
  querySelector: (e) => ke.querySelector(e),
  setScopeId(e, t) {
    e.setAttribute(t, "");
  },
  // __UNSAFE__
  // Reason: innerHTML.
  // Static content here can only come from compiled templates.
  // As long as the user only uses trusted templates, this is safe.
  insertStaticContent(e, t, s, n, r, i) {
    const o = s ? s.previousSibling : t.lastChild;
    if (r && (r === i || r.nextSibling))
      for (; t.insertBefore(r.cloneNode(!0), s), !(r === i || !(r = r.nextSibling)); )
        ;
    else {
      kn.innerHTML = si(
        n === "svg" ? `<svg>${e}</svg>` : n === "mathml" ? `<math>${e}</math>` : e
      );
      const l = kn.content;
      if (n === "svg" || n === "mathml") {
        const a = l.firstChild;
        for (; a.firstChild; )
          l.appendChild(a.firstChild);
        l.removeChild(a);
      }
      t.insertBefore(l, s);
    }
    return [
      // first
      o ? o.nextSibling : t.firstChild,
      // last
      s ? s.previousSibling : t.lastChild
    ];
  }
}, al = Symbol("_vtc");
function cl(e, t, s) {
  const n = e[al];
  n && (t = (t ? [t, ...n] : [...n]).join(" ")), t == null ? e.removeAttribute("class") : s ? e.setAttribute("class", t) : e.className = t;
}
const Pn = Symbol("_vod"), ul = Symbol("_vsh"), fl = Symbol(""), dl = /(^|;)\s*display\s*:/;
function hl(e, t, s) {
  const n = e.style, r = Q(s);
  let i = !1;
  if (s && !r) {
    if (t)
      if (Q(t))
        for (const o of t.split(";")) {
          const l = o.slice(0, o.indexOf(":")).trim();
          s[l] == null && Xt(n, l, "");
        }
      else
        for (const o in t)
          s[o] == null && Xt(n, o, "");
    for (const o in s)
      o === "display" && (i = !0), Xt(n, o, s[o]);
  } else if (r) {
    if (t !== s) {
      const o = n[fl];
      o && (s += ";" + o), n.cssText = s, i = dl.test(s);
    }
  } else t && e.removeAttribute("style");
  Pn in e && (e[Pn] = i ? n.display : "", e[ul] && (n.display = "none"));
}
const Fn = /\s*!important$/;
function Xt(e, t, s) {
  if (P(s))
    s.forEach((n) => Xt(e, t, n));
  else if (s == null && (s = ""), t.startsWith("--"))
    e.setProperty(t, s);
  else {
    const n = pl(e, t);
    Fn.test(s) ? e.setProperty(
      at(n),
      s.replace(Fn, ""),
      "important"
    ) : e[n] = s;
  }
}
const Nn = ["Webkit", "Moz", "ms"], $s = {};
function pl(e, t) {
  const s = $s[t];
  if (s)
    return s;
  let n = Je(t);
  if (n !== "filter" && n in e)
    return $s[t] = n;
  n = er(n);
  for (let r = 0; r < Nn.length; r++) {
    const i = Nn[r] + n;
    if (i in e)
      return $s[t] = i;
  }
  return t;
}
const Ln = "http://www.w3.org/1999/xlink";
function Hn(e, t, s, n, r, i = Ai(t)) {
  n && t.startsWith("xlink:") ? s == null ? e.removeAttributeNS(Ln, t.slice(6, t.length)) : e.setAttributeNS(Ln, t, s) : s == null || i && !sr(s) ? e.removeAttribute(t) : e.setAttribute(
    t,
    i ? "" : qe(s) ? String(s) : s
  );
}
function jn(e, t, s, n, r) {
  if (t === "innerHTML" || t === "textContent") {
    s != null && (e[t] = t === "innerHTML" ? si(s) : s);
    return;
  }
  const i = e.tagName;
  if (t === "value" && i !== "PROGRESS" && // custom elements may use _value internally
  !i.includes("-")) {
    const l = i === "OPTION" ? e.getAttribute("value") || "" : e.value, a = s == null ? (
      // #11647: value should be set as empty string for null and undefined,
      // but <input type="checkbox"> should be set as 'on'.
      e.type === "checkbox" ? "on" : ""
    ) : String(s);
    (l !== a || !("_value" in e)) && (e.value = a), s == null && e.removeAttribute(t), e._value = s;
    return;
  }
  let o = !1;
  if (s === "" || s == null) {
    const l = typeof e[t];
    l === "boolean" ? s = sr(s) : s == null && l === "string" ? (s = "", o = !0) : l === "number" && (s = 0, o = !0);
  }
  try {
    e[t] = s;
  } catch {
  }
  o && e.removeAttribute(r || t);
}
function gl(e, t, s, n) {
  e.addEventListener(t, s, n);
}
function ml(e, t, s, n) {
  e.removeEventListener(t, s, n);
}
const Bn = Symbol("_vei");
function bl(e, t, s, n, r = null) {
  const i = e[Bn] || (e[Bn] = {}), o = i[t];
  if (n && o)
    o.value = n;
  else {
    const [l, a] = _l(t);
    if (n) {
      const f = i[t] = yl(
        n,
        r
      );
      gl(e, l, f, a);
    } else o && (ml(e, l, o, a), i[t] = void 0);
  }
}
const Wn = /(?:Once|Passive|Capture)$/;
function _l(e) {
  let t;
  if (Wn.test(e)) {
    t = {};
    let n;
    for (; n = e.match(Wn); )
      e = e.slice(0, e.length - n[0].length), t[n[0].toLowerCase()] = !0;
  }
  return [e[2] === ":" ? e.slice(3) : at(e.slice(2)), t];
}
let Ms = 0;
const vl = /* @__PURE__ */ Promise.resolve(), wl = () => Ms || (vl.then(() => Ms = 0), Ms = Date.now());
function yl(e, t) {
  const s = (n) => {
    if (!n._vts)
      n._vts = Date.now();
    else if (n._vts <= s.attached)
      return;
    Re(
      Sl(n, s.value),
      t,
      5,
      [n]
    );
  };
  return s.value = e, s.attached = wl(), s;
}
function Sl(e, t) {
  if (P(t)) {
    const s = e.stopImmediatePropagation;
    return e.stopImmediatePropagation = () => {
      s.call(e), e._stopped = !0;
    }, t.map(
      (n) => (r) => !r._stopped && n && n(r)
    );
  } else
    return t;
}
const Un = (e) => e.charCodeAt(0) === 111 && e.charCodeAt(1) === 110 && // lowercase letter
e.charCodeAt(2) > 96 && e.charCodeAt(2) < 123, xl = (e, t, s, n, r, i) => {
  const o = r === "svg";
  t === "class" ? cl(e, n, o) : t === "style" ? hl(e, s, n) : os(t) ? Js(t) || bl(e, t, s, n, i) : (t[0] === "." ? (t = t.slice(1), !0) : t[0] === "^" ? (t = t.slice(1), !1) : Al(e, t, n, o)) ? (jn(e, t, n), !e.tagName.includes("-") && (t === "value" || t === "checked" || t === "selected") && Hn(e, t, n, o, i, t !== "value")) : /* #11081 force set props for possible async custom element */ e._isVueCE && (/[A-Z]/.test(t) || !Q(n)) ? jn(e, Je(t), n, i, t) : (t === "true-value" ? e._trueValue = n : t === "false-value" && (e._falseValue = n), Hn(e, t, n, o));
};
function Al(e, t, s, n) {
  if (n)
    return !!(t === "innerHTML" || t === "textContent" || t in e && Un(t) && F(s));
  if (t === "spellcheck" || t === "draggable" || t === "translate" || t === "form" || t === "list" && e.tagName === "INPUT" || t === "type" && e.tagName === "TEXTAREA")
    return !1;
  if (t === "width" || t === "height") {
    const r = e.tagName;
    if (r === "IMG" || r === "VIDEO" || r === "CANVAS" || r === "SOURCE")
      return !1;
  }
  return Un(t) && Q(s) ? !1 : t in e;
}
const Il = /* @__PURE__ */ ie({ patchProp: xl }, ll);
let Vn;
function Cl() {
  return Vn || (Vn = Ro(Il));
}
const $l = (...e) => {
  const t = Cl().createApp(...e), { mount: s } = t;
  return t.mount = (n) => {
    const r = El(n);
    if (!r) return;
    const i = t._component;
    !F(i) && !i.render && !i.template && (i.template = r.innerHTML), r.nodeType === 1 && (r.textContent = "");
    const o = s(r, !1, Ml(r));
    return r instanceof Element && (r.removeAttribute("v-cloak"), r.setAttribute("data-v-app", "")), o;
  }, t;
};
function Ml(e) {
  if (e instanceof SVGElement)
    return "svg";
  if (typeof MathMLElement == "function" && e instanceof MathMLElement)
    return "mathml";
}
function El(e) {
  return Q(e) ? document.querySelector(e) : e;
}
const Kn = 1e3, Tl = 3e4;
function Ol({ win: e, url: t = "/api/live" }) {
  const s = /* @__PURE__ */ new Map();
  let n = /* @__PURE__ */ new Set(), r = Kn;
  const i = (l) => {
    for (const a of l)
      for (const f of s.get(a) || []) f();
  }, o = () => {
    const { protocol: l, host: a } = e.location, f = new e.WebSocket(
      `${l === "https:" ? "wss" : "ws"}://${a}${t}`
    );
    f.onmessage = ({ data: u }) => {
      const p = JSON.parse(u);
      p.type === "hello" && (n = new Set(p.topics), r = Kn), i(p.topics);
    }, f.onclose = () => {
      n = /* @__PURE__ */ new Set(), e.setTimeout(o, r), r = Math.min(r * 2, Tl);
    };
  };
  return o(), {
    covers: (l) => n.has(l),
    on(l, a) {
      return s.has(l) || s.set(l, /* @__PURE__ */ new Set()), s.get(l).add(a), n.has(l) && a(), () => s.get(l).delete(a);
    }
  };
}
function Rl(e = window) {
  return e.dashboardLiveChannel || (e.dashboardLiveChannel = Ol({ win: e })), e.dashboardLiveChannel;
}
const Dl = /* @__PURE__ */ new Set();
function Es(e) {
  return e.executionHost !== null && Dl.has(e.executionHost.trim().toLowerCase());
}
function kl(e) {
  var t;
  return !!((t = e.executionHost) != null && t.trim());
}
function Pl(e, t, s) {
  return e.logs.filter((n) => {
    if (n.cursor <= s.get(n.runId)) return !1;
    if (t.mode === "all") return !0;
    if (n.runId !== t.runId) return !1;
    const r = e.runs[n.runId];
    return (n.phaseId && (r == null ? void 0 : r.instanceOfPhase[n.phaseId]) || n.instanceId || n.phaseId) === t.instanceId;
  });
}
function Fl(e, t, s) {
  s.set(t, Math.max(s.get(t), e.maxCursor));
}
const Us = "@runner", Gn = 5e3;
function Nl() {
  return { runs: {}, logs: [], seen: {}, maxCursor: 0 };
}
function ni(e) {
  return e.outcome !== null || e.abandoned;
}
function Ll(e) {
  return Object.values(e.phases).sort((t, s) => t.order - s.order);
}
function qt(e) {
  e.visible = Ll(e).map((t) => t.instanceId);
}
function Hl(e, t, s) {
  e.visible = e.visible.map((n) => n === t ? s : n);
  for (const n of e.arrows)
    n.from === t && (n.from = s), n.to === t && (n.to = s);
}
const jl = /* @__PURE__ */ new Set([
  "phase_start",
  "bound",
  "progress",
  "tool_call",
  "tool_result",
  "message",
  "log"
]);
function Jn(e) {
  return {
    runId: e.run_id,
    adwName: e.adw_name,
    status: e.status,
    startedAt: e.started_at,
    endedAt: e.ended_at,
    failure: e.failure,
    phases: {},
    instanceOfPhase: {},
    arrows: [],
    visible: [],
    executionHost: e.execution_host ?? null
  };
}
function ri(e, t) {
  return {
    instanceId: t,
    runId: e.run_id,
    phaseId: "",
    name: e.phase_name || t,
    attempt: e.attempt,
    className: "",
    purpose: "",
    order: e.cursor,
    constructed: !1,
    started: !1,
    outcome: null,
    abandoned: !1,
    startedAt: 0,
    endedAt: 0,
    lastProgressAt: 0,
    waitDeadlineAt: null,
    waitReason: "",
    cleanup: "",
    error: "",
    errorAt: ""
  };
}
function Bl(e, t) {
  return t.phase_id && e.instanceOfPhase[t.phase_id] ? e.instanceOfPhase[t.phase_id] : t.instance_id || t.phase_id;
}
function Wl(e, t) {
  const s = t.instance_id, n = e.phases[t.phase_id], r = e.phases[s] ?? ri(t, s);
  return n && n !== r && (r.started = r.started || n.started, r.startedAt = r.startedAt || n.startedAt, r.lastProgressAt = Math.max(
    r.lastProgressAt,
    n.lastProgressAt
  ), r.outcome = r.outcome ?? n.outcome, r.endedAt = r.endedAt || n.endedAt, r.error = r.error || n.error, r.errorAt = r.errorAt || n.errorAt, delete e.phases[t.phase_id], Hl(e, t.phase_id, s)), e.phases[s] = r, e.instanceOfPhase[t.phase_id] = s, r.phaseId = t.phase_id, r;
}
function rs(e, t, s, n, r, i) {
  e.arrows.push({
    id: t.event_id,
    cursor: t.cursor,
    at: Date.parse(t.recorded_at) || 0,
    kind: t.kind,
    from: s,
    to: n,
    text: r,
    dashed: i,
    failed: t.kind === "phase_end" && t.status === "fail"
  });
}
function Ul(e, t, s) {
  if (t.kind === "progress") {
    t.message && rs(e, t, s, s, t.message, !1);
    return;
  }
  if (t.kind !== "tool_call" && t.kind !== "tool_result" && t.kind !== "message")
    return;
  const n = t.kind === "message" && t.source_instance && t.target_instance;
  rs(
    e,
    t,
    n ? t.source_instance : s,
    n ? t.target_instance : s,
    t.message,
    t.kind === "tool_result"
  );
}
function Vl(e, t) {
  if (!e || !t) return "";
  const s = Math.max(0, t - e);
  return s < 1e3 ? `${Math.round(s)} ms` : `${(s / 1e3).toFixed(1)}s`;
}
function Kl(e, t) {
  var i;
  const s = Date.parse(t.recorded_at) || 0, n = Bl(e, t);
  if (!n) {
    t.kind === "error" && t.message && (e.recordedError = {
      detail: t.message,
      recorded_at: t.recorded_at,
      agent: ""
    });
    return;
  }
  let r;
  if (t.kind === "bound" ? r = Wl(e, t) : ((i = e.phases)[n] ?? (i[n] = ri(t, n)), r = e.phases[n]), t.attempt !== null && t.attempt !== void 0 && (r.attempt = t.attempt), Ul(e, t, r.instanceId), t.kind === "constructed" ? (r.constructed = !0, r.className = t.message) : t.kind === "purpose" ? r.purpose = t.message : t.kind === "cleanup" ? (r.cleanup = t.message, !r.started && r.outcome === null && (r.abandoned = !0)) : t.kind === "error" && (r.error = t.message, r.errorAt = t.recorded_at), r.outcome !== null || r.abandoned) {
    qt(e);
    return;
  }
  if (t.kind === "phase_end" && t.status && t.status !== "running") {
    r.outcome = t.status, r.endedAt = s, r.started = !0, rs(
      e,
      t,
      r.instanceId,
      Us,
      [t.status, Vl(r.startedAt, s), r.error].filter(Boolean).join(" · "),
      !0
    ), qt(e);
    return;
  }
  if (t.kind === "waiting" ? (r.waitDeadlineAt = t.deadline_at ? Date.parse(t.deadline_at) : null, r.waitReason = t.message, r.lastProgressAt = s) : jl.has(t.kind) && (r.waitDeadlineAt = null, r.waitReason = "", r.lastProgressAt = s), (t.kind === "phase_start" || t.kind === "bound") && !r.started) {
    r.started = !0, r.startedAt = s, t.kind === "phase_start" && (r.phaseId = t.phase_id), rs(e, t, Us, r.instanceId, r.name, !1), qt(e);
    return;
  }
  qt(e);
}
function Gl(e) {
  const t = [e.run_id, e.phase_name, e.kind].filter(Boolean).join(" ");
  return `${e.recorded_at} [${t}] ${e.message}`;
}
function Jl(e, t) {
  var i, o, l, a;
  const s = t.events.filter((f) => !e.seen[f.event_id]), n = t.runs.some((f) => {
    var p, g, w, E, I, U;
    const u = e.runs[f.run_id];
    return !u || u.status !== f.status || u.endedAt !== f.ended_at || ((p = u.failure) == null ? void 0 : p.detail) !== ((g = f.failure) == null ? void 0 : g.detail) || ((w = u.failure) == null ? void 0 : w.recorded_at) !== ((E = f.failure) == null ? void 0 : E.recorded_at) || ((I = u.failure) == null ? void 0 : I.agent) !== ((U = f.failure) == null ? void 0 : U.agent);
  });
  if (s.length === 0 && !n) return e;
  const r = structuredClone(e);
  for (const f of t.runs) {
    (i = r.runs)[o = f.run_id] ?? (i[o] = Jn(f));
    const u = r.runs[f.run_id];
    u.status = f.status, u.endedAt = f.ended_at, u.failure = f.failure, u.executionHost = f.execution_host ?? u.executionHost;
  }
  for (const f of s.sort((u, p) => u.cursor - p.cursor)) {
    r.seen[f.event_id] = !0, r.maxCursor = Math.max(r.maxCursor, f.cursor), (l = r.runs)[a = f.run_id] ?? (l[a] = Jn({
      run_id: f.run_id,
      adw_name: f.adw_name,
      status: "running",
      started_at: f.recorded_at,
      ended_at: null,
      execution_host: f.execution_host ?? null
    }));
    const u = r.runs[f.run_id];
    Kl(u, f), r.logs.push({
      cursor: f.cursor,
      eventId: f.event_id,
      runId: f.run_id,
      phaseId: f.phase_id,
      instanceId: f.instance_id,
      recordedAt: f.recorded_at,
      kind: f.kind,
      text: Gl(f)
    });
  }
  return r.logs.sort((f, u) => f.cursor - u.cursor), r.logs.length > Gn && r.logs.splice(0, r.logs.length - Gn), r;
}
function ii(e) {
  return [
    e.adw_id,
    e.task_id,
    e.bridge_task_id,
    e.request_id
  ].filter(Boolean);
}
function ql(e) {
  return [...new Set(e.map((t) => t.agent).filter(Boolean))].sort();
}
function zl(e, t) {
  return !(t.agent && e.agent !== t.agent || t.runId && !ii(e).includes(t.runId));
}
function Yl(e, t) {
  return {
    key: `${t}:${e.at}:${e.kind}:${e.source}`,
    at: e.at,
    machine: e.machine,
    agent: e.agent,
    kind: e.kind,
    state: e.state,
    text: e.message,
    ids: ii(e).join(" · ")
  };
}
function Xl(e, t) {
  return e.filter((s) => zl(s, t)).map((s, n) => Yl(s, n));
}
function Zl(e) {
  for (let t = e.length - 1; t >= 0; t -= 1)
    if (e[t].kind === "status") return e[t].state;
  return "";
}
function Ql(e) {
  const t = (e.agent_events ?? []).filter(
    (s) => s.kind === "task.stalled"
  );
  return t.length ? [...e.supervisor_events, ...t].sort(
    (s, n) => Date.parse(s.at) - Date.parse(n.at)
  ) : e.supervisor_events;
}
const ea = {
  idle: "Idle -- no ADW run recorded yet",
  live: "Live",
  completed: "Completed",
  pinned: "Pinned after failure"
}, oi = {
  waiting: "Waiting",
  running: "Running",
  stalled: "Stalled",
  fail: "Fail",
  pass: "Pass"
};
function Vs(e, t) {
  if (!e) return "";
  const s = Math.max(0, Math.round((t - e) / 1e3));
  return s >= 60 ? `${Math.floor(s / 60)}m ${s % 60}s` : `${s}s`;
}
function ta(e, t, s, n, r, i) {
  let o = "waiting", l = "";
  if (e.outcome === "pass" || e.outcome === "fail")
    o = e.outcome, l = [Vs(e.startedAt, e.endedAt), e.error].filter(Boolean).join(" -- ");
  else if (e.abandoned)
    l = "never executed";
  else if (!e.started)
    l = "constructed, not started";
  else if (t.status !== "running")
    o = "stalled", l = t.status === "interrupted" ? "process ended without recording an outcome; no cleanup recorded" : `run ended (${t.status}) without an outcome for this phase`;
  else {
    const a = r.evaluate(
      {
        started: e.started,
        terminal: ni(e),
        lastProgressAt: e.lastProgressAt,
        waitDeadlineAt: e.waitDeadlineAt,
        waitReason: e.waitReason
      },
      s,
      n
    );
    o = a ? "stalled" : e.waitDeadlineAt !== null ? "waiting" : "running", l = [
      Vs(e.startedAt, s),
      (a == null ? void 0 : a.reason) ?? e.waitReason
    ].filter(Boolean).join(" -- ");
  }
  return {
    instanceId: e.instanceId,
    name: e.name,
    attempt: e.attempt,
    status: o,
    statusLabel: oi[o],
    detail: l,
    purpose: e.purpose,
    selected: i
  };
}
const sa = {
  running: "running",
  success: "pass",
  fail: "fail",
  interrupted: "stalled"
};
function gs(e) {
  return !!e.failure || e.status === "fail";
}
function li(e) {
  return gs(e) && !Object.values(e.phases).some((t) => t.outcome === "fail");
}
function na(e, t) {
  const s = gs(e) ? "fail" : sa[e.status] ?? "waiting", n = Date.parse(e.startedAt) || 0, r = e.endedAt && Date.parse(e.endedAt) || t;
  return {
    instanceId: Us,
    kind: "runner",
    name: e.adwName,
    attempt: null,
    status: s,
    statusLabel: li(e) ? "Run failed" : oi[s],
    detail: Vs(n, r),
    purpose: `ADW run ${e.runId}: starts each phase and receives its outcome`,
    selected: !1
  };
}
function ra(e, t) {
  if (!e || !t) return "";
  const s = Math.max(0, t - e);
  return s >= 1e4 ? `+${(s / 1e3).toFixed(1)} s` : `+${s} ms`;
}
function ia(e, t, s, n, r) {
  var p;
  if (!e) return { runId: "", columns: [], rows: [] };
  const i = e.visible.map((g) => e.phases[g]).filter(Boolean).map((g) => ({
    ...ta(
      g,
      e,
      t,
      s,
      n,
      g.instanceId === r
    ),
    kind: "phase"
  }));
  if (i.length === 0 && !gs(e))
    return { runId: e.runId, columns: [], rows: [] };
  const o = [na(e, t), ...i], l = new Map(
    o.map((g, w) => [g.instanceId, w])
  ), a = Date.parse(e.startedAt) || (((p = e.arrows[0]) == null ? void 0 : p.at) ?? 0), u = e.arrows.filter((g) => l.has(g.from) && l.has(g.to)).sort((g, w) => g.cursor - w.cursor).map((g) => ({
    id: g.id,
    from: l.get(g.from),
    to: l.get(g.to),
    text: g.text,
    dashed: g.dashed,
    failed: g.failed,
    kind: g.kind,
    elapsed: ra(a, g.at)
  }));
  for (const g of o) {
    if (g.kind === "runner") {
      g.activeFrom = u.length ? 0 : null, g.activeTo = e.status === "running" ? null : u.length - 1;
      continue;
    }
    const w = l.get(g.instanceId), E = u.findIndex((L) => L.to === w || L.from === w), I = u.findIndex(
      (L) => L.kind === "phase_end" && L.from === w
    ), U = e.phases[g.instanceId];
    g.activeFrom = U != null && U.started && E >= 0 ? E : null, g.activeTo = I >= 0 ? I : null;
  }
  return { runId: e.runId, columns: o, rows: u };
}
function oa(e) {
  const t = e.replace(/\.py$/, "").replace(/^adw_/, "").replace(/^(interface|op)_/, "").replace(/_/g, " ").trim();
  return t ? t[0].toUpperCase() + t.slice(1) : "An ADW";
}
function la(e) {
  if (!e) return "No ADW has run yet -- the next one started will show here";
  const t = oa(e.adwName), s = e.visible.map((f) => e.phases[f]).filter(Boolean), n = s.length, i = s.filter((f) => f.started && !ni(f)).at(-1), o = s.find((f) => f.outcome === "fail"), l = (f) => `step ${s.indexOf(f) + 1} of ${n}, ${f.name.replace(/_/g, " ")}`, a = (f) => `${f} step${f === 1 ? "" : "s"}`;
  switch (gs(e) ? "fail" : e.status) {
    case "running":
      return i ? `Running now: ${t} -- ${l(i)}` : n === 0 ? `Running now: ${t} -- starting up` : `Running now: ${t} -- between steps, ${s.filter((f) => f.outcome).length} of ${n} done`;
    case "success":
      return `Finished: ${t} -- all ${a(n)} passed`;
    case "fail":
      return o ? `Failed: ${t} -- stopped at ${l(o)}` : `Failed: ${t} -- after ${a(n)}`;
    case "interrupted":
      return i ? `Stopped: ${t} -- its process ended during ${l(i)}` : `Stopped: ${t} -- its process ended without finishing`;
    default:
      return `${t} -- ${a(n)}`;
  }
}
function aa(e, t, s, n) {
  var l;
  const r = s.mode === "phase" ? (l = n.runs[s.runId]) == null ? void 0 : l.phases[s.instanceId] : void 0, i = e && s.mode === "all" && li(e) ? e.failure ?? e.recordedError ?? {
    detail: "",
    recorded_at: e.endedAt,
    agent: ""
  } : void 0;
  return {
    failureDetail: e && (r == null ? void 0 : r.outcome) === "fail" ? [
      r.errorAt || (r.endedAt ? new Date(r.endedAt).toISOString() : ""),
      e.runId,
      e.adwName,
      r.name,
      r.error || "No step error detail was recorded."
    ].filter(Boolean).join(" · ") : e && i ? [
      i.recorded_at || e.endedAt,
      e.runId,
      e.adwName,
      i.agent,
      i.detail || "No run failure reason was recorded."
    ].filter(Boolean).join(" · ") : "",
    headline: la(e),
    modeLabel: ea[t],
    filterLabel: s.mode === "all" ? "All events" : `Run ${s.runId} -- phase ${(r == null ? void 0 : r.name) ?? s.instanceId} (${s.instanceId}${r != null && r.attempt ? `, attempt ${r.attempt}` : ""})`,
    clearLabel: e ? `Clear displayed logs for ${e.runId}` : "Clear displayed logs",
    clearDisabledReason: e ? "" : "No ADW run is selected, so there is nothing run-scoped to clear."
  };
}
class ca {
  constructor(t) {
    N(this, "state", Nl());
    N(this, "selected", { runId: null, pinReleased: !1 });
    N(this, "filter", { mode: "all" });
    N(this, "connection", { status: "connecting" });
    N(this, "timeoutSeconds", 120);
    N(this, "lastDelayMs", null);
    N(this, "renderError", "");
    N(this, "dadsComputerOnly", !1);
    N(this, "supervisorEvents", []);
    N(this, "supervisorGaps", []);
    N(this, "supervisorError", "");
    N(this, "supervisorMachine", "");
    N(this, "supervisorAgent", "");
    N(this, "supervisorCorrelate", !1);
    N(this, "unsubscribeSupervisor", null);
    N(this, "tick", null);
    N(this, "unsubscribe", null);
    N(this, "listeners", /* @__PURE__ */ new Set());
    this.deps = t;
  }
  start() {
    var s, n;
    this.unsubscribe = this.deps.source.subscribe({
      onPage: (r) => this.onPage(r),
      onConnection: (r) => {
        this.connection = r, this.publish();
      }
    }), this.deps.source.start(), this.unsubscribeSupervisor = ((s = this.deps.supervisor) == null ? void 0 : s.subscribe({
      onPage: (r) => this.onSupervisorPage(r),
      onConnection: (r) => {
        this.supervisorError = r.status === "disconnected" || r.status === "degraded" ? r.reason : "", this.publish();
      }
    })) ?? null, (n = this.deps.supervisor) == null || n.start();
    const t = () => {
      this.publish(), this.tick = this.deps.timer.set(t, this.deps.tickMs ?? 1e3);
    };
    this.tick = this.deps.timer.set(t, this.deps.tickMs ?? 1e3);
  }
  /** The view came into sight: catch up now rather than on the slow cadence. */
  wake() {
    var t;
    this.deps.source.wake(), (t = this.deps.supervisor) == null || t.wake();
  }
  dispose() {
    var t, s, n;
    this.deps.source.stop(), (t = this.unsubscribe) == null || t.call(this), (s = this.deps.supervisor) == null || s.stop(), (n = this.unsubscribeSupervisor) == null || n.call(this), this.deps.timer.clear(this.tick), this.deps.legacy.setVisible(!0), this.listeners.clear();
  }
  subscribe(t) {
    return this.listeners.add(t), t(this.view()), () => {
      this.listeners.delete(t);
    };
  }
  selectPhase(t) {
    this.selected.runId && (this.filter = { mode: "phase", runId: this.selected.runId, instanceId: t }, this.publish());
  }
  allEvents() {
    this.filter = { mode: "all" }, this.publish();
  }
  followLive() {
    this.filter = { mode: "all" }, this.follow(this.deps.selection.followLive(this.selected, this.runs())), this.publish();
  }
  toggleDadsComputerOnly() {
    this.dadsComputerOnly = !this.dadsComputerOnly;
    const t = this.selected.runId ? this.state.runs[this.selected.runId] : void 0;
    this.dadsComputerOnly && t && !Es(t) && (this.selected = { runId: null, pinReleased: !1 }, this.filter = { mode: "all" }), this.follow(this.deps.selection.select(this.selected, this.runs())), this.publish();
  }
  /** Point the supervisor pane at another machine. Never touches the run's own events. */
  selectSupervisorMachine(t) {
    var s;
    t !== this.supervisorMachine && (this.supervisorMachine = t, this.supervisorEvents = [], this.supervisorGaps = [], this.supervisorAgent = "", (s = this.deps.supervisor) == null || s.setMachine(t), this.publish());
  }
  selectSupervisorAgent(t) {
    this.supervisorAgent = t, this.publish();
  }
  /** Show only the records that carry the selected run's id. Off by default. */
  toggleSupervisorCorrelation() {
    this.supervisorCorrelate = !this.supervisorCorrelate, this.publish();
  }
  /** Clears the run's terminal view only; supervisor and audit records are never removed. */
  clearSelectedRun() {
    this.selected.runId && (Fl(this.state, this.selected.runId, this.deps.cleared), this.publish());
  }
  reportRenderError(t) {
    this.renderError = t, this.publish();
  }
  runs() {
    return Object.values(this.state.runs).filter((t) => !this.dadsComputerOnly || Es(t)).map((t) => ({
      runId: t.runId,
      status: t.status,
      startedAt: t.startedAt
    }));
  }
  onSupervisorPage(t) {
    var s, n;
    (n = (s = this.deps.clock).align) == null || n.call(s, t.server_now), this.supervisorEvents = Ql(t), this.supervisorGaps = t.gaps, this.publish();
  }
  supervisorView(t) {
    const s = this.supervisorCorrelate && t !== null, n = Xl(this.supervisorEvents, {
      agent: this.supervisorAgent,
      runId: s ? t : null
    });
    return {
      available: this.deps.supervisor !== void 0,
      machine: this.supervisorMachine,
      machines: this.deps.machines ?? [""],
      agents: ql(this.supervisorEvents),
      agent: this.supervisorAgent,
      correlate: this.supervisorCorrelate,
      correlateLabel: t ? `Only records for run ${t}` : "Only records for the selected run (no run selected)",
      lines: n,
      total: this.supervisorEvents.length,
      gaps: this.supervisorGaps,
      error: this.supervisorError,
      awake: Zl(this.supervisorEvents)
    };
  }
  follow(t) {
    t.runId !== this.selected.runId && (this.filter = { mode: "all" }), this.selected = t;
  }
  onPage(t) {
    var n, r;
    (r = (n = this.deps.clock).align) == null || r.call(n, t.server_now), this.timeoutSeconds = t.stall_timeout_seconds;
    const s = this.state;
    if (this.state = Jl(this.state, t), !t.bootstrap && this.state !== s && t.events.length > 0) {
      const i = Date.parse(
        t.events[t.events.length - 1].recorded_at
      );
      Number.isNaN(i) || (this.lastDelayMs = Math.max(0, this.deps.clock.now() - i));
    }
    this.filter.mode !== "phase" && this.follow(this.deps.selection.select(this.selected, this.runs())), this.publish();
  }
  view() {
    const t = this.selected.runId ? this.state.runs[this.selected.runId] : void 0, s = this.deps.selection.mode(this.selected, this.runs()), n = this.filter.mode === "phase" && this.filter.runId === (t == null ? void 0 : t.runId) ? this.filter.instanceId : null, r = this.deps.renderer.render(
      ia(
        t,
        this.deps.clock.now(),
        this.timeoutSeconds * 1e3,
        this.deps.stall,
        n
      )
    ), i = Object.values(this.state.runs), o = this.dadsComputerOnly ? i.filter(Es) : i;
    return {
      runId: (t == null ? void 0 : t.runId) ?? null,
      adwName: (t == null ? void 0 : t.adwName) ?? "",
      runStatus: t != null && t.failure ? "fail" : (t == null ? void 0 : t.status) ?? null,
      mode: s,
      diagram: r.model,
      lines: Pl(this.state, this.filter, this.deps.cleared),
      phaseSelected: this.filter.mode === "phase",
      connection: this.connection,
      renderError: r.error || this.renderError,
      stallTimeoutSeconds: this.timeoutSeconds,
      lastDelayMs: this.lastDelayMs,
      dadsComputerOnly: this.dadsComputerOnly,
      dadsComputerFilterAvailable: i.some(kl),
      dadsComputerVisibleRuns: o.length,
      supervisor: this.supervisorView((t == null ? void 0 : t.runId) ?? null),
      ...aa(t, s, this.filter, this.state)
    };
  }
  publish() {
    this.deps.legacy.setVisible(this.filter.mode === "all");
    const t = this.view();
    for (const s of this.listeners) s(t);
  }
}
function ua(e, t) {
  return e.startedAt.localeCompare(t.startedAt) || e.runId.localeCompare(t.runId);
}
class fa {
  select(t, s) {
    const n = [...s].sort(ua).at(-1);
    return n ? n.runId === t.runId ? t : { runId: n.runId, pinReleased: !1 } : { runId: null, pinReleased: !1 };
  }
  followLive(t, s) {
    return this.select(t, s);
  }
  mode(t, s) {
    const n = s.find((r) => r.runId === t.runId);
    return n ? n.status === "running" ? "live" : "completed" : "idle";
  }
}
function Ts(e) {
  return `${Math.max(0, Math.round(e / 1e3))}s`;
}
class da {
  evaluate(t, s, n) {
    if (!t.started || t.terminal) return null;
    if (t.waitDeadlineAt !== null) {
      const i = s - t.waitDeadlineAt;
      return i > 0 ? {
        reason: `wait deadline passed ${Ts(i)} ago: ${t.waitReason}`
      } : null;
    }
    const r = s - t.lastProgressAt;
    return r > n ? {
      reason: `no progress for ${Ts(r)} (timeout ${Ts(n)})`
    } : null;
  }
}
class qn {
  async getJSON(t) {
    const s = await fetch(t, { cache: "no-store" });
    if (!s.ok) throw new Error(`HTTP ${s.status} from ${t}`);
    return s.json();
  }
}
class ha {
  set(t, s) {
    return window.setTimeout(t, s);
  }
  clear(t) {
    window.clearTimeout(t);
  }
}
class pa {
  constructor() {
    N(this, "offset", 0);
  }
  align(t) {
    const s = Date.parse(t);
    Number.isNaN(s) || (this.offset = s - Date.now());
  }
  now() {
    return Date.now() + this.offset;
  }
}
class ga {
  constructor(t = "adwDebugger.clearedThrough.v1") {
    N(this, "marks", {});
    this.key = t;
    try {
      this.marks = JSON.parse(localStorage.getItem(this.key) ?? "{}") ?? {};
    } catch {
      this.marks = {};
    }
  }
  get(t) {
    return this.marks[t] ?? 0;
  }
  set(t, s) {
    this.marks[t] = s;
    try {
      localStorage.setItem(this.key, JSON.stringify(this.marks));
    } catch {
    }
  }
}
class ma {
  constructor(t) {
    this.node = t;
  }
  setVisible(t) {
    this.node && (this.node.style.display = t ? "" : "none");
  }
}
class ba {
  constructor(t, s, n) {
    N(this, "listeners", /* @__PURE__ */ new Set());
    N(this, "cursor", null);
    N(this, "handle", null);
    N(this, "running", !1);
    N(this, "inflight", !1);
    N(this, "wokenMeanwhile", !1);
    N(this, "failures", 0);
    this.http = t, this.timer = s, this.options = n;
  }
  subscribe(t) {
    return this.listeners.add(t), () => {
      this.listeners.delete(t);
    };
  }
  start() {
    this.running || (this.running = !0, this.emit({ status: "connecting" }), this.poll());
  }
  stop() {
    this.running = !1, this.timer.clear(this.handle), this.handle = null;
  }
  wake() {
    if (this.running) {
      if (this.inflight) {
        this.wokenMeanwhile = !0;
        return;
      }
      this.timer.clear(this.handle), this.poll();
    }
  }
  emit(t) {
    for (const s of this.listeners) s.onConnection(t);
  }
  schedule() {
    var s, n;
    if (!this.running) return;
    const t = this.failures > 0 ? Math.min(
      this.options.retryStepMs * this.failures,
      this.options.retryMaxMs
    ) : this.wokenMeanwhile ? 0 : (n = (s = this.options).isPushed) != null && n.call(s) ? this.options.pushedMs ?? this.options.idleMs : this.options.isActive() ? this.options.activeMs : this.options.idleMs;
    this.wokenMeanwhile = !1, this.handle = this.timer.set(() => void this.poll(), t);
  }
  async poll() {
    if (!(this.inflight || !this.running)) {
      this.inflight = !0;
      try {
        const t = this.cursor === null ? this.options.url : `${this.options.url}${this.options.url.includes("?") ? "&" : "?"}after=${this.cursor}`, s = await this.http.getJSON(t);
        if (!this.running) return;
        if (this.failures = 0, s.ok) {
          this.cursor = Math.max(this.cursor ?? 0, s.cursor), this.emit({ status: "connected" });
          for (const n of this.listeners) n.onPage(s);
        } else
          this.emit({
            status: "degraded",
            reason: s.error || "the feed could not read the trace database"
          });
      } catch (t) {
        this.failures += 1, this.emit({
          status: "disconnected",
          attempts: this.failures,
          reason: t instanceof Error ? t.message : String(t)
        });
      } finally {
        this.inflight = !1, this.schedule();
      }
    }
  }
}
class _a {
  constructor() {
    N(this, "lastGood", { runId: "", columns: [], rows: [] });
  }
  render(t) {
    try {
      const s = /* @__PURE__ */ new Set();
      for (const n of t.columns) {
        if (!n.instanceId || s.has(n.instanceId))
          throw new Error(
            `duplicate or empty phase instance id "${n.instanceId}"`
          );
        s.add(n.instanceId);
      }
      for (const n of t.rows)
        if (!t.columns[n.from] || !t.columns[n.to])
          throw new Error(
            `arrow ${n.id} points at a column that is not on screen`
          );
      return this.lastGood = t, { model: t, error: "" };
    } catch (s) {
      return {
        model: this.lastGood,
        error: s instanceof Error ? s.message : String(s)
      };
    }
  }
}
class va {
  constructor(t, s, n) {
    N(this, "listeners", /* @__PURE__ */ new Set());
    N(this, "machine", "");
    N(this, "handle", null);
    N(this, "running", !1);
    N(this, "inflight", !1);
    N(this, "movedMeanwhile", !1);
    N(this, "failures", 0);
    N(this, "generation", 0);
    this.http = t, this.timer = s, this.options = n;
  }
  subscribe(t) {
    return this.listeners.add(t), () => {
      this.listeners.delete(t);
    };
  }
  start() {
    this.running || (this.running = !0, this.emit({ status: "connecting" }), this.poll());
  }
  stop() {
    this.running = !1, this.timer.clear(this.handle), this.handle = null;
  }
  wake() {
    !this.running || this.inflight || (this.timer.clear(this.handle), this.poll());
  }
  /** This machine's own records changed; another machine's are still read on the timer. */
  pushed() {
    this.machine !== "" || !this.options.isActive() || (this.movedMeanwhile = this.inflight, this.wake());
  }
  setMachine(t) {
    t !== this.machine && (this.machine = t, this.generation += 1, this.failures = 0, this.emit({ status: "connecting" }), this.running && (this.timer.clear(this.handle), this.inflight = !1, this.poll()));
  }
  emit(t) {
    for (const s of this.listeners) s.onConnection(t);
  }
  schedule() {
    var s, n;
    if (!this.running) return;
    const t = this.failures > 0 ? Math.min(
      this.options.retryStepMs * this.failures,
      this.options.retryMaxMs
    ) : this.movedMeanwhile ? 0 : this.machine === "" && ((n = (s = this.options).isPushed) != null && n.call(s)) ? this.options.pushedMs ?? this.options.idleMs : this.options.isActive() ? this.options.activeMs : this.options.idleMs;
    this.movedMeanwhile = !1, this.handle = this.timer.set(() => void this.poll(), t);
  }
  urlFor() {
    return this.machine ? `${this.options.url}${this.options.url.includes("?") ? "&" : "?"}machine=${encodeURIComponent(this.machine)}` : this.options.url;
  }
  async poll() {
    if (this.inflight || !this.running) return;
    this.inflight = !0;
    const t = this.generation;
    try {
      const s = await this.http.getJSON(this.urlFor());
      if (!this.running || t !== this.generation) return;
      if (this.failures = 0, s.ok) {
        this.emit({ status: "connected" });
        for (const n of this.listeners) n.onPage(s);
      } else
        this.emit({
          status: "degraded",
          reason: s.error || "the supervisor records could not be read"
        });
    } catch (s) {
      if (t !== this.generation) return;
      this.failures += 1, this.emit({
        status: "disconnected",
        attempts: this.failures,
        reason: s instanceof Error ? s.message : String(s)
      });
    } finally {
      t === this.generation && (this.inflight = !1, this.schedule());
    }
  }
}
const wa = { class: "adwdbg-log" }, ya = { class: "adwdbg-log-head" }, Sa = { class: "adwdbg-log-label" }, xa = {
  key: 0,
  class: "adwdbg-log-line adwdbg-failure-detail"
}, Aa = {
  key: 0,
  class: "adwdbg-log-empty"
}, Ia = ["data-kind", "data-run"], Ca = /* @__PURE__ */ Fe({
  __name: "LogPane",
  props: {
    lines: {},
    label: {},
    tall: { type: Boolean },
    failureDetail: {}
  },
  setup(e) {
    const t = e, s = Ve(null), n = Ve(!0);
    function r() {
      const i = s.value;
      i && (n.value = i.scrollHeight - i.scrollTop - i.clientHeight <= 8);
    }
    return Tt(() => t.lines.length, async () => {
      n.value && (await rn(), s.value && (s.value.scrollTop = s.value.scrollHeight));
    }, { immediate: !0 }), (i, o) => ($(), R("div", wa, [
      C("div", ya, [
        C("span", Sa, O(i.label), 1),
        C("span", null, O(i.lines.length) + " line" + O(i.lines.length === 1 ? "" : "s") + O(n.value ? "" : " · paused (scroll to bottom to follow)"), 1)
      ]),
      i.failureDetail ? ($(), R("div", xa, O(i.failureDetail), 1)) : te("", !0),
      C("div", {
        ref_key: "host",
        ref: s,
        class: ze(["adwdbg-log-lines", { "adwdbg-log-tall": i.tall }]),
        role: "log",
        onScroll: r
      }, [
        i.lines.length === 0 ? ($(), R("div", Aa, "No ADW events to show.")) : te("", !0),
        ($(!0), R(q, null, _e(i.lines, (l) => ($(), R("div", {
          key: l.eventId,
          class: "adwdbg-log-line",
          "data-kind": l.kind,
          "data-run": l.runId
        }, O(l.text), 9, Ia))), 128))
      ], 34)
    ]));
  }
}), At = 78, $a = 170, Nt = 40, dn = 22, Os = 11;
function Ks(e, t) {
  return (e + 0.5) / Math.max(1, t) * 100;
}
function Ma(e) {
  return 100 / Math.max(1, e);
}
function is(e) {
  return dn + e * Nt + Nt * 0.62;
}
function ai(e) {
  return dn * 2 + Math.max(1, e) * Nt;
}
function Ea(e, t, s) {
  const n = is(e) - Os, r = t === null ? ai(s) - dn / 2 : is(Math.max(e, t)) + Os;
  return { top: n, height: Math.max(Os * 2, r - n) };
}
function Ta(e, t) {
  return e === t ? "self" : e < t ? "right" : "left";
}
const Oa = ["data-status"], Ra = /* @__PURE__ */ Fe({
  __name: "ActivationBar",
  props: {
    from: {},
    to: {},
    rows: {},
    status: {}
  },
  setup(e) {
    const t = e, s = it(() => Ea(t.from, t.to, t.rows));
    return (n, r) => ($(), R("span", {
      class: ze(["sd-bar", { "sd-bar-open": n.to === null }]),
      "data-status": n.status,
      style: ge({ top: `${s.value.top}px`, height: `${s.value.height}px` })
    }, null, 14, Oa));
  }
}), Da = ["data-lifeline"], ka = /* @__PURE__ */ Fe({
  __name: "Lifeline",
  props: {
    column: {},
    centre: {},
    rows: {}
  },
  setup(e) {
    return (t, s) => ($(), R("div", {
      class: "sd-lifeline-track",
      "data-lifeline": t.column.instanceId,
      style: ge({ left: `${t.centre}%` })
    }, [
      s[0] || (s[0] = C("span", { class: "sd-lifeline" }, null, -1)),
      t.column.activeFrom !== null && t.column.activeFrom !== void 0 ? ($(), Ke(Ra, {
        key: 0,
        from: t.column.activeFrom,
        to: t.column.activeTo ?? null,
        rows: t.rows,
        status: t.column.status
      }, null, 8, ["from", "to", "rows", "status"])) : te("", !0)
    ], 12, Da));
  }
}), Pa = ["data-kind", "data-status", "data-row"], Fa = ["title"], Na = {
  key: 1,
  class: "sd-label-text"
}, La = /* @__PURE__ */ Fe({
  __name: "MessageArrow",
  props: {
    row: {},
    index: {},
    count: {}
  },
  emits: ["select"],
  setup(e, { emit: t }) {
    const s = e, n = t, r = it(() => Ta(s.row.from, s.row.to)), i = it(() => {
      const o = `${is(s.index) - Nt * 0.62}px`, l = `${Nt}px`, a = Ks(s.row.from, s.count);
      if (r.value === "self") {
        const u = s.row.from === s.count - 1 ? 0.46 : 0.92;
        return { top: o, height: l, left: `${a}%`, width: `${Ma(s.count) * u}%` };
      }
      const f = Ks(s.row.to, s.count);
      return { top: o, height: l, left: `${Math.min(a, f)}%`, width: `${Math.abs(f - a)}%` };
    });
    return (o, l) => ($(), R("div", {
      class: ze(["sd-message", [`sd-${r.value}`, { "sd-dashed": o.row.dashed }]]),
      "data-kind": o.row.kind,
      "data-status": o.row.failed ? "fail" : void 0,
      "data-row": o.index,
      style: ge(i.value)
    }, [
      C("div", {
        class: "sd-label",
        title: o.row.text
      }, [
        o.row.failed ? ($(), R("button", {
          key: 0,
          class: "sd-label-text sd-failed-arrow",
          type: "button",
          onClick: l[0] || (l[0] = (a) => n("select"))
        }, O(o.row.text), 1)) : ($(), R("span", Na, O(o.row.text), 1))
      ], 8, Fa),
      C("div", {
        class: "sd-line",
        "aria-hidden": "true",
        onClick: l[1] || (l[1] = (a) => o.row.failed && n("select"))
      }, l[2] || (l[2] = [
        C("span", { class: "sd-head" }, null, -1)
      ]))
    ], 14, Pa));
  }
}), Ha = ["data-status", "data-instance", "data-edge", "data-participant", "title", "aria-pressed"], ja = { class: "sd-name" }, Ba = { class: "sd-status" }, zn = /* @__PURE__ */ Fe({
  __name: "ParticipantBox",
  props: {
    column: {},
    edge: {}
  },
  emits: ["select"],
  setup(e, { emit: t }) {
    const s = e, n = t;
    function r() {
      return [s.column.purpose, s.column.detail, s.column.instanceId].filter(Boolean).join(`
`);
    }
    return (i, o) => ($(), R("button", {
      type: "button",
      class: ze(["sd-box", { "sd-selected": i.column.selected, "sd-runner": i.column.kind === "runner" }]),
      "data-status": i.column.status,
      "data-instance": i.column.instanceId,
      "data-edge": i.edge,
      "data-participant": i.column.kind ?? "phase",
      title: r(),
      "aria-pressed": i.column.selected,
      onClick: o[0] || (o[0] = (l) => n("select", i.column))
    }, [
      C("span", ja, [
        ve(O(i.column.name), 1),
        i.column.attempt && i.column.attempt > 1 ? ($(), R(q, { key: 0 }, [
          ve(" · attempt " + O(i.column.attempt), 1)
        ], 64)) : te("", !0)
      ]),
      C("span", Ba, [
        ve(O(i.column.statusLabel), 1),
        i.column.detail ? ($(), R(q, { key: 0 }, [
          ve(" · " + O(i.column.detail), 1)
        ], 64)) : te("", !0)
      ])
    ], 10, Ha));
  }
}), Wa = /* @__PURE__ */ Fe({
  __name: "TimeAxis",
  props: {
    rows: {}
  },
  setup(e) {
    return (t, s) => ($(), R("div", {
      class: "sd-axis",
      style: ge({ width: `${We(At)}px` }),
      "aria-hidden": "true"
    }, [
      ($(!0), R(q, null, _e(t.rows, (n, r) => ($(), R("span", {
        key: n.id,
        class: "sd-tick",
        style: ge({ top: `${We(is)(r)}px` })
      }, O(n.elapsed), 5))), 128))
    ], 4));
  }
}), Ua = { class: "sd" }, Va = { class: "sd-tools" }, Ka = { class: "sd-zoom-value" }, Ga = { class: "sd-hint" }, Ja = { class: "sd-frozen" }, qa = /* @__PURE__ */ Fe({
  __name: "SequenceDiagram",
  props: {
    model: {},
    hint: { default: "Click a phase box to filter the events below; click the ADW box for all events." }
  },
  emits: ["phase-click", "runner-click"],
  setup(e, { emit: t }) {
    const s = e, n = t, r = Ve(1), i = Ve(null), o = Ve(null), l = Ve(!1);
    let a = null;
    Tr(() => {
      typeof IntersectionObserver > "u" || !i.value || !o.value || (a = new IntersectionObserver(([w]) => {
        l.value = w.isIntersecting;
      }, { root: i.value }), a.observe(o.value));
    }), an(() => a == null ? void 0 : a.disconnect());
    const f = it(() => Math.max(1, s.model.columns.length)), u = it(() => s.model.rows.length), p = it(() => `${At + f.value * $a}px`);
    function g(w) {
      w.kind === "runner" ? n("runner-click") : n("phase-click", w.instanceId);
    }
    return (w, E) => ($(), R("div", Ua, [
      C("div", Va, [
        C("button", {
          type: "button",
          class: "sd-zoom",
          "aria-label": "Zoom out",
          onClick: E[0] || (E[0] = (I) => r.value = Math.max(0.4, r.value - 0.1))
        }, "-"),
        C("span", Ka, O(Math.round(r.value * 100)) + "%", 1),
        C("button", {
          type: "button",
          class: "sd-zoom",
          "aria-label": "Zoom in",
          onClick: E[1] || (E[1] = (I) => r.value = Math.min(2, r.value + 0.1))
        }, "+"),
        C("button", {
          type: "button",
          class: "sd-zoom",
          onClick: E[2] || (E[2] = (I) => r.value = 1)
        }, "Reset"),
        C("span", Ga, O(w.hint), 1)
      ]),
      C("div", {
        ref_key: "scroller",
        ref: i,
        class: "sd-scroll"
      }, [
        C("div", {
          class: "sd-canvas",
          style: ge({ zoom: r.value, minWidth: p.value })
        }, [
          C("div", Ja, [
            C("div", {
              class: ze(["sd-titles sd-titles-top", { "sd-pinned": !l.value }]),
              style: ge({ paddingLeft: `${We(At)}px` })
            }, [
              ($(!0), R(q, null, _e(w.model.columns, (I) => ($(), Ke(zn, {
                key: I.instanceId,
                column: I,
                edge: "top",
                onSelect: g
              }, null, 8, ["column"]))), 128))
            ], 6),
            C("div", {
              class: "sd-body",
              style: ge({ height: `${We(ai)(u.value)}px` })
            }, [
              ye(Wa, {
                rows: w.model.rows
              }, null, 8, ["rows"]),
              C("div", {
                class: "sd-plot",
                style: ge({ left: `${We(At)}px` })
              }, [
                ($(!0), R(q, null, _e(w.model.columns, (I, U) => ($(), Ke(ka, {
                  key: I.instanceId,
                  column: I,
                  centre: We(Ks)(U, f.value),
                  rows: u.value
                }, null, 8, ["column", "centre", "rows"]))), 128)),
                ($(!0), R(q, null, _e(w.model.rows, (I, U) => ($(), Ke(La, {
                  key: I.id,
                  row: I,
                  index: U,
                  count: f.value,
                  onSelect: (L) => g(w.model.columns[I.from])
                }, null, 8, ["row", "index", "count", "onSelect"]))), 128))
              ], 4)
            ], 4)
          ]),
          C("div", {
            ref_key: "bottomRow",
            ref: o,
            class: "sd-titles sd-titles-bottom",
            style: ge({ marginLeft: `${We(At)}px` })
          }, [
            ($(!0), R(q, null, _e(w.model.columns, (I) => ($(), Ke(zn, {
              key: I.instanceId,
              column: I,
              edge: "bottom",
              onSelect: g
            }, null, 8, ["column"]))), 128))
          ], 4)
        ], 4)
      ], 512)
    ]));
  }
}), za = {
  class: "adwsup",
  "aria-label": "Supervisor activity",
  "data-field": "supervisor"
}, Ya = { class: "adwsup-bar" }, Xa = { class: "adwdbg-note" }, Za = ["value"], Qa = ["value"], ec = { class: "adwdbg-note" }, tc = ["value"], sc = ["value"], nc = ["aria-pressed"], rc = ["data-supervisor-state"], ic = { class: "adwdbg-note" }, oc = {
  key: 0,
  class: "adwdbg-warn",
  "data-warning": "supervisor",
  role: "status"
}, lc = { class: "adwdbg-log" }, ac = {
  key: 0,
  class: "adwsup-empty",
  "data-field": "supervisor-empty"
}, cc = ["data-kind", "data-state"], uc = { class: "adwsup-at" }, fc = { class: "adwsup-who" }, dc = { class: "adwsup-kind" }, hc = { class: "adwsup-text" }, pc = {
  key: 0,
  class: "adwsup-ids"
}, gc = /* @__PURE__ */ Fe({
  __name: "SupervisorPane",
  props: {
    supervisor: {}
  },
  emits: ["machine", "agent", "correlate"],
  setup(e, { emit: t }) {
    const s = e, n = t, r = Ve(null), i = Ve(!0);
    function o() {
      const a = r.value;
      a && (i.value = a.scrollHeight - a.scrollTop - a.clientHeight <= 8);
    }
    Tt(() => s.supervisor.lines, async () => {
      i.value && (await rn(), r.value && (r.value.scrollTop = r.value.scrollHeight));
    }, { immediate: !0 });
    function l(a, f) {
      const u = a.target.value;
      n(f === "machine" ? "machine" : "agent", u);
    }
    return (a, f) => ($(), R("section", za, [
      C("div", Ya, [
        f[6] || (f[6] = C("strong", null, "Supervisors", -1)),
        C("label", Xa, [
          f[3] || (f[3] = ve("Machine ")),
          C("select", {
            "data-field": "supervisor-machine",
            value: a.supervisor.machine,
            onChange: f[0] || (f[0] = (u) => l(u, "machine"))
          }, [
            ($(!0), R(q, null, _e(a.supervisor.machines, (u) => ($(), R("option", {
              key: u,
              value: u
            }, O(u === "DAD" ? "Dad's computer" : u || "This machine"), 9, Qa))), 128))
          ], 40, Za)
        ]),
        C("label", ec, [
          f[5] || (f[5] = ve("Agent ")),
          C("select", {
            "data-field": "supervisor-agent",
            value: a.supervisor.agent,
            onChange: f[1] || (f[1] = (u) => l(u, "agent"))
          }, [
            f[4] || (f[4] = C("option", { value: "" }, "All agents", -1)),
            ($(!0), R(q, null, _e(a.supervisor.agents, (u) => ($(), R("option", {
              key: u,
              value: u
            }, O(u), 9, sc))), 128))
          ], 40, tc)
        ]),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "supervisor-correlate",
          "aria-pressed": a.supervisor.correlate,
          onClick: f[2] || (f[2] = (u) => n("correlate"))
        }, O(a.supervisor.correlateLabel), 9, nc),
        a.supervisor.awake ? ($(), R("span", {
          key: 0,
          class: "adwdbg-chip",
          "data-field": "supervisor-state",
          "data-supervisor-state": a.supervisor.awake
        }, O(a.supervisor.awake), 9, rc)) : te("", !0),
        C("span", ic, O(a.supervisor.lines.length) + " of " + O(a.supervisor.total) + " records", 1)
      ]),
      a.supervisor.error ? ($(), R("p", oc, " Supervisor records could not be read: " + O(a.supervisor.error) + ". This is a connection problem, not a supervisor failure. ", 1)) : te("", !0),
      ($(!0), R(q, null, _e(a.supervisor.gaps, (u) => ($(), R("p", {
        key: u,
        class: "adwdbg-note",
        "data-field": "supervisor-gap"
      }, "Not shown: " + O(u), 1))), 128)),
      C("div", lc, [
        C("div", {
          ref_key: "host",
          ref: r,
          class: "adwdbg-log-lines adwsup-lines",
          role: "log",
          "aria-label": "Supervisor records",
          onScroll: o
        }, [
          a.supervisor.lines.length ? te("", !0) : ($(), R("p", ac, O(a.supervisor.total ? "No supervisor record matches this filter." : "No supervisor record has been read yet."), 1)),
          ($(!0), R(q, null, _e(a.supervisor.lines, (u) => ($(), R("div", {
            key: u.key,
            class: "adwsup-line",
            "data-kind": u.kind,
            "data-state": u.state
          }, [
            C("span", uc, O(u.at), 1),
            C("span", fc, O(u.machine) + "/" + O(u.agent), 1),
            C("span", dc, [
              ve(O(u.kind), 1),
              u.state ? ($(), R(q, { key: 0 }, [
                ve(" · " + O(u.state), 1)
              ], 64)) : te("", !0)
            ]),
            C("span", hc, O(u.text), 1),
            u.ids ? ($(), R("span", pc, O(u.ids), 1)) : te("", !0)
          ], 8, cc))), 128))
        ], 544)
      ])
    ]));
  }
}), mc = {
  key: 0,
  class: "adwdbg",
  "aria-label": "Live ADW sequence debugger"
}, bc = { class: "adwdbg-head" }, _c = ["title"], vc = {
  "data-field": "adw",
  class: "adwdbg-note"
}, wc = {
  "data-field": "run",
  class: "adwdbg-note"
}, yc = ["data-run-status"], Sc = ["data-mode"], xc = {
  class: "adwdbg-legend",
  "aria-label": "Status colours"
}, Ac = ["data-status"], Ic = {
  key: 0,
  class: "adwdbg-warn",
  "data-warning": "connection",
  role: "status"
}, Cc = {
  key: 1,
  class: "adwdbg-warn",
  "data-warning": "feed",
  role: "status"
}, $c = {
  key: 2,
  class: "adwdbg-warn",
  "data-warning": "render",
  role: "alert"
}, Mc = {
  key: 4,
  class: "adwdbg-idle",
  "data-field": "idle"
}, Ec = { class: "adwdbg-bar" }, Tc = ["aria-pressed"], Oc = {
  key: 0,
  class: "adwdbg-note"
}, Rc = {
  key: 1,
  class: "adwdbg-note"
}, Dc = ["disabled"], kc = ["disabled", "title"], Pc = {
  key: 2,
  class: "adwdbg-note"
}, Fc = {
  class: "adwdbg-note",
  "data-field": "timing"
}, Nc = /* @__PURE__ */ Fe({
  __name: "DebuggerPanel",
  props: {
    controller: {}
  },
  setup(e) {
    const t = e, s = Ji(null), n = t.controller.subscribe((i) => {
      s.value = i;
    });
    an(n), Rr((i) => (t.controller.reportRenderError(i instanceof Error ? i.message : String(i)), !1));
    const r = [
      ["waiting", "Waiting"],
      ["running", "Running"],
      ["stalled", "Stalled"],
      ["fail", "Fail"],
      ["pass", "Pass"]
    ];
    return (i, o) => s.value ? ($(), R("section", mc, [
      C("header", bc, [
        C("strong", {
          class: "adwdbg-title",
          "data-field": "headline",
          title: s.value.adwName || void 0,
          "aria-live": "polite"
        }, O(s.value.headline), 9, _c),
        s.value.runId ? ($(), R(q, { key: 0 }, [
          C("span", vc, O(s.value.adwName), 1),
          C("span", wc, "run " + O(s.value.runId), 1),
          C("span", {
            class: "adwdbg-chip",
            "data-run-status": s.value.runStatus,
            "data-field": "status"
          }, O(s.value.runStatus), 9, yc)
        ], 64)) : te("", !0),
        C("span", {
          class: "adwdbg-chip",
          "data-mode": s.value.mode,
          "data-field": "mode"
        }, O(s.value.modeLabel), 9, Sc),
        C("span", xc, [
          ($(), R(q, null, _e(r, ([l, a]) => C("span", {
            key: l,
            class: "adwdbg-key",
            "data-status": l
          }, O(a), 9, Ac)), 64)),
          o[9] || (o[9] = C("span", { class: "adwdbg-key adwdbg-key-selected" }, "Selected", -1))
        ])
      ]),
      s.value.connection.status === "disconnected" ? ($(), R("p", Ic, " Event feed disconnected (attempt " + O(s.value.connection.attempts) + "): " + O(s.value.connection.reason) + ". The diagram shows the last events received; this is a connection problem, not an ADW failure. ", 1)) : s.value.connection.status === "degraded" ? ($(), R("p", Cc, " The dashboard cannot read the ADW trace: " + O(s.value.connection.reason), 1)) : te("", !0),
      s.value.renderError ? ($(), R("p", $c, " Diagram could not be redrawn (" + O(s.value.renderError) + "). Showing the last good diagram; the terminal is unaffected. ", 1)) : te("", !0),
      s.value.diagram.columns.length ? ($(), Ke(qa, {
        key: 3,
        model: s.value.diagram,
        onPhaseClick: o[0] || (o[0] = (l) => t.controller.selectPhase(l)),
        onRunnerClick: o[1] || (o[1] = (l) => t.controller.allEvents())
      }, null, 8, ["model"])) : ($(), R("p", Mc, O(s.value.runId ? "This run has not started a step yet." : "No ADW run has been recorded yet."), 1)),
      C("div", Ec, [
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "follow-live",
          onClick: o[2] || (o[2] = (l) => t.controller.followLive())
        }, "Follow live"),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "dads-computer-only",
          "aria-pressed": s.value.dadsComputerOnly,
          onClick: o[3] || (o[3] = (l) => t.controller.toggleDadsComputerOnly())
        }, " Dad's Computer Only ", 8, Tc),
        s.value.dadsComputerOnly && !s.value.dadsComputerFilterAvailable ? ($(), R("span", Oc, " Execution host metadata is not available; no runs can be verified as Dad's computer. ")) : s.value.dadsComputerOnly && s.value.dadsComputerVisibleRuns === 0 ? ($(), R("span", Rc, " No verified Dad's computer runs. ")) : te("", !0),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "all-events",
          disabled: !s.value.phaseSelected,
          onClick: o[4] || (o[4] = (l) => t.controller.allEvents())
        }, "All events", 8, Dc),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "clear-run",
          disabled: !!s.value.clearDisabledReason,
          title: s.value.clearDisabledReason,
          onClick: o[5] || (o[5] = (l) => t.controller.clearSelectedRun())
        }, O(s.value.clearLabel), 9, kc),
        s.value.clearDisabledReason ? ($(), R("span", Pc, O(s.value.clearDisabledReason), 1)) : te("", !0),
        C("span", Fc, [
          ve(" stall timeout " + O(s.value.stallTimeoutSeconds) + "s", 1),
          s.value.lastDelayMs !== null ? ($(), R(q, { key: 0 }, [
            ve(" · last event shown " + O(s.value.lastDelayMs) + " ms after it was recorded", 1)
          ], 64)) : te("", !0)
        ])
      ]),
      ye(Ca, {
        lines: s.value.lines,
        label: `ADW events — ${s.value.filterLabel}`,
        "failure-detail": s.value.failureDetail,
        tall: s.value.phaseSelected
      }, null, 8, ["lines", "label", "failure-detail", "tall"]),
      s.value.supervisor.available ? ($(), Ke(gc, {
        key: 5,
        supervisor: s.value.supervisor,
        onMachine: o[6] || (o[6] = (l) => t.controller.selectSupervisorMachine(l)),
        onAgent: o[7] || (o[7] = (l) => t.controller.selectSupervisorAgent(l)),
        onCorrelate: o[8] || (o[8] = (l) => t.controller.toggleSupervisorCorrelation())
      }, null, 8, ["supervisor"])) : te("", !0)
    ])) : te("", !0);
  }
});
function Lc(e = document) {
  const t = e.getElementById("terminal"), s = e.getElementById("terminal-stream"), n = (t == null ? void 0 : t.querySelector(".terminal-toolbar")) ?? s;
  if (!t || !s || !n || e.getElementById("adw-debugger-root"))
    return null;
  const r = e.createElement("div");
  r.id = "adw-debugger-root", n.parentNode.insertBefore(r, n);
  const i = new ha(), o = Rl(window), l = new ba(new qn(), i, {
    url: "/api/adw-debugger/feed",
    activeMs: 500,
    idleMs: 5e3,
    retryStepMs: 1e3,
    retryMaxMs: 5e3,
    isActive: () => t.classList.contains("active") && e.visibilityState !== "hidden",
    isPushed: () => o.covers("adws"),
    pushedMs: 3e4
  }), a = () => t.classList.contains("active") && e.visibilityState !== "hidden", f = new va(new qn(), i, {
    url: "/api/live-activity",
    activeMs: 3e3,
    idleMs: 15e3,
    retryStepMs: 2e3,
    retryMaxMs: 15e3,
    isActive: a,
    isPushed: () => o.covers("supervisor"),
    pushedMs: 3e4
  }), u = new ca({
    source: l,
    selection: new fa(),
    stall: new da(),
    renderer: new _a(),
    cleared: new ga(),
    legacy: new ma(s),
    clock: new pa(),
    timer: i,
    supervisor: f,
    machines: ["", "SQMC", "BATI", "R46", "DAD"]
  }), p = $l(Nc, { controller: u });
  p.mount(r), u.start();
  const g = o.on("adws", () => l.wake()), w = o.on("supervisor", () => f.pushed()), E = () => u.wake(), I = new MutationObserver(E);
  return I.observe(t, { attributes: !0, attributeFilter: ["class"] }), e.addEventListener("visibilitychange", E), {
    controller: u,
    unmount() {
      g(), w(), I.disconnect(), e.removeEventListener("visibilitychange", E), u.dispose(), p.unmount(), r.remove();
    }
  };
}
window.adwDebugger = Lc();
export {
  Lc as mountAdwDebugger
};
