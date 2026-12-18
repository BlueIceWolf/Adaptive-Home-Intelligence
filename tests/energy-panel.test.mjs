import test from "node:test";
import assert from "node:assert/strict";

class Node {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.dataset = {};
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  replaceWith(node) { Object.assign(this, node); }
  setAttribute(name, value) { this[name] = value; }
  attachShadow() { this.shadowRoot = new Node("shadow"); }
  all() { return [this, ...this.children.flatMap(child => child.all())]; }
}

let Panel;
globalThis.HTMLElement = Node;
globalThis.customElements = {get() {}, define(name, cls) { Panel = cls; }};
globalThis.document = {createElement: tag => new Node(tag)};
await import("../integration/custom_components/adaptive_home_intelligence/energy-panel.js");

function sample(value, unit = "W") {
  return [{entry:"one", tips:[], sources:[{
    id:"sensor.grid", meter:unit === "kWh", status:"ready",
    role:"grid_exchange", warnings:[], value, unit,
  }]}];
}

test("power warnings require a baseline and disappear on loss of scope", () => {
  const panel = new Panel();
  for (let i=0; i<10; i++) panel.checkPower(sample("-0.2", "kW"));
  const peak = sample("2", "kW");
  panel.checkPower(peak);
  assert.deepEqual(peak[0].sources[0].warnings, ["jump"]);
  assert.equal([...panel.samples.values()][0].length, 6);
  panel.checkPower([]);
  assert.equal(panel.samples.size, 0);
  panel.checkPower(sample("2500","kWh"));
  assert.equal(panel.samples.size, 0);
});

test("comparison only on click, forgotten after revocation", async () => {
  const panel = new Panel();
  const calls = [];
  panel.ha = {language:"de", async callWS(message) {
    calls.push(message);
    return {dates:["2026-03-27","2026-03-28"],before:4,yesterday:6,difference:2};
  }};
  panel.render(sample("800","kWh"));
  assert.equal(calls.length, 0);
  const button = panel.shadowRoot.all().find(n=>n.textContent === "Freigeben und vergleichen");
  await button.onclick();
  assert.deepEqual(calls, [{type:"adaptive_home_intelligence/compare",entry:"one",
    source:"sensor.grid",unit:"kWh",allow_history:true}]);
  assert.ok(panel.shadowRoot.all().some(n=>n.textContent === "Differenz · 2 kWh"));
  panel.render([]);
  assert.equal(panel.results.size, 0);
  assert.ok(!panel.shadowRoot.all().some(n=>n.textContent === "sensor.grid"));
});
