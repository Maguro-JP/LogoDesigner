import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
const html = readFileSync(process.argv[2] || new URL("../index.html", import.meta.url), "utf8");
function studio(storage = new Map()) {
  const fields = new Map();
  const defaults = {text:"",shape:"circle",border:"double",color:"#c73e2c",background:"#ffffff",size:"512"};
  const get = id => {
    if (!fields.has(id)) fields.set(id, {value:defaults[id] ?? "", checked:false, handlers:{}, addEventListener(type,cb){this.handlers[type]=cb}});
    return fields.get(id);
  };
  vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], {
    document:{getElementById:get,querySelectorAll:()=>[]},
    localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)}
  });
  return {
    select(read) {
      const input = get("loadJson");
      input.files = [{text:read}];
      input.value = "selected";
      return input.handlers.change({target:input,currentTarget:input});
    },
    get, storage,
    saved: () => JSON.parse(storage.get("logodesigner.v1") ?? "null")?.brand,
  };
}
const spec = brand => JSON.stringify({brand});
function deferred() {
  let resolve, reject;
  const promise = new Promise((yes,no)=>{resolve=yes; reject=no});
  return {promise,resolve,reject};
}
test("遅い古い成功は最新版のフォーム・プレビュー・保存・入力状態を上書きしない",async()=>{
  const s=studio(), late=deferred();
  const a=s.select(()=>late.promise);
  await s.select(async()=>spec("新しい印"));
  const preview=s.get("preview").innerHTML;
  s.get("loadJson").value="later selection";
  late.resolve(spec("古い印"));
  await a;
  assert.equal(s.get("brand").value,"新しい印");
  assert.equal(s.saved(),"新しい印");
  assert.equal(s.get("preview").innerHTML,preview);
  assert.equal(s.get("loadJson").value,"later selection");
  assert.equal(studio(s.storage).get("brand").value,"新しい印");
});
test("古い失敗は最新版の成功表示を上書きしない",async()=>{
  const s=studio(), late=deferred();
  const a=s.select(()=>late.promise);
  await s.select(async()=>spec("新しい印"));
  late.reject(new Error("old read failed"));
  await a;
  assert.equal(s.get("status").textContent,"JSON を読み込みました。");
});
test("最新読込が失敗した後、古い成功に戻さない",async()=>{
  const s=studio(), late=deferred();
  const a=s.select(()=>late.promise);
  await s.select(async()=>"invalid json");
  const status=s.get("status").textContent;
  assert.match(status,/読み込めません/);
  late.resolve(spec("古い印"));
  await a;
  assert.equal(s.get("status").textContent,status);
  assert.notEqual(s.saved(),"古い印");
});
