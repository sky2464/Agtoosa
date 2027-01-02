// Runs a generated Studio page's script against a stand-in DOM and prints every innerHTML it writes.
// Usage: node studio_dom_stub.js <page.html> [scenario.js]
"use strict";
const fs = require("fs");
const vm = require("vm");

const written = [];
const said = [];
const elements = new Map();

function makeEl() {
  const listeners = {};
  const props = {
    listeners,
    style: {},
    dataset: {},
    value: "",
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener: (type, fn) => (listeners[type] = listeners[type] || []).push(fn),
    querySelectorAll: () => [],
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 600 }),
  };
  return new Proxy(function () {}, {
    get(target, key) {
      if (key in props) return props[key];
      if (key === Symbol.toPrimitive) return () => 0;
      if (key === Symbol.iterator || key === "then") return undefined;
      return (props[key] = makeEl());
    },
    set(target, key, value) {
      if (key === "innerHTML") written.push(String(value));
      if (key === "textContent" || key === "className") said.push(String(value));
      props[key] = value;
      return true;
    },
    apply: () => makeEl(),
  });
}

const byId = (id) => elements.get(id) || elements.set(id, makeEl()).get(id);
const page = fs.readFileSync(process.argv[2], "utf8");
const script = page.slice(page.lastIndexOf("<script>") + 8, page.lastIndexOf("</script>"));

const sandbox = {
  console: { log() {}, warn() {}, error() {} },
  document: {
    getElementById: byId,
    querySelector: makeEl,
    querySelectorAll: () => [],
    createElement: makeEl,
    addEventListener() {},
    body: makeEl(),
    documentElement: makeEl(),
  },
  localStorage: { getItem: () => null, setItem() {} },
  navigator: {},
  sessionStorage: { getItem: () => null, setItem() {} },
  location: { href: "http://127.0.0.1/", protocol: "http:", hash: "", pathname: "/", search: "" },
  addEventListener() {},
  requestAnimationFrame() {},
  setTimeout() {},
  setInterval() {},
  clearTimeout() {},
  getComputedStyle: () => ({ getPropertyValue: () => "" }),
  devicePixelRatio: 1,
  confirm: () => false,
  fetch: () => new Promise(() => {}),
};
sandbox.window = sandbox;
sandbox.said = said;  // every text and class name the page set
vm.createContext(sandbox);
vm.runInContext(script, sandbox, { filename: "studio.js" });

// Drive the views that build HTML on demand.
const data = sandbox.GRAPH_DATA;
for (const node of data.graphData.nodes) {
  for (const fn of byId("search-input").listeners.input || []) {
    fn({ target: { value: node.data.name.toLowerCase() } });
  }
  sandbox.inspectEntity(node.data.id);
  sandbox.selectBlastNode(node.data.id);
}
for (const name of Object.keys(data.subsystemsData || {})) sandbox.inspectSubsystem(name);

if (process.argv[3]) {
  // A scenario returns a promise; its value is printed instead of the written HTML.
  Promise.resolve(vm.runInContext(fs.readFileSync(process.argv[3], "utf8"), sandbox))
    .then((value) => process.stdout.write(JSON.stringify(value)));
} else {
  process.stdout.write(JSON.stringify(written));
}
