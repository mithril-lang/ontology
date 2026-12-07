# /// script
# requires-python = ">=3.12"
# dependencies = ["edn-format>=0.7.5", "rdflib>=7.1"]
# ///
"""DM2 2.02 の source extract から Palantir OSDK ontology-as-code (@osdk/maker) の定義を生成する。

    uv run scripts/gen_dm2_osdk.py          # osdk/.ontology/ontology.mts を書く
    uv run scripts/gen_dm2_osdk.py --check  # 書かずに、生成結果が commit 済みのファイルと一致するかだけ見る

導出は scripts/gen_dm2_ttl.py の derive / build をそのまま使う（同じ source、同じ規則、同じ件数検査）。
TTL/JSON の OWL 公理を OSDK の語彙へ写す規則:

- 実体 = owl:Class（196）∪ owl:ObjectProperty（100）。punning の 3 件（TupleType / tuple / WholePartType）は
  1 つにまとめるので 293。IDEAS では関連（tuple type）も Thing の一種なので、関連も実体として持つ。
    -> interface `<Name>Interface`。rdfs:subClassOf と rdfs:subPropertyOf はどちらも `extends`（205 + 103）。
       上位の interface を問い合わせると、下位クラスの個体と下位関連の tuple が返る。
    -> object type `<Name>`。自分の interface を implements する。関連の object type は tuple を持つ。
    DM2 名が OSDK の予約語に当たる object type（Property の 1 件）は `Dm2<Name>` にする。
- 個体の識別と表示は shared property type `iri`（主キー）・`name`（タイトル）・`description`（任意）。
  extends の根は Thing だけで、Thing の interface が 3 つを宣言し、他は継承する。
- 関連ごとに:
    -> place link: tuple -> 各 place の個体。interface link constraint（`place1` / `place2` / `place3`、toOne）と
       one-to-many link（tuple object の `place1` などが外部キー）。
    -> 直接 link: place1 -> place2。interface link constraint（toMany）と many-to-many link。
       place1 側の名前は関連名、place2 側は `<関連名>Inverse`。
    place1Type = domain、place2Type = range（README の規約）。DM2 が型を述べない place は、その関連の
    IDEAS placeType があればそれ、なければ Thing（OWL の既定）で埋め、description に明記する（26 place）。
    constraint はすべて required: false。
- IDEAS powertypeInstance（106）/ typeInstance（6）は個体レベルの読みで many-to-many link にする:
  powertypeInstance(A, B) は B 個体が A 個体を members に持つ。A 側 `memberOf<B>`、B 側 `<A>Members`。

終了コード: 0 = 生成（または --check で一致）/ 1 = 件数・参照の検査に失敗 / 3 = --check で差分あり。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_dm2_ttl as ttl  # noqa: E402

ROOT = ttl.ROOT
OUT_MTS = ROOT / "osdk" / ".ontology" / "ontology.mts"

# README の OSDK 節が主張する件数。変わったら理由を README に書くこと。
EXPECTED = {
    "object_types": 293,  # クラス 196 + 関連 100 - punning 3
    "interfaces": 293,
    "interface_extends": 308,  # subClassOf 205 + subPropertyOf 103
    "interface_link_constraints": 301,  # place 201 + 直接 100
    "link_types": 413,  # place 201 + 直接 100 + IDEAS 112
    "filled_places": 26,
}

SPTS = ("iri", "name", "description")

# @osdk/maker の予約語（util/ApiNameValidator.js の RESERVED_KEYWORDS、大文字小文字を区別しない）。
# DM2 名がこれに当たる object type だけ `Dm2` を前置する。表示名は DM2 の綴りのまま。
RESERVED = {"ontology", "object", "property", "link", "relation", "rid", "primarykey", "typeid", "ontologyobject"}


def object_api_name(n: str) -> str:
    return "Dm2" + n if n.lower() in RESERVED else n


def s(x: str) -> str:
    """TS の文字列リテラル。JSON の文字列は JS の文字列リテラルとしても正しい。"""
    return json.dumps(x, ensure_ascii=False)


def local(iri: str) -> str:
    return iri.rsplit("#", 1)[1]


def topo(names: list[str], parents: dict[str, list[str]]) -> list[str]:
    """親を先に並べる。同順位は名前順（出力を決定的にするため）。"""
    out: list[str] = []
    seen: set[str] = set()

    def visit(n: str, stack: tuple[str, ...]) -> None:
        if n in seen:
            return
        if n in stack:
            raise ValueError(f"subClassOf cycle at {n}")
        for p in sorted(parents.get(n, [])):
            visit(p, stack + (n,))
        seen.add(n)
        out.append(n)

    for n in sorted(names):
        visit(n, ())
    return out


def render(src: dict, doc: dict) -> tuple[str, dict, list[str]]:
    terms = {t["name"]: t for t in src["terms"]}

    def definition(name: str) -> str:
        if name in terms:
            return terms[name]["definition"]
        return ("External to the DM2 in-model dictionary set; referenced by EA connectors. "
                "Kept so every EA connector is expressed instead of dropped.")

    classes = {c["name"]: c for c in doc["classes"]}
    props = {p["name"]: p for p in doc["properties"]}
    # 実体 = クラス ∪ 関連。punning（TupleType / tuple / WholePartType）は 1 つの実体にまとめる。
    entities = sorted(set(classes) | set(props))
    parents: dict[str, list[str]] = {}
    for n in entities:
        ps = [local(x) for x in classes[n]["sub_class_of"]] if n in classes else []
        ps += [local(x) for x in props[n]["sub_property_of"]] if n in props else []
        parents[n] = list(dict.fromkeys(ps))
    order = topo(entities, parents)
    errors: list[str] = []
    for n in entities:
        if sum(1 for m in entities if m.lower() == n.lower()) > 1:
            errors.append(f"case-insensitive name clash on {n}")

    place_type = {local(a): local(b) for a, b in doc["ideas_relations"]["place"]}
    place3 = {local(a): local(b) for a, b in doc["ideas_relations"]["place3"]}

    def places(n: str) -> list[tuple[str, str, bool]]:
        """(place 名, 型, 補ったか)。欠けた place は IDEAS placeType、なければ Thing（OWL の既定）。"""
        p = props[n]
        fill = place_type.get(n, "Thing")
        out = [("place1", local(p["domain"]) if p["domain"] else fill, not p["domain"]),
               ("place2", local(p["range"]) if p["range"] else fill, not p["range"])]
        if n in place3:
            out.append(("place3", place3[n], False))
        return out

    def obj_var(n: str) -> str:
        return f"o_{n}"

    def if_var(n: str) -> str:
        return f"i_{n}"

    def uf(x: str) -> str:
        return x[:1].upper() + x[1:]

    side_names: dict[str, set[str]] = {n: set(SPTS) | {"place1", "place2", "place3"} for n in entities}

    def claim(obj: str, side: str) -> None:
        if side in side_names[obj]:
            errors.append(f"link side name {side} collides on {obj}")
        side_names[obj].add(side)

    L: list[str] = []
    w = L.append
    w("// GENERATED by scripts/gen_dm2_osdk.py from source/dm2-2.02.edn. Do not edit by hand.")
    w("// DoDAF 2.02 DM2 as Palantir OSDK ontology-as-code (@osdk/maker).")
    w("// Build the ontology IR with: (cd osdk && pnpm run build)")
    w("")
    w("import {")
    w("  defineInterface,")
    w("  defineInterfaceLinkConstraint,")
    w("  defineLink,")
    w("  defineObject,")
    w("  defineSharedPropertyType,")
    w('} from "@osdk/maker";')
    w("")
    w(f"export const DM2_VERSION = {s(doc['dm2_version'])};")
    w(f"export const DM2_BASE = {s(doc['base'])};")
    w("")
    w("// --- Shared property types: identity and display of a DM2 individual.")
    for api, disp, desc in (
        ("iri", "IRI", "IRI that identifies this DM2 individual. Primary key."),
        ("name", "Name", "Human-readable name of this DM2 individual."),
        ("description", "Description", "Free-text description of this DM2 individual."),
    ):
        w(f"export const {api} = defineSharedPropertyType({{")
        w(f'  apiName: "{api}",')
        w('  type: "string",')
        w(f'  displayName: "{disp}",')
        w(f"  description: {s(desc)},")
        w("});")
    w("")

    # --- Interfaces.
    w("// --- Interfaces: one per DM2 class and one per association (an IDEAS tuple type).")
    w("// rdfs:subClassOf and rdfs:subPropertyOf are both `extends`, so querying an interface")
    w("// returns the individuals of every subclass, and the tuples of every sub-association.")
    n_extends = 0
    for n in order:
        ps = parents[n]
        w(f"export const {if_var(n)} = defineInterface({{")
        w(f"  apiName: {s(n + 'Interface')},")
        w(f"  displayName: {s(n)},")
        w(f"  description: {s(definition(n))},")
        if ps:
            n_extends += len(ps)
            if len(ps) == 1:
                w(f"  extends: {if_var(ps[0])},")
            else:
                w(f"  extends: [{', '.join(if_var(p) for p in ps)}],")
            w("  properties: {},")
        else:
            w("  properties: {")
            w("    iri: { sharedPropertyType: iri, required: true },")
            w("    name: { sharedPropertyType: name, required: true },")
            w("    description: { sharedPropertyType: description, required: false },")
            w("  },")
        w("});")
    w("")

    # --- Object types.
    w("// --- Object types: one per DM2 class and association, implementing its own interface.")
    w("// An association's object type holds its tuples; place1/place2(/place3) are the IRIs of")
    w("// the individuals in each place (foreign keys of the place links below).")
    for n in entities:
        w(f"export const {obj_var(n)} = defineObject({{")
        w(f"  apiName: {s(object_api_name(n))},")
        w(f"  displayName: {s(n)},")
        w(f"  pluralDisplayName: {s(n)},")
        w(f"  description: {s(definition(n))},")
        w('  primaryKeyPropertyApiName: "iri",')
        w('  titlePropertyApiName: "name",')
        w("  properties: {")
        w('    iri: { type: "string", sharedPropertyType: iri, displayName: "IRI" },')
        w('    name: { type: "string", sharedPropertyType: name, displayName: "Name" },')
        w('    description: { type: "string", sharedPropertyType: description, displayName: "Description" },')
        if n in props:
            for pl, ty, _ in places(n):
                w(f'    {pl}: {{ type: "string", displayName: {s(uf(pl))}, description: {s(f"IRI of the {ty} in {pl} of this {n} tuple.")} }},')
        w("  },")
        w("  implementsInterfaces: [")
        w("    {")
        w(f"      implements: {if_var(n)},")
        w("      propertyMapping: [")
        for p in SPTS:
            w(f'        {{ interfaceProperty: "{p}", mapsTo: "{p}" }},')
        w("      ],")
        w("    },")
        w("  ],")
        w("});")
    w("")

    # --- Associations.
    n_constraints = n_direct = n_place = n_filled = 0
    w("// --- Associations. For each one:")
    w("//   * place links: tuple -> the individual in each place (interface constraint + one-to-many link);")
    w("//   * a direct link place1 -> place2 (interface constraint + many-to-many link), for traversal.")
    w("// place1Type = domain, place2Type = range. A place the DM2 does not type is filled with the")
    w("// association's IDEAS placeType if stated, otherwise Thing (the OWL default); see the description.")
    for n in sorted(props):
        pls = places(n)
        filled = [pl for pl, _, f in pls if f]
        n_filled += len(filled)
        note = "" if not filled else (
            f" [OSDK: {', '.join(filled)} not typed in DM2; "
            f"filled with {pls[0][1] if 'place1' in filled else pls[1][1]}.]")
        desc = definition(n) + note
        for pl, ty, _ in pls:
            w(f"export const c_{n}_{pl} = defineInterfaceLinkConstraint({{")
            w(f"  apiName: {s(pl)},")
            w(f"  from: {if_var(n)},")
            w(f"  toOne: {if_var(ty)},")
            w(f"  displayName: {s(uf(pl))},")
            w(f"  description: {s(f'The {ty} in {pl} of a {n} tuple.')},")
            w("  required: false,")
            w("});")
            side = f"{n}As{uf(pl)}"
            claim(ty, side)
            w(f"export const l_{n}_{pl} = defineLink({{")
            w(f"  apiName: {s(n + uf(pl))},")
            w(f"  description: {s(f'The {ty} in {pl} of a {n} tuple.')},")
            w(f"  one: {{ object: {obj_var(ty)}, metadata: {{ apiName: {s(side)}, displayName: {s(side)} }} }},")
            w(f'  toMany: {{ object: {obj_var(n)}, metadata: {{ apiName: "{pl}", displayName: {s(uf(pl))} }} }},')
            w(f'  manyForeignKeyProperty: "{pl}",')
            w("});")
            n_constraints += 1
            n_place += 1
        d, r = pls[0][1], pls[1][1]
        inv = n + "Inverse"
        claim(d, n)
        claim(r, inv)
        w(f"export const c_{n} = defineInterfaceLinkConstraint({{")
        w(f"  apiName: {s(n)},")
        w(f"  from: {if_var(d)},")
        w(f"  toMany: {if_var(r)},")
        w(f"  displayName: {s(n)},")
        w(f"  description: {s(desc)},")
        w("  required: false,")
        w("});")
        w(f"export const l_{n} = defineLink({{")
        w(f"  apiName: {s(n)},")
        w(f"  description: {s(desc)},")
        w(f"  many: {{ object: {obj_var(d)}, metadata: {{ apiName: {s(n)}, displayName: {s(n)} }} }},")
        w(f"  toMany: {{ object: {obj_var(r)}, metadata: {{ apiName: {s(inv)}, displayName: {s(inv)} }} }},")
        w("});")
        n_constraints += 1
        n_direct += 1
    w("")

    # --- IDEAS instance links.
    w("// --- IDEAS powertypeInstance / typeInstance, read at instance level:")
    w("// powertypeInstance(A, B): B is the powertype of A, so a B individual has A members.")
    w("// typeInstance(A, B): A is an instance of B, so an A individual is a member of a B individual.")
    n_ideas = 0
    for rel, key, gloss in (
        ("powertypeInstance", "powertype_instance", "{b} is the powertype of {a}; a {b} individual has {a} members."),
        ("typeInstance", "type_instance", "{a} is an instance of {b}; a {a} individual is a member of a {b} individual."),
    ):
        for ai, bi in doc["ideas_relations"][key]:
            a, b = local(ai), local(bi)
            sa, sb = f"memberOf{uf(b)}", f"{a}Members"
            claim(a, sa)
            claim(b, sb)
            w(f"export const x_{rel}_{a}_{b} = defineLink({{")
            w(f"  apiName: {s(rel + uf(a) + uf(b))},")
            w(f"  description: {s(f'IDEAS {rel}: ' + gloss.format(a=a, b=b))},")
            w(f"  many: {{ object: {obj_var(a)}, metadata: {{ apiName: {s(sa)}, displayName: {s(sa)} }} }},")
            w(f"  toMany: {{ object: {obj_var(b)}, metadata: {{ apiName: {s(sb)}, displayName: {s(sb)} }} }},")
            w("});")
            n_ideas += 1

    counts = {
        "object_types": len(entities),
        "interfaces": len(entities),
        "interface_extends": n_extends,
        "interface_link_constraints": n_constraints,
        "link_types": n_place + n_direct + n_ideas,
        "place_links": n_place,
        "direct_links": n_direct,
        "ideas_links": n_ideas,
        "filled_places": n_filled,
    }
    expected_extends = (sum(len(c["sub_class_of"]) for c in classes.values())
                        + sum(len(p["sub_property_of"]) for p in props.values()))
    if n_extends != expected_extends:
        errors.append(f"extends {n_extends} != subClassOf + subPropertyOf {expected_extends}")
    renamed = sorted(n for n in entities if object_api_name(n) != n)
    print(f"RENAMED\t{len(renamed)}\t{' '.join(f'{n}->{object_api_name(n)}' for n in renamed)}")
    for k, v in counts.items():
        print(f"COUNT\t{k}\t{v}")
    errors += [f"{k}: {counts[k]} != expected {EXPECTED[k]}" for k in EXPECTED if counts[k] != EXPECTED[k]]
    return "\n".join(L) + "\n", counts, errors


def main(argv: list[str]) -> int:
    src = ttl.load_source()
    ax = ttl.derive(src)
    _, doc = ttl.build(src, ax)
    errors = ttl.check(ax, doc)
    body, _, more = render(src, doc)
    errors += more
    if errors:
        for e in errors:
            print(f"FAIL\t{e}", file=sys.stderr)
        return 1
    if "--check" in argv:
        if not OUT_MTS.exists() or OUT_MTS.read_text(encoding="utf-8") != body:
            print(f"STALE\t{OUT_MTS.relative_to(ROOT)}", file=sys.stderr)
            return 3
        return 0
    OUT_MTS.parent.mkdir(parents=True, exist_ok=True)
    OUT_MTS.write_text(body, encoding="utf-8")
    print(f"WROTE\t{OUT_MTS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
