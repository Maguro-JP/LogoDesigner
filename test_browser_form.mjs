import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const script = readFileSync(new URL("./index.html", import.meta.url), "utf8")
  .match(/<script>([\s\S]*?)<\/script>/)[1];

function app() {
  const nodes = new Map();
  const persisted = new Map();
  const downloads = [];
  const copied = [];
  const requests = [];
  const get = (id) => {
    if (!nodes.has(id)) {
      const handlers = new Map();
      const element = {
        value: "", checked: false, innerHTML: "", textContent: "",
        addEventListener: (event, fn) => handlers.set(event, fn),
        dispatch: (event) => handlers.get(event)?.({ target: element }),
      };
      nodes.set(id, element);
    }
    return nodes.get(id);
  };
  for (const [id, value] of Object.entries({
    brand: "Maguro", size: "512", shape: "circle", layout: "icon-top",
    style: "monogram", primary: "#2563eb", accent: "#f59e0b",
    background: "#ffffff", textColor: "#111827",
  })) get(id).value = value;
  vm.runInNewContext(script, {
    document: {
      getElementById: get, querySelectorAll: () => [],
      body: { appendChild() {} },
      createElement: (name) => {
        assert.equal(name, "a");
        return { click() { downloads.push(this.download); }, remove() {} };
      },
    },
    localStorage: { getItem: (key) => persisted.get(key), setItem: (key, value) => persisted.set(key, value) },
    navigator: { clipboard: { writeText: async (value) => copied.push(value) } },
    fetch: async (...args) => { requests.push(args); throw new Error("offline"); },
    Blob, URL, Image: class { constructor() { throw new Error("PNG render started"); } },
    setTimeout: () => {},
  });
  return { get, persisted, downloads, copied, requests };
}

test("invalid dimensions clear the preview and block SVG, PNG, JSON and clipboard", async () => {
  const { get, persisted, downloads, copied, requests } = app();
  for (const invalid of ["512.5", "", "127", "2049"]) {
    get("size").value = invalid;
    get("size").dispatch("input");
    assert.match(get("status").textContent, /128から2048の整数/);
    assert.equal(get("preview").innerHTML, "");
    assert.equal(JSON.parse(persisted.get("logodesigner.v1")).size, 512);
    for (const id of ["saveSvg", "exportPng", "saveJson", "copySvg"]) {
      await get(id).dispatch("click");
      assert.match(get("status").textContent, /128から2048の整数/);
    }
    assert.deepEqual([downloads, copied, requests], [[], [], []]);
  }
  get("size").value = "2048";
  get("size").dispatch("input");
  assert.match(get("preview").innerHTML, /viewBox="0 0 2048 2048"/);
  await get("saveSvg").dispatch("click");
  get("saveJson").dispatch("click");
  await get("copySvg").dispatch("click");
  assert.deepEqual(downloads, ["logo.svg", "logo.json"]);
  assert.equal(copied.length, 1);
  assert.equal(JSON.parse(requests[0][1].body).size, 2048);
});

test("JSON with an invalid size does not replace the last valid logo", async () => {
  const { get, persisted } = app();
  const preview = get("preview").innerHTML;
  for (const size of [512.5, 0, null, "512"]) {
    get("loadJson").files = [{ text: async () => JSON.stringify({ brand: "Not applied", size }) }];
    await get("loadJson").dispatch("change");
    assert.match(get("status").textContent, /JSON を読み込めませんでした.*128から2048の整数/);
    assert.equal(get("brand").value, "Maguro");
    assert.equal(get("preview").innerHTML, preview);
    assert.equal(JSON.parse(persisted.get("logodesigner.v1")).size, 512);
  }
  get("loadJson").files = [{ text: async () => JSON.stringify({ brand: "Imported", size: 128 }) }];
  await get("loadJson").dispatch("change");
  assert.match(get("status").textContent, /JSON を読み込みました/);
  assert.equal(get("brand").value, "Imported");
  assert.equal(JSON.parse(persisted.get("logodesigner.v1")).size, 128);
});
