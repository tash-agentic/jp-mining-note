"""Node 22-compatible unit tests for PR 2 (feat/perf-unblock-runtime).

Executes compiled script blocks from tools/build/ (produced by make.py) inside Node.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = ROOT / "tools"
DEFAULT_BUILD_DIR = TOOLS_DIR / "build"


def _build_with_config(config_path: Path, build_dir: Path) -> Path:
    completed = subprocess.run(
        [sys.executable, "make.py", "-c", str(config_path), "-f", str(build_dir)],
        cwd=str(TOOLS_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert completed.returncode == 0, completed.stdout + "\n" + completed.stderr
    return build_dir


def _ensure_main_build(tmp_path: Path) -> Path:
    back_html = DEFAULT_BUILD_DIR / "jp-mining-note" / "main" / "back.html"
    front_html = DEFAULT_BUILD_DIR / "jp-mining-note" / "main" / "front.html"
    if back_html.is_file() and front_html.is_file():
        return DEFAULT_BUILD_DIR
    return _build_with_config(ROOT / "config" / "example_config.py", tmp_path / "build")


def _extract_globals_section(html: str) -> str:
    match = re.search(
        r"(// GLOBALS:.*?)\n\s*\(function \(\) \{",
        html,
        flags=re.DOTALL,
    )
    assert match, "Expected module globals section outside per-card IIFE"
    return match.group(1)


def _extract_back_iife_scripts(html: str) -> str:
    """Extracts the compiled module functions block between the IIFE opener and keybinds."""
    match = re.search(
        r"// END_BLOCK: js_functions\s*(.*?)\s*// a general function to implement all keybinds",
        html,
        flags=re.DOTALL,
    )
    assert match, "Expected compiled module functions block in main/back.html"
    return match.group(1)


def _extract_top_script(html: str) -> str:
    match = re.search(r"<script>\s*(.*?)\s*</script>", html, flags=re.DOTALL)
    assert match, "Expected top logger script in built template"
    return match.group(1)


def _run_node(script: str) -> dict:
    completed = subprocess.run(
        ["node", "-"],
        input=script,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert completed.returncode == 0, (
        f"Node script failed (rc={completed.returncode}):\n"
        f"STDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )
    return json.loads(completed.stdout)


def _extract_js_block(html: str, pattern: str, label: str) -> str:
    match = re.search(pattern, html, flags=re.DOTALL)
    assert match, f"Expected {label} in built template"
    return match.group(1)


SHARED_DOM_HELPERS = r"""
function makeClassList(initial = []) {
  const set = new Set(initial);
  return {
    add: (...xs) => xs.forEach((x) => { if (x) set.add(x); }),
    remove: (...xs) => xs.forEach((x) => set.delete(x)),
    toggle: (x, force) => {
      if (force === undefined) {
        if (set.has(x)) { set.delete(x); return false; }
        set.add(x); return true;
      }
      if (force) set.add(x); else set.delete(x);
      return force;
    },
    contains: (x) => set.has(x),
    toArray: () => Array.from(set),
  };
}

