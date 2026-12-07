// maker の IR（ontology.json）を OSDK の SDK 生成用 wire メタデータ（ontology-wire.json）に変換する。
//
//     node scripts/ir-to-wire.mjs ontology.json ontology-wire.json
//
// 変換は @osdk/generator-converters.ontologyir の OntologyIrToFullMetadataConverter で行う。
// ただしこれはローカル変換で、Foundry がサーバー側で計算する継承の閉包と interface 実装の対応を埋めない。
// ここで同じ計算を補う:
//   - interface: allExtendsInterfaces（推移閉包）、allProperties / allPropertiesV2 / allLinks（祖先の和）、
//     implementedByObjectTypes（祖先 interface も含めて実装する object）
//   - object: implementsInterfaces（自 interface + 祖先）、implementsInterfaces2 の property 対応
//     （IR の implementsInterfaces2.propertiesV2 = SPT -> 自 property。祖先へ同じ対応を広げる）、
//     sharedPropertyTypeMapping
import { readFileSync, writeFileSync } from "node:fs";
import { OntologyIrToFullMetadataConverter } from "@osdk/generator-converters.ontologyir";

const ir = JSON.parse(readFileSync(process.argv[2], "utf8")).ontology;
const md = OntologyIrToFullMetadataConverter.getFullMetadataFromIr(ir);
const ifaces = md.interfaceTypes;

const ancestorsMemo = new Map();
function ancestors(name, stack = new Set()) {
  if (ancestorsMemo.has(name)) return ancestorsMemo.get(name);
  if (stack.has(name)) throw new Error(`extends cycle at ${name}`);
  stack.add(name);
  const out = new Set();
  for (const p of ifaces[name].extendsInterfaces ?? []) {
    out.add(p);
    for (const a of ancestors(p, stack)) out.add(a);
  }
  stack.delete(name);
  const sorted = [...out].sort();
  ancestorsMemo.set(name, sorted);
  return sorted;
}

for (const [name, it] of Object.entries(ifaces)) {
  const chain = [...ancestors(name), name];
  it.allExtendsInterfaces = ancestors(name);
  it.allProperties = Object.assign({}, ...chain.map((n) => ifaces[n].properties ?? {}));
  it.allPropertiesV2 = Object.assign({}, ...chain.map((n) => ifaces[n].propertiesV2 ?? {}));
  it.allLinks = Object.assign({}, ...chain.map((n) => ifaces[n].links ?? {}));
  it.implementedByObjectTypes = [];
}

let mapped = 0;
for (const [objName, ot] of Object.entries(md.objectTypes)) {
  const irImpls = ir.objectTypes[objName].objectType.implementsInterfaces2 ?? [];
  const impls = {};
  const sptToProp = {};
  for (const impl of irImpls) {
    for (const [spt, v] of Object.entries(impl.propertiesV2 ?? {})) {
      if (v.type === "propertyTypeRid") sptToProp[spt] = v.propertyTypeRid;
    }
    for (const n of [impl.interfaceTypeApiName, ...ancestors(impl.interfaceTypeApiName)]) {
      impls[n] = true;
    }
  }
  ot.implementsInterfaces = Object.keys(impls).sort();
  ot.implementsInterfaces2 = {};
  for (const n of ot.implementsInterfaces) {
    const props = {};
    const propsV2 = {};
    for (const p of Object.keys(ifaces[n].allProperties)) {
      if (sptToProp[p] === undefined) continue;
      props[p] = sptToProp[p];
      propsV2[p] = { type: "localPropertyImplementation", propertyApiName: sptToProp[p] };
      mapped++;
    }
    ot.implementsInterfaces2[n] = { properties: props, propertiesV2: propsV2, links: {}, actionTypes: {} };
    ifaces[n].implementedByObjectTypes.push(objName);
  }
  ot.sharedPropertyTypeMapping = Object.fromEntries(Object.entries(sptToProp));
}
for (const it of Object.values(ifaces)) it.implementedByObjectTypes.sort();

writeFileSync(process.argv[3], JSON.stringify(md, null, 2));
console.log("objectTypes", Object.keys(md.objectTypes).length,
  "interfaceTypes", Object.keys(ifaces).length,
  "objectLinkSides", Object.values(md.objectTypes).reduce((n, o) => n + o.linkTypes.length, 0),
  "implements", Object.values(md.objectTypes).reduce((n, o) => n + o.implementsInterfaces.length, 0),
  "propertyMappings", mapped,
  "ThingInterface.implementedBy", ifaces.ThingInterface.implementedByObjectTypes.length);
