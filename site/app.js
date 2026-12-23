// Shared by every Northwind page; the same file in each repository (checked in the platform's CI).
// The page opens with a result worked out when the site was built. Python then loads in the
// browser, and from there every change calls view() in demo.py, which calls the repository's code.
const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/";
const page = JSON.parse(document.getElementById("first").textContent);
const $ = (id) => document.getElementById(id);
let state = { ...page.state };
let python = null;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k in node && k !== "list") node[k] = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.filter((c) => c !== undefined && c !== null));
  return node;
}

// ---------------------------------------------------------------- what the page shows

function cell(c, column) {
  const td = el("td", { className: column.num ? "num" : "" });
  if (c === null || typeof c !== "object") {
    td.append(String(c ?? "-"));
    return td;
  }
  if (c.set) td.append(el("button", { type: "button", onclick: () => change(c.set), disabled: !python }, c.text));
  else if (c.href) td.append(el("a", { href: c.href }, c.text));
  else if (c.tone !== undefined) td.append(el("span", { className: `tag ${c.tone}` }, c.text));
  else td.append(String(c.text));
  if (c.sub) td.append(el("small", {}, c.sub));
  return td;
}

const BLOCKS = {
  verdict: (b) => el("div", { className: `verdict ${b.tone || ""}` }, el("strong", {}, b.title), ...(b.text ? [el("p", {}, b.text)] : [])),
  table: (b) => el("div", { className: "scroll", tabIndex: 0, role: "region", "aria-label": b.title },
    el("table", {}, el("caption", {}, b.title),
      el("thead", {}, el("tr", {}, ...b.columns.map((c) => el("th", { scope: "col", className: c.num ? "num" : "" }, c.text)))),
      el("tbody", {}, ...b.rows.map((r) => el("tr", { className: r.picked ? "picked" : "" }, ...r.cells.map((c, i) => cell(c, b.columns[i]))))))),
  list: (b) => el("div", { className: "list" }, el("h2", {}, b.title), el("ul", {}, ...b.items.map((t) => el("li", {}, t)))),
  bars: (b) => {
    const top = Math.max(...b.rows.map((r) => r.value), 1);
    return el("div", { className: "bars" }, el("h2", {}, b.title), el("dl", {}, ...b.rows.flatMap((r) => [
      el("dt", {}, r.label),
      el("dd", {}, el("div", { className: "bar" }, el("i", { className: r.tone || "", style: `width:${Math.max(0, (100 * r.value) / top)}%` })), el("span", {}, r.text)),
    ])));
  },
  compare: (b) => el("div", { className: "compare" }, ...b.sides.map((s) => el("div", {}, el("h2", {}, s.title), marked(s.text)))),
};

// Placeholders such as [EMAIL_1] are highlighted; everything stays text, never HTML.
function marked(text) {
  const p = el("p");
  for (const part of text.split(/(\[[A-Z]+_\d+\])/)) p.append(/^\[[A-Z]+_\d+\]$/.test(part) ? el("mark", {}, part) : part);
  return p;
}

function show(result) {
  $("answer").textContent = result.answer;
  $("result").replaceChildren(...result.blocks.map((b) => BLOCKS[b.type](b)));
}

// ---------------------------------------------------------------- what the visitor can change

function field(c) {
  const id = `f-${c.name}`;
  const hint = c.hint ? el("small", { id: `${id}-hint` }, c.hint) : null;
  const common = { id, name: c.name, "aria-describedby": c.hint ? `${id}-hint` : undefined };
  if (c.type === "toggle") {
    const input = el("input", { ...common, type: "checkbox", onchange: (e) => change({ [c.name]: e.target.checked }) });
    return el("div", { className: "field" }, el("div", { className: "toggle" }, input, el("label", { htmlFor: id }, c.label)), hint);
  }
  if (c.type === "range") {
    const out = el("output", { htmlFor: id });
    const input = el("input", { ...common, type: "range", min: c.min, max: c.max, step: c.step,
      oninput: (e) => { out.textContent = e.target.value + (c.unit || ""); },
      onchange: (e) => change({ [c.name]: Number(e.target.value) }) });
    return el("div", { className: "field" }, el("div", { className: "range-head" }, el("label", { htmlFor: id }, c.label), out), input, hint);
  }
  if (c.type === "text") {
    let wait;
    const input = el("textarea", { ...common, maxLength: 4000, oninput: (e) => { clearTimeout(wait); wait = setTimeout(() => change({ [c.name]: e.target.value }), 350); } });
    return el("div", { className: "field" }, el("label", { htmlFor: id }, c.label), input, hint);
  }
  const input = el("select", { ...common, onchange: (e) => change({ [c.name]: e.target.value }) },
    ...c.options.map((o) => el("option", { value: o.value }, o.text)));
  return el("div", { className: "field" }, el("label", { htmlFor: id }, c.label), input, hint);
}

