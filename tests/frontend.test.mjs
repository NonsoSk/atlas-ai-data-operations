import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import ts from 'typescript';
import vm from 'node:vm';
import {createRequire} from 'node:module';
const source=fs.readFileSync(new URL('../web/src/shared.tsx',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022}}).outputText;
const exports={};let blob;const ctx={exports,require:createRequire(import.meta.url),Blob,URL:{createObjectURL(v){blob=v;return 'blob:test'},revokeObjectURL(){}},document:{createElement(){return{click(){}}}},setTimeout(){}};
vm.runInNewContext(js,ctx);
test('renders missing denominators and formats numerical values',()=>{assert.equal(exports.value(null),'—');assert.equal(exports.value(50000),'50,000');assert.equal(exports.money(375000),'$375,000');});
test('export quotes delimiters and neutralizes formula-like cells',async()=>{exports.csvDownload('data.csv',[{evidence:'=SUM(A1:A2)',label:'One, "two"'}]);assert.equal(await blob.text(),'"evidence","label"\r\n"\'=SUM(A1:A2)","One, ""two"""');});
test('preserves signed numbers, structured values and columns introduced on later rows',async()=>{
  exports.csvDownload('financial.csv',[{cost:-125,source:{cell:'C4'}},{note:'later'}]);
  assert.equal(await blob.text(),'"cost","source","note"\r\n"-125","{""cell"":""C4""}",""\r\n"","","later"');
});