function escapeHtmlText(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function makeFakeElement(tag = "div") {
  let _html = "";
  let _text = "";
  let _htmlWrites = 0;
  let _children = [];
  const attrs = new Map();
  const listeners = new Map();
  const el = {
    nodeName: tag.toUpperCase(),
    nodeType: 1,
    tagName: tag.toUpperCase(),
    style: { setProperty: () => {} },
    classList: makeClassList(),
    onclick: null,
    onmouseover: null,
    dataset: {},
    parentNode: null,
    get parentElement() { return el.parentNode; },
    get children() { return _children; },
    get childNodes() { return _children; },
    get innerHTML() { return _html; },
    set innerHTML(v) {
      _htmlWrites++;
      _html = String(v);
      _text = _html.replace(/<[^>]*>/g, "").replace(/&nbsp;/g, " ");
      _children = [];
    },
    get _htmlWrites() { return _htmlWrites; },
    set _htmlWrites(v) { _htmlWrites = v; },
    get innerText() { return _text; },
    set innerText(v) {
      _text = String(v);
      _html = escapeHtmlText(_text);
      _children = [];
    },
    get textContent() {
      if (_children.length > 0 && !_text) {
        return _children.map((c) => c.textContent || "").join("");
      }
      return _text;
    },
    set textContent(v) {
      _text = String(v);
      _html = escapeHtmlText(_text);
      _children = [];
    },
    get outerHTML() {
      const cls = el.classList.toArray().join(" ");
      const attrParts = [];
      if (cls) attrParts.push(`class="${cls}"`);
      for (const [k, v] of attrs.entries()) {
        attrParts.push(`${k}="${v}"`);
      }
      const attrStr = attrParts.length ? " " + attrParts.join(" ") : "";
      const inner = _children.length ? _children.map((c) => c.outerHTML || c.textContent || "").join("") : _html;
      return `<${tag}${attrStr}>${inner}</${tag}>`;
    },
    get nextElementSibling() {
      if (!el.parentNode) return null;
      const idx = el.parentNode.children.indexOf(el);
      return idx >= 0 && idx + 1 < el.parentNode.children.length ? el.parentNode.children[idx + 1] : null;
    },
    getAttribute: (k) => (attrs.has(k) ? attrs.get(k) : null),
    setAttribute: (k, v) => attrs.set(k, String(v)),
    removeAttribute: (k) => attrs.delete(k),
    appendChild: (child) => {
      child.parentNode = el;
      _children.push(child);
      if (child.outerHTML) _html += child.outerHTML;
      return child;
    },
    addEventListener: (type, fn) => {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    dispatchEvent: (event) => {
      event.target = event.target || el;
      let cur = el;
      while (cur) {
        const list = (cur._listeners && cur._listeners.get(event.type)) || [];
        for (const fn of list) fn(event);
        cur = cur.parentNode;
      }
      if (global.document && global.document._listeners) {
        const docList = global.document._listeners.get(event.type) || [];
        for (const fn of docList) fn(event);
      }
    },
    _listeners: listeners,
    closest: (selector) => {
      const cls = selector.startsWith(".") ? selector.slice(1) : null;
      let cur = el;
      while (cur) {
        if (cls && cur.classList && cur.classList.contains(cls)) return cur;
        cur = cur.parentNode;
      }
      return null;
    },
    querySelector: () => null,
    querySelectorAll: () => [],
    getElementsByTagName: () => [],
    getBoundingClientRect: () => ({ left: 10, top: 10, right: 110, bottom: 40, width: 100, height: 30 }),
  };
  return el;
}
"""


def test_probe_caches_success_only_and_retries_after_cooldown(tmp_path):
    build_dir = _ensure_main_build(tmp_path)
    back_html = (build_dir / "jp-mining-note" / "main" / "back.html").read_text(encoding="utf-8")
    globals_js = _extract_globals_section(back_html)
    probe_js = _extract_js_block(
        back_html,
        r"(const JPMN_PROBE_RETRY_COOLDOWN_MS =.*?function jpmnAnkiConnectReady\(configured\) \{.*?\n\})",
        "probe.js",
    )

    script = f"""
const vm = require("vm");
let now = 10000;
const origDateNow = Date.now;
Date.now = () => now;

const xhrs = [];
let nextResponses = [];
class FakeXHR {{
  constructor() {{
    this.listeners = {{}};
    this.headers = [];
    this.timeout = 0;
    this.responseText = "";
    this.aborted = false;
    xhrs.push(this);
  }}
  addEventListener(name, fn) {{
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  }}
  setRequestHeader(k, v) {{
    this.headers.push([k, v]);
  }}
  open(method, url) {{
    this.method = method;
    this.url = url;
  }}
  send(body) {{
    this.body = JSON.parse(body);
    const plan = nextResponses.shift() || {{ type: "error" }};
    if (plan.type === "load") {{
      this.responseText = JSON.stringify(plan.payload);
      (this.listeners.load || []).forEach((fn) => fn());
    }} else if (plan.type === "timeout") {{
      (this.listeners.timeout || []).forEach((fn) => fn());
    }} else {{
      (this.listeners.error || []).forEach((fn) => fn());
    }}
  }}
  abort() {{
    this.aborted = true;
    (this.listeners.abort || []).forEach((fn) => fn());
  }}
}}

const ctx = vm.createContext({{
  XMLHttpRequest: FakeXHR,
  Date: {{ now: () => now }},
  setTimeout,
  clearTimeout,
  Promise,
  Map,
  Set,
  Error,
  Array,
  JSON,
  Object,
}});

function simulateCardFlip() {{
  vm.runInContext({json.dumps(globals_js)}, ctx);
  vm.runInContext("(function () {{\\n" + {json.dumps(probe_js)} + "\\nglobalThis.__ready = jpmnAnkiConnectReady;\\n}})();", ctx);
  return ctx.__ready;
}}

(async () => {{
  // Verify probe state lives in globals outside the per-card IIFE
  let ready = simulateCardFlip();
  const initialState = vm.runInContext("jpmnAnkiConnectProbe", ctx);
  if (!initialState || initialState.ok !== false) throw new Error("Expected initial probe state");

  // 1) Failure is NOT permanently cached; cooldown suppresses immediate retry
  nextResponses.push({{ type: "error" }});
  const fail1 = await ready(false);
  if (fail1 !== false) throw new Error("Expected fail1=false");
  if (xhrs.length !== 1) throw new Error("Expected 1 XHR on first failure");
  if (xhrs[0].timeout !== 800) throw new Error("Expected 800ms probe timeout");
  if (xhrs[0].headers.length !== 0) throw new Error("Probe must not set any headers");

  // Flip during cooldown -> no new XHR
  ready = simulateCardFlip();
  const failCooldown = await ready(false);
  if (failCooldown !== false) throw new Error("Expected cooldown failure");
  if (xhrs.length !== 1) throw new Error("Expected cooldown to prevent immediate retry");

  // Advance past 5000ms cooldown -> retries and succeeds
  now += 5001;
  nextResponses.push({{ type: "load", payload: {{ result: 6, error: null }} }});
  ready = simulateCardFlip();
  const ok1 = await ready(false);
  if (ok1 !== true) throw new Error("Expected retry after cooldown to succeed");
  if (xhrs.length !== 2) throw new Error("Expected 2 XHRs after retry");

  // Flip after success -> cached permanently across flips (0 new XHR)
  ready = simulateCardFlip();
  const ok2 = await ready(false);
  if (ok2 !== true) throw new Error("Expected cached success on next flip");
  if (xhrs.length !== 2) throw new Error("Expected 0 new XHR after cached success");

  // Configured=true bypasses probe cleanly
  const ok3 = await ready(true);
  if (ok3 !== true || xhrs.length !== 2) throw new Error("Configured=true should resolve immediately");

  Date.now = origDateNow;
  process.stdout.write(JSON.stringify({{ ok: true, xhrs: xhrs.length }}));
}})().catch((e) => {{
  console.error(e);
  process.exit(1);
}});
"""
    assert _run_node(script)["ok"] is True


def test_word_indicators_multi_batch_stampede_numeric_sort_stripping_lru_and_cancel(tmp_path):
    build_dir = _ensure_main_build(tmp_path)
    back_html = (build_dir / "jp-mining-note" / "main" / "back.html").read_text(encoding="utf-8")
    globals_js = _extract_globals_section(back_html)
    iife_scripts = _extract_back_iife_scripts(back_html)

    script = f"""
const vm = require("vm");
{SHARED_DOM_HELPERS}

const requests = [];
const allXhrs = [];
let holdResponses = false;
let pendingRespond = [];
let nextTimerId = 1;
const timers = new Map();

function makeCard(id, wordReading) {{
  return {{
    cardId: id,
    note: id + 1000,
    modelName: "JP Mining Note",
    css: ".huge {{ color: red; }}",
    question: "Q",
    answer: "A",
    fields: {{
      WordReading: {{ value: wordReading, order: 0 }},
      PAPositions: {{ value: "", order: 1 }},
      AJTWordPitch: {{ value: "", order: 2 }},
      PAOverride: {{ value: "", order: 3 }},
      PAOverrideText: {{ value: "", order: 4 }},
      Sentence: {{ value: "例文" + id, order: 5 }},
      PrimaryDefinition: {{ value: "HUGE DEF " + "x".repeat(500), order: 6 }},
      Picture: {{ value: "<img src=big.jpg>", order: 7 }},
    }},
  }};
}}

function computeResponse(reqBody) {{
  const {{ action, params }} = reqBody;
  if (action === "multi") {{
    return {{
      error: null,
      result: params.actions.map((a) => computeResponse(a).result),
    }};
  }}
  if (action === "findCards") {{
    if (params.query.startsWith("is:new ")) {{
      return {{ error: null, result: [999] }};
    }}
    // Return unsorted numeric IDs where lexicographic sort would fail (2 vs 10 vs 100)
    return {{ error: null, result: [100, 2, 10, 50, 3, 20] }};
  }}
  if (action === "cardsInfo") {{
    return {{ error: null, result: params.cards.map((cid) => makeCard(cid, "読[よ]む" + cid)) }};
  }}
  if (action === "guiBrowse") {{
    return {{ error: null, result: [] }};
  }}
  return {{ error: "unknown action: " + action, result: null }};
}}

class FakeXHR {{
  constructor() {{
    this.listeners = {{}};
    this.headers = [];
    this.timeout = 0;
    this.aborted = false;
    this.responseText = "";
    allXhrs.push(this);
  }}
  addEventListener(name, fn) {{
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  }}
  setRequestHeader(k, v) {{
    this.headers.push([k, v]);
  }}
  open(method, url) {{
    this.method = method;
    this.url = url;
  }}
  send(raw) {{
    const body = JSON.parse(raw);
    requests.push(body);
    const finish = () => {{
      if (this.aborted) return;
      this.responseText = JSON.stringify(computeResponse(body));
      (this.listeners.load || []).forEach((fn) => fn());
    }};
    if (holdResponses) {{
      pendingRespond.push(finish);
    }} else {{
      queueMicrotask(finish);
    }}
  }}
  abort() {{
    this.aborted = true;
    (this.listeners.abort || []).forEach((fn) => fn());
  }}
}}

function makeDoc(word = "読む", key = "k1") {{
  const els = {{
    hidden_key: Object.assign(makeFakeElement("div"), {{ innerHTML: key }}),
    hidden_word: Object.assign(makeFakeElement("div"), {{ innerHTML: word }}),
    hidden_word_reading: Object.assign(makeFakeElement("div"), {{ innerHTML: "読[よ]む" }}),
    hidden_word_reading_hiragana: Object.assign(makeFakeElement("div"), {{ innerHTML: "よむ" }}),
    hidden_is_verb: Object.assign(makeFakeElement("div"), {{ innerHTML: "" }}),
    hidden_part_of_speech: Object.assign(makeFakeElement("div"), {{ innerHTML: "" }}),
    hidden_pa_positions: Object.assign(makeFakeElement("div"), {{ innerHTML: "" }}),
    hidden_ajt_word_pitch: Object.assign(makeFakeElement("div"), {{ innerHTML: "" }}),
    hidden_pa_override: Object.assign(makeFakeElement("div"), {{ innerHTML: "" }}),
    hidden_pa_override_text: Object.assign(makeFakeElement("div"), {{ innerHTML: "" }}),
    hidden_sentence: Object.assign(makeFakeElement("div"), {{ innerHTML: "本を読む" }}),
    dh_left: makeFakeElement("div"),
    dh_reading: makeFakeElement("div"),
    dh_word_pitch: makeFakeElement("div"),
    dh_word_pitch_text: makeFakeElement("div"),
    same_word_indicator: makeFakeElement("div"),
    same_word_indicator_tooltip: makeFakeElement("div"),
    same_kanji_indicator: makeFakeElement("div"),
    same_kanji_indicator_tooltip: makeFakeElement("div"),
    same_reading_indicator: makeFakeElement("div"),
    same_reading_indicator_tooltip: makeFakeElement("div"),
  }};
  return {{
    els,
    documentElement: {{ classList: makeClassList(), dataset: {{}}, clientWidth: 1280 }},
    getElementById: (id) => els[id] || null,
    createElement: (tag) => makeFakeElement(tag),
    querySelectorAll: () => [],
    addEventListener: () => {{}},
  }};
}}

const unhandled = [];
process.on("unhandledRejection", (err) => unhandled.push(err));

const sharedCtx = vm.createContext({{
  XMLHttpRequest: FakeXHR,
  setTimeout: (fn, ms) => {{
    const id = nextTimerId++;
    timers.set(id, {{ fn, ms, cleared: false }});
    return id;
  }},
  clearTimeout: (id) => {{
    const t = timers.get(id);
    if (t) t.cleared = true;
  }},
  Promise, Map, Set, Error, Array, JSON, Object, RegExp, Number, Math, Date, String,
  window: {{ innerWidth: 1280, innerHeight: 800, matchMedia: () => ({{ matches: false }}) }},
  Element: function() {{}},
  JPMNLogger: class {{ debug() {{}} warn() {{}} error() {{}} info() {{}} assert() {{}} }},
  TAGS_LIST: [],
  nullish: (a, b) => (a === undefined || a === null ? b : a),
  parseSetting: (v) => v,
}});

function mountCard(word, key) {{
  const doc = makeDoc(word, key);
  sharedCtx.document = doc;
  vm.runInContext({json.dumps(globals_js)}, sharedCtx);
  vm.runInContext(
    "(function () {{\\n" +
    {json.dumps(iife_scripts)} +
    "\\nglobalThis.__mods = {{ JPMNAnkiConnectActions, JPMNSameReadingIndicator }};\\n}})();",
    sharedCtx
  );
  return {{ doc, mods: sharedCtx.__mods }};
}}

(async () => {{
  const card1 = mountCard("読む", "k1");
  const indicator = new card1.mods.JPMNSameReadingIndicator();
  const helperA = new card1.mods.JPMNAnkiConnectActions();
  const helperB = new card1.mods.JPMNAnkiConnectActions();

  // Stampede check: two instances calling cardIsNew() concurrently send only ONE is:new query
  const [nA, nB] = await Promise.all([helperA.cardIsNew(), helperB.cardIsNew()]);
  if (nA !== true || nB !== true) throw new Error("Expected cardIsNew=true for both instances");
  const isNewCalls = requests.filter((r) => r.action === "findCards" && r.params.query.startsWith("is:new "));
  if (isNewCalls.length !== 1) throw new Error("Expected 1 is:new RPC across instances, got " + isNewCalls.length);

  // Word indicators multi batching + settled query preservation
  requests.length = 0;
  await indicator.run();
  const multiCalls = requests.filter((r) => r.action === "multi");
  if (multiCalls.length !== 1) throw new Error("Expected 1 multi RPC for word-indicators, got " + multiCalls.length);
  const subQueries = multiCalls[0].params.actions.map((a) => a.params.query);
  if (subQueries.length !== 6) throw new Error("Expected 6 batched queries (同/漢/読 new+nonNew)");
  for (const q of subQueries) {{
    if (!q.includes('"card:Mining Card"')) throw new Error("Missing settled Mining Card query: " + q);
  }}
  if (!subQueries[0].includes('"Word:読む" "WordReadingHiragana:よむ"')) throw new Error("同 query altered");
  if (!subQueries[2].includes('"Word:読む" -"WordReadingHiragana:よむ"')) throw new Error("漢 query altered");
  if (!subQueries[4].includes('-"Word:読む"  "WordReadingHiragana:よむ"')) throw new Error("読 query altered");

  // Verify numeric sort order in rendered tooltip HTML (2 before 10 before 100, never 10 before 2)
  const ttHtml = card1.doc.els.same_word_indicator_tooltip.innerHTML;
  const idx2 = ttHtml.indexOf('data-cid="2"');
  const idx3 = ttHtml.indexOf('data-cid="3"');
  const idx100 = ttHtml.indexOf('data-cid="100"');
  if (!(idx2 >= 0 && idx3 > idx2 && idx100 > idx3)) {{
    throw new Error("Expected numeric sort order (2, 3, ..., 100), got: " + ttHtml);
  }}

  // Verify cached query array was NOT mutated by sorting
  const cachedQueryEntry = vm.runInContext("cardQueryCache.values().next().value", sharedCtx);
  if (cachedQueryEntry[0] !== 100 || cachedQueryEntry[1] !== 2) {{
    throw new Error("Cached query array was mutated: " + JSON.stringify(cachedQueryEntry));
  }}

  // Verify 6-field stripping in cardsInfoCache
  const cachedCard = vm.runInContext("cardsInfoCache.get(2)", sharedCtx);
  const fieldKeys = Object.keys(cachedCard.fields).sort();
  const expectedKeys = ["AJTWordPitch", "PAOverride", "PAOverrideText", "PAPositions", "Sentence", "WordReading"];
  if (JSON.stringify(fieldKeys) !== JSON.stringify(expectedKeys)) {{
    throw new Error("Unexpected stripped fields: " + JSON.stringify(fieldKeys));
  }}
  if ("css" in cachedCard || "modelName" in cachedCard || "PrimaryDefinition" in cachedCard.fields) {{
    throw new Error("Unstripped metadata leaked into cardsInfoCache");
  }}

  // Verify NO request headers (no Content-Type) and timeout set on every XHR
  for (const x of allXhrs) {{
    if (x.headers.length !== 0) throw new Error("XHR must not set any headers");
    if (x.timeout !== 5000) throw new Error("Expected 5000ms XHR timeout, got " + x.timeout);
  }}

  // Verify LRU eviction helper across all 7 session caches
  const lruCheck = vm.runInContext(`(() => {{
    const caches = [
      [cardsInfoCache, JPMN_CARDS_INFO_CACHE_MAX],
      [cardQueryCache, JPMN_CARD_QUERY_CACHE_MAX],
      [isNewCardCache, JPMN_IS_NEW_CARD_CACHE_MAX],
      [cardIdCache, JPMN_CARD_ID_CACHE_MAX],
      [similarWordsCardCache, JPMN_SIMILAR_WORDS_CACHE_MAX],
      [kanjiHoverCache, JPMN_KANJI_HOVER_CACHE_MAX],
      [kanjiHoverCardCache, JPMN_KANJI_HOVER_CARD_CACHE_MAX],
    ];
    for (const [cache, maxSize] of caches) {{
      cache.clear();
      for (let i = 0; i < maxSize; i++) {{
        jpmnCacheSet(cache, i, "v" + i, maxSize);
      }}
      jpmnCacheGet(cache, 0); // refresh key 0 so key 1 becomes oldest
      jpmnCacheSet(cache, maxSize, "v" + maxSize, maxSize);
      if (cache.size !== maxSize) return "size mismatch: " + cache.size + " vs " + maxSize;
      if (!cache.has(0)) return "LRU refresh failed: key 0 evicted";
      if (cache.has(1)) return "LRU eviction failed: key 1 retained";
    }}
    return "ok";
  }})()`, sharedCtx);
  if (lruCheck !== "ok") throw new Error(lruCheck);

  // Rapid flip cancels in-flight XHRs and pending timers without mutating next card DOM
  holdResponses = true;
  const staleIndicator = new card1.mods.JPMNSameReadingIndicator();
  const stalePromise = staleIndicator.run();
  const xhrsBeforeFlip = allXhrs.length;
  const card2 = mountCard("書く", "k2");
  const abortedCount = allXhrs.slice(0, xhrsBeforeFlip).filter((x) => x.aborted).length;
  if (abortedCount < 1) throw new Error("Expected active XHR abort on card flip");
  pendingRespond.forEach((fn) => fn());
  await stalePromise;
  if (card2.doc.els.same_word_indicator_tooltip.innerHTML !== "") {{
    throw new Error("Stale card mutated next card DOM");
  }}
  if (unhandled.length > 0) {{
    throw new Error("Unexpected unhandled rejections: " + unhandled.map(String).join("; "));
  }}

  process.stdout.write(JSON.stringify({{ ok: true, abortedCount }}));
}})().catch((e) => {{
  console.error(e);
  process.exit(1);
}});
"""
    assert _run_node(script)["ok"] is True


def test_kanji_hover_empty_cache_cancel_and_narrow_desktop_first_click(tmp_path):
    build_dir = _ensure_main_build(tmp_path)
    back_html = (build_dir / "jp-mining-note" / "main" / "back.html").read_text(encoding="utf-8")
    globals_js = _extract_globals_section(back_html)
    iife_scripts = _extract_back_iife_scripts(back_html)

    script = f"""
const vm = require("vm");
{SHARED_DOM_HELPERS}

const requests = [];
let hoverNone = false;
let maxWidth850 = true;
let isMobileFlag = false;
const scheduledTimers = [];
let nextTimerId = 1;
const placeCalls = [];
let holdResponses = false;
const pendingRespond = [];

class FakeXHR {{
  constructor() {{
    this.listeners = {{}};
    this.headers = [];
    this.timeout = 0;
    this.aborted = false;
    this.responseText = "";
  }}
  addEventListener(name, fn) {{
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  }}
  setRequestHeader(k, v) {{ this.headers.push([k, v]); }}
  open() {{}}
  send(raw) {{
    const body = JSON.parse(raw);
    requests.push(body);
    const respond = () => {{
      if (this.aborted) return;
      let res = null;
      if (body.action === "multi") {{
        res = body.params.actions.map(() => [100, 2, 10]);
      }} else if (body.action === "cardsInfo") {{
        res = body.params.cards.map((cid) => ({{
          cardId: cid,
          fields: {{
            WordReading: {{ value: "食[しょく]事" + cid }},
            PAPositions: {{ value: "" }},
            AJTWordPitch: {{ value: "" }},
            PAOverride: {{ value: "" }},
            PAOverrideText: {{ value: "" }},
            Sentence: {{ value: "例文" + cid }},
          }},
        }}));
      }}
      this.responseText = JSON.stringify({{ error: null, result: res }});
      (this.listeners.load || []).forEach((fn) => fn());
    }};
    if (holdResponses) {{
      pendingRespond.push(respond);
    }} else {{
      queueMicrotask(respond);
    }}
  }}
  abort() {{
    this.aborted = true;
    (this.listeners.abort || []).forEach((fn) => fn());
  }}
}}

function makeDoc(readingHTML, key = "k1") {{
  const docListeners = new Map();
  let lastOpener = null;
  const wordReading = makeFakeElement("div");
  wordReading.innerHTML = readingHTML;
  wordReading.querySelector = (sel) => {{
    if (sel.includes("hover-text")) {{
      if (!lastOpener) {{
        lastOpener = makeFakeElement("span");
        lastOpener.classList.add("hover-text");
        const wrapper = makeFakeElement("span");
        wrapper.classList.add("hover-tooltip-wrapper");
        const host = makeFakeElement("span");
        host.appendChild(lastOpener);
        host.appendChild(wrapper);
      }}
      return lastOpener;
    }}
    return null;
  }};
  const els = {{
    hidden_key: Object.assign(makeFakeElement("div"), {{ innerHTML: key }}),
    hidden_word: Object.assign(makeFakeElement("div"), {{ innerHTML: "食" }}),
    hidden_word_reading: Object.assign(makeFakeElement("div"), {{ innerHTML: readingHTML }}),
    hidden_word_reading_hiragana: Object.assign(makeFakeElement("div"), {{ innerHTML: "たべる" }}),
    hidden_sentence: Object.assign(makeFakeElement("div"), {{ innerHTML: "文" }}),
    dh_reading: wordReading,
    dh_word_pitch: makeFakeElement("div"),
  }};
  return {{
    els,
    wordReading,
    getLastOpener: () => lastOpener,
    documentElement: {{ classList: makeClassList(), dataset: {{}}, clientWidth: 700 }},
    _listeners: docListeners,
    getElementById: (id) => els[id] || null,
    createElement: (tag) => makeFakeElement(tag),
    querySelectorAll: (sel) => {{
      if (sel === ".hover-text--frozen") {{
        return lastOpener && lastOpener.classList.contains("hover-text--frozen") ? [lastOpener] : [];
      }}
      return [];
    }},
    addEventListener: (type, fn) => {{
      if (!docListeners.has(type)) docListeners.set(type, []);
      docListeners.get(type).push(fn);
    }},
  }};
}}

const ctx = vm.createContext({{
  XMLHttpRequest: FakeXHR,
  setTimeout: (fn, ms) => {{
    const id = nextTimerId++;
    scheduledTimers.push({{ id, fn, ms, cleared: false }});
    return id;
  }},
  clearTimeout: (id) => {{
    const t = scheduledTimers.find((x) => x.id === id);
    if (t) t.cleared = true;
  }},
  Promise, Map, Set, Error, Array, JSON, Object, RegExp, Number, Math, Date, String,
  window: {{
    innerWidth: 700,
    innerHeight: 800,
    matchMedia: (q) => ({{
      matches: q.includes("hover: none") && q.includes("max-width: 850px")
        ? (hoverNone || maxWidth850)
        : (q === "(hover: none)" ? hoverNone : false),
    }}),
  }},
  isMobile: () => isMobileFlag,
  Element: function() {{}},
  JPMNLogger: class {{ debug() {{}} warn() {{}} error() {{}} info() {{}} assert() {{}} }},
  TAGS_LIST: [],
  nullish: (a, b) => (a === undefined || a === null ? b : a),
  parseSetting: (v) => v,
}});

function mountCard(readingHTML, key) {{
  const doc = makeDoc(readingHTML, key);
  ctx.document = doc;
  vm.runInContext({json.dumps(globals_js)}, ctx);
  vm.runInContext(
    "(function () {{\\n" +
    {json.dumps(iife_scripts)} +
    "\\nconst _origPlace = jpmnPlaceTapTooltip;\\n" +
    "jpmnPlaceTapTooltip = (op) => {{ globalThis.__placeCalls.push(op); return _origPlace(op); }};\\n" +
    "globalThis.__mods = {{ JPMNKanjiHover, jpmnInstallTapTooltips, jpmnUseTapTooltips }};\\n}})();",
    ctx
  );
  ctx.__placeCalls = placeCalls;
  return {{ doc, mods: ctx.__mods }};
}}

(async () => {{
  // 1) Empty-kanji card skips all RPCs
  requests.length = 0;
  const kanaCard = mountCard("こんにちは", "k-kana");
  const kanaHover = new kanaCard.mods.JPMNKanjiHover();
  await kanaHover.run();
  if (requests.length !== 0) throw new Error("Empty-kanji card made RPCs: " + requests.length);

  // 2) Narrow desktop (<=850px, mouse hover available): mode 1 defers after 300ms and forwards first click
  requests.length = 0;
  scheduledTimers.length = 0;
  hoverNone = false;
  maxWidth850 = true;
  isMobileFlag = false;
  const narrowCard = mountCard("食[た]べる", "k-narrow");
  if (!narrowCard.mods.jpmnUseTapTooltips()) throw new Error("Expected tap tooltips active on <=850px");
  narrowCard.mods.jpmnInstallTapTooltips();
  if (!narrowCard.doc.documentElement.classList.contains("tap-tooltips")) {{
    throw new Error("Expected .tap-tooltips class on <=850px");
  }}
  const narrowHover = new narrowCard.mods.JPMNKanjiHover();
  narrowHover.runAfterDelay();
  // Fire the 300ms delay timer; must still NOT trigger any RPC
  scheduledTimers.filter((t) => !t.cleared).forEach((t) => t.fn());
  await Promise.resolve();
  if (requests.length !== 0) throw new Error("Narrow desktop mode 1 must defer instead of auto-firing at 300ms");

  // First click on #dh_reading: tap.js document handler runs synchronously, then kanji-hover freezes + places opener after run()
  placeCalls.length = 0;
  narrowCard.doc.wordReading.dispatchEvent({{ type: "click", target: narrowCard.doc.wordReading }});
  await narrowHover.runPromise;
  await Promise.resolve();
  await Promise.resolve();
  if (requests.length === 0) throw new Error("First click must trigger kanji-hover lookup");
  const multiReq = requests.find((r) => r.action === "multi");
  if (!multiReq || !multiReq.params.actions[0].params.query.includes('"card:Mining Card"')) {{
    throw new Error("Expected dynamic Mining Card query in kanji-hover");
  }}
  const opener = narrowCard.doc.getLastOpener();
  if (!opener || !opener.classList.contains("hover-text--frozen")) {{
    throw new Error("Expected first click to apply .hover-text--frozen after lookup completes");
  }}
  if (placeCalls.length !== 1 || placeCalls[0] !== opener) {{
    throw new Error("Expected jpmnPlaceTapTooltip(opener) to be called once");
  }}

  // Verify serializable string caches (no DOM nodes stored)
  const cachedKanji = vm.runInContext("kanjiHoverCache.get('食')", ctx);
  const cachedCardHtml = vm.runInContext("kanjiHoverCardCache.get('k-narrow.食[た]べる')", ctx);
  if (typeof cachedKanji[1] !== "string" || typeof cachedCardHtml !== "string") {{
    throw new Error("kanjiHover caches must store serializable strings, not DOM elements");
  }}

  // Verify 100%-cached kanji skips RPCs on another word containing the same kanji
  requests.length = 0;
  const cachedCard = mountCard("食[た]べもの", "k-food");
  const cachedHover = new cachedCard.mods.JPMNKanjiHover();
  await cachedHover.run();
  if (requests.length !== 0) throw new Error("100%-cached kanji must skip RPCs, got " + requests.length);

  // Verify touch/mobile ((hover: none)) still auto-fires
  requests.length = 0;
  scheduledTimers.length = 0;
  hoverNone = true;
  maxWidth850 = true;
  const touchCard = mountCard("飲[の]む", "k-touch");
  const touchHover = new touchCard.mods.JPMNKanjiHover();
  touchHover.runAfterDelay();
  scheduledTimers.filter((t) => !t.cleared).forEach((t) => t.fn());
  await new Promise((r) => setTimeout(r, 10));
  if (requests.length === 0) throw new Error("Touch/mobile (hover: none) must auto-fire kanji-hover");

  process.stdout.write(JSON.stringify({{ ok: true }}));
}})().catch((e) => {{
  console.error(e);
  process.exit(1);
}});
"""
    assert _run_node(script)["ok"] is True


def test_lazy_viewport_width_in_logger_img_utils_and_img_utils_minimal(tmp_path):
    build_dir = _ensure_main_build(tmp_path)
    front_html = (build_dir / "jp-mining-note" / "main" / "front.html").read_text(encoding="utf-8")
    back_html = (build_dir / "jp-mining-note" / "main" / "back.html").read_text(encoding="utf-8")

    assert "var VW =" not in front_html and "var VW =" not in back_html
    assert "function jpmnViewportWidth()" in front_html
    assert "function jpmnViewportWidth()" in back_html

    # Build a minimal-img-utils variant into tmp_path
    minimal_cfg = tmp_path / "minimal_config.py"
    base_cfg_text = (ROOT / "config" / "example_config.py").read_text(encoding="utf-8")
    minimal_cfg_text = base_cfg_text.replace('"img-utils",', '#"img-utils",').replace(
        '#"img-utils-minimal",', '"img-utils-minimal",'
    )
    minimal_cfg.write_text(minimal_cfg_text, encoding="utf-8")
    minimal_build = _build_with_config(minimal_cfg, tmp_path / "minimal_build")
    minimal_back = (minimal_build / "jp-mining-note" / "main" / "back.html").read_text(
        encoding="utf-8"
    )

    top_script = _extract_top_script(back_html)
    img_utils_src = _extract_js_block(
        back_html, r"(const JPMNImgUtils = \(\(\) => \{.*?\}\)\(\);)", "JPMNImgUtils"
    )
    minimal_run_match = re.search(
        r"(try \{ // RUN: img-utils-minimal.*?\} catch \(error\))",
        minimal_back,
        flags=re.DOTALL,
    )
    assert minimal_run_match, "Expected img-utils-minimal run block"
    minimal_run_body = minimal_run_match.group(1)
    minimal_run_body = minimal_run_body[
        minimal_run_body.index("if (") : minimal_run_body.rfind("}")
    ]

    script = f"""
{SHARED_DOM_HELPERS}
let clientWidthReads = 0;
let innerWidthReads = 0;
global.window = {{
  get innerWidth() {{ innerWidthReads++; return 1000; }},
  onerror: null,
  onunhandledrejection: null,
}};
global.document = {{
  documentElement: {{
    classList: makeClassList(),
    get clientWidth() {{ clientWidthReads++; return 1000; }},
  }},
  getElementById: () => null,
  createElement: (tag) => makeFakeElement(tag),
}};
global.TAGS_LIST = [];

{top_script}

// Evaluating logger.js alone must read viewport width 0 times
if (clientWidthReads !== 0 || innerWidthReads !== 0) {{
  throw new Error("Eager viewport read in logger.js: " + clientWidthReads + "/" + innerWidthReads);
}}

// parseSetting("viewport-width-is") reads lazily
const resSmall = parseSetting({{ type: "viewport-width-is", value: 1300, greater: false, lesser: true }}, "x");
if (resSmall !== true || clientWidthReads !== 1) {{
  throw new Error("Expected lazy viewport read in parseSetting");
}}

// img-utils: 0 reads when no image displayed, 1 read when image displayed
const origVW = jpmnViewportWidth;
let vwCalls = 0;
global.jpmnViewportWidth = () => {{ vwCalls++; return origVW(); }};

function runImgUtils(hasImg) {{
  vwCalls = 0;
  const img = makeFakeElement("img");
  const container = makeFakeElement("div");
  container.innerHTML = hasImg ? '<img src="a.png">' : "";
  container.getElementsByTagName = (t) => (t === "img" && hasImg ? [img] : []);
  const dhLeft = {{ offsetHeight: 150 }};
  const els = {{
    modal: null,
    bigimg: null,
    dh_left: dhLeft,
    dh_left_audio_buttons: null,
    dh_right: makeFakeElement("div"),
    dh_img_container: container,
    primary_definition_picture: null,
  }};
  global.document.getElementById = (id) => els[id] || null;
  {img_utils_src}
  new JPMNImgUtils().run();
  return vwCalls;
}}
if (runImgUtils(false) !== 0) throw new Error("img-utils read viewport width with no image");
if (runImgUtils(true) !== 1) throw new Error("img-utils should read viewport width once with image");

// img-utils-minimal: 0 reads when no image displayed, 1 read when image displayed
function runMinimal(hasImg) {{
  vwCalls = 0;
  const img = makeFakeElement("img");
  const container = makeFakeElement("div");
  container.innerHTML = hasImg ? '<img src="a.png">' : "";
  container.getElementsByTagName = (t) => (t === "img" && hasImg ? [img] : []);
  const els = {{
    dh_img_container: container,
    dh_left: {{ offsetHeight: 150 }},
    dh_right: makeFakeElement("div"),
  }};
  global.document.getElementById = (id) => els[id] || null;
  {minimal_run_body}
  return vwCalls;
}}
if (runMinimal(false) !== 0) throw new Error("img-utils-minimal read viewport width with no image");
if (runMinimal(true) !== 1) throw new Error("img-utils-minimal should read viewport width once with image");

process.stdout.write(JSON.stringify({{ ok: true }}));
"""
    assert _run_node(script)["ok"] is True


def test_auto_pa_tooltip_builder_and_sent_utils_churn_fixes(tmp_path):
    build_dir = _ensure_main_build(tmp_path)
    back_html = (build_dir / "jp-mining-note" / "main" / "back.html").read_text(encoding="utf-8")
    iife_scripts = _extract_back_iife_scripts(back_html)

    script = f"""
"use strict";
const vm = require("vm");
{SHARED_DOM_HELPERS}

let createdDivs = 0;
const readingEle = makeFakeElement("div");
const pitchEle = makeFakeElement("div");
const sentBox = makeFakeElement("div");
const openQ = makeFakeElement("span");
const sentInner = makeFakeElement("span");
sentInner.innerHTML = "テスト";
const closeQ = makeFakeElement("span");
sentBox.appendChild(openQ);
sentBox.appendChild(sentInner);
sentBox.appendChild(closeQ);

const doc = {{
  documentElement: {{ classList: makeClassList(), dataset: {{}}, clientWidth: 1280 }},
  getElementById: (id) => {{
    if (id === "dh_reading") return readingEle;
    if (id === "dh_word_pitch") return pitchEle;
    if (id === "flag_box_svg") return makeFakeElement("svg");
    if (id === "hidden_key") return Object.assign(makeFakeElement("div"), {{ innerHTML: "k" }});
    if (id === "hidden_word") return Object.assign(makeFakeElement("div"), {{ innerHTML: "食" }});
    if (id === "hidden_word_reading") return Object.assign(makeFakeElement("div"), {{ innerHTML: "食[た]べる" }});
    if (id === "hidden_word_reading_hiragana") return Object.assign(makeFakeElement("div"), {{ innerHTML: "たべる" }});
    if (id === "hidden_sentence") return Object.assign(makeFakeElement("div"), {{ innerHTML: "s" }});
    return null;
  }},
  getElementsByClassName: () => [],
  createElement: (tag) => {{
    if (tag === "div") createdDivs++;
    return makeFakeElement(tag);
  }},
  querySelectorAll: (sel) => {{
    if (sel === ".expression--sentence") return [sentBox];
    return [];
  }},
  addEventListener: () => {{}},
}};

const ctx = vm.createContext({{
  document: doc,
  window: {{ innerWidth: 1280, innerHeight: 800, matchMedia: () => ({{ matches: false }}) }},
  XMLHttpRequest: class {{}},
  JPMNLogger: class {{ debug() {{}} warn() {{}} error() {{}} info() {{}} assert() {{}} }},
  TAGS_LIST: ["平板"],
  nullish: (a, b) => (a === undefined || a === null ? b : a),
  isMobile: () => false,
  jpmnViewportWidth: () => 1280,
  parseSetting: (v) => v,
  paIndicator: null,
  jpmnCardEpoch: 1,
  jpmnActiveXhrs: new Set(),
  jpmnActiveTimers: new Set(),
  jpmnIsAbortError: () => false,
  Promise, Map, Set, Error, Array, JSON, Object, RegExp, Number, Math, Date, String,
}});

vm.runInContext(
  "(function () {{\\n" +
  {json.dumps(iife_scripts)} +
  "\\nglobalThis.__mods = {{ JPMNAutoPA, JPMNTooltipBuilder, JPMNSentUtils }};\\n}})();",
  ctx
);

const {{ JPMNAutoPA, JPMNTooltipBuilder, JPMNSentUtils }} = ctx.__mods;

// 1) &nbsp; reading handling in getReadingKana()
const autoPA = new JPMNAutoPA(true);
autoPA.readingEle = "食[た]べる&nbsp;飲[の]む";
const kana = autoPA.getReadingKana();
if (kana !== "たべるのむ") {{
  throw new Error("Expected &nbsp; to be normalized before furigana strip, got: " + JSON.stringify(kana));
}}

// 2) attemptColor=false skips applyPAColorTags() (no strict-mode ReferenceError on ct either)
readingEle.classList.remove("pa-word-highlight-heiban");
const displayNoColor = makeFakeElement("div");
const paNoColor = new JPMNAutoPA(false);
paNoColor.addPosition("", "タバコ", "", "", "煙草[たばこ]", displayNoColor);
if (readingEle.classList.contains("pa-word-highlight-heiban")) {{
  throw new Error("attemptColor=false must not call applyPAColorTags/paintDisplay");
}}

// 3) attemptColor=true runs applyPAColorTags() with local const ct (strict mode safe)
const displayColor = makeFakeElement("div");
const paColor = new JPMNAutoPA(true);
paColor.addPosition("", "タバコ", "", "", "煙草[たばこ]", displayColor);
if (!readingEle.classList.contains("pa-word-highlight-heiban")) {{
  throw new Error("attemptColor=true must apply tag pitch color");
}}
// Unchanged displayEle.innerHTML write skipped
const writesBefore = displayColor._htmlWrites;
paColor.addPosition("", "タバコ", "", "", "煙草[たばこ]", displayColor);
if (displayColor._htmlWrites !== writesBefore) {{
  throw new Error("Expected unchanged displayEle.innerHTML write to be skipped");
}}

// 4) tooltip-builder skips addPosition when all PA fields are empty
createdDivs = 0;
const tb = new JPMNTooltipBuilder(true, true);
tb.buildWordDiv("食[た]べる", "", "", "", "", null, 123);
if (createdDivs !== 1) {{
  throw new Error("Expected only 1 wrapper div when PA fields are empty, got " + createdDivs);
}}

// 5) PAOverride text vs HTML check (L732) preserved
const displayOverride = makeFakeElement("div");
const paOverride = new JPMNAutoPA(false);
paOverride.addPosition("", "", "ここ＼ろ", "", "心[こころ]", displayOverride);
if (!displayOverride.innerHTML.includes("pitchoverline")) {{
  throw new Error("Expected plain text PAOverride to parse, got: " + displayOverride.innerHTML);
}}

// 6) sent-utils skips unchanged innerHTML write
const sentWritesBefore = sentInner._htmlWrites;
new JPMNSentUtils(false, false, null).run();
if (sentInner._htmlWrites !== sentWritesBefore) {{
  throw new Error("Expected sent-utils to skip unchanged innerHTML write");
}}

process.stdout.write(JSON.stringify({{ ok: true, kana }}));
"""
    assert _run_node(script)["ok"] is True