function fill() {
  for (const c of page.controls) {
    const input = $(`f-${c.name}`);
    if (c.type === "toggle") input.checked = Boolean(state[c.name]);
    else if (document.activeElement !== input || c.type !== "text") input.value = state[c.name];
    if (c.type === "range") input.parentElement.querySelector("output").textContent = state[c.name] + (c.unit || "");
    input.closest(".field").hidden = Boolean(c.only && !c.only.values.includes(state[c.only.name]));
  }
}

function change(values) {
  state = { ...state, ...values };
  // Choosing an example fills in all of its answers; changing an answer leaves the example's name.
  for (const [name, sets] of Object.entries(page.presets || {})) {
    if (name in values && sets[values[name]]) state = { ...state, ...sets[values[name]], [name]: values[name] };
  }
  fill();
  run();
}

function run() {
  if (!python) return;
  $("result").classList.add("busy");
  requestAnimationFrame(() => {
    try {
      show(JSON.parse(python(JSON.stringify(state))));
      $("status").textContent = "Live: change anything and the result follows.";
    } catch (error) {
      console.error(error);
      $("status").textContent = "That combination could not be worked out. Go back to Northwind's figures and try again.";
    } finally {
      $("result").classList.remove("busy");
    }
  });
}

// ---------------------------------------------------------------- start

function rail() {
  const board = { repo: page.book.board, short: "The board", rail: "What to stop?" };
  $("rail").replaceChildren(...[board, ...page.book.chapters.map((c) => ({ ...c, short: `${c.n} ${c.short}` }))].map((c) =>
    el("li", {}, el("a", { href: `${page.book.site}/${c.repo}/`, "aria-current": c.repo === page.repo ? "page" : undefined }, el("b", {}, c.short), c.rail))));
}

async function start() {
  rail();
  const here = $("rail").querySelector("[aria-current]");
  if (here) $("rail").scrollLeft = here.parentElement.offsetLeft - $("rail").offsetLeft - 60;
  $("question").textContent = page.question;
  $("controls-title").textContent = page.controls_title;
  $("about").textContent = page.about;
  $("code").href = `https://github.com/flam7791/${page.repo}`;
  $("fields").replaceChildren(...page.controls.map(field));
  $("reset").disabled = true;
  $("reset").onclick = () => { state = { ...page.state }; fill(); run(); };
  fill();
  show(page.first);
  $("status").textContent = "Loading Python, a few seconds the first time. The result shown is Northwind's.";
  try {
    const { loadPyodide } = await import(`${PYODIDE}pyodide.mjs`);
    const [runtime, code] = await Promise.all([loadPyodide({ indexURL: PYODIDE }), fetch("app.zip").then((r) => {
      if (!r.ok) throw new Error(`app.zip: ${r.status}`);
      return r.arrayBuffer();
    })]);
    runtime.unpackArchive(code, "zip", { extractDir: "/app" });
    runtime.runPython("import sys, os; sys.path[:0] = ['/app/src', '/app/site', '/app']; os.chdir('/app')");
    const demo = runtime.pyimport("demo_page");
    python = (text) => demo.answer(text);
    python(JSON.stringify(state));
    $("fields").disabled = false;
    $("reset").disabled = false;
    run();
  } catch (error) {
    console.error(error);
    python = null;
    $("status").textContent = "Python did not load in this browser, so the page shows Northwind's result only.";
  }
}

start();
