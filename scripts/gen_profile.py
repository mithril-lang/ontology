# /// script
# requires-python = ">=3.12"
# dependencies = ["edn-format>=0.7.5", "rdflib>=7.1", "pyshacl>=0.29"]
# ///
"""Generate a DM2 profile (vocabulary, SHACL shapes, mapping, view catalog) from source/profiles/<name>.edn.

    uv run scripts/gen_profile.py                       # write ontology/profiles/linear-projects.*
    uv run scripts/gen_profile.py --check               # write nothing; compare, then validate the fixtures
    uv run scripts/gen_profile.py --profile <name>      # another profile (default linear-projects)

Checks, in both modes:
- every dm2: term the profile names exists in ontology/dm2-2.02.json (class or property);
- every lp: term used by a link, shape or data property is declared by an object or link;
- every view block's concepts are in the :concepts of each of its DoDAF models (ontology/dodaf-v2-02-views.edn).

--check also validates tests/profiles/<name>/*.ttl with pyshacl. A fixture's first line
`# expect: <ShapeId> ...` lists the shapes it must violate; `# expect: conforms` means none.

Exit codes: 0 ok / 1 a term, view or fixture check failed / 3 --check found a stale generated file.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import edn_format
from rdflib import OWL, RDF, RDFS, SH, XSD, BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection

ROOT = Path(__file__).resolve().parent.parent
DM2_JSON = ROOT / "ontology" / "dm2-2.02.json"
VIEWS_EDN = ROOT / "ontology" / "dodaf-v2-02-views.edn"
DM2_BASE = "https://mithril.fund/ontology/dm2/2.02"
DM2 = Namespace(DM2_BASE + "#")


def plain(x):
    """edn_format values -> plain Python (keywords become their name without ':')."""
    if isinstance(x, edn_format.Keyword):
        return x.name
    if isinstance(x, (edn_format.ImmutableDict, dict)):
        return {plain(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, edn_format.ImmutableList)):
        return [plain(v) for v in x]
    return x


class Profile:
    def __init__(self, name: str):
        self.name = name
        self.src = plain(edn_format.loads((ROOT / "source" / "profiles" / f"{name}.edn").read_text()))
        self.LP = Namespace(self.src["profile/namespace"])
        self.LPS = Namespace(self.src["profile/shapes-namespace"])
        self.errors: list[str] = []
        dm2 = json.loads(DM2_JSON.read_text())
        self.dm2_terms = {c["name"] for c in dm2["classes"]} | {p["name"] for p in dm2["properties"]}
        self.lp_terms = {o["term"].split(":", 1)[1] for o in self.src["objects"]}
        self.lp_terms |= {l["predicate"].split(":", 1)[1] for l in self.src["links"] if l["predicate"].startswith("lp:")}
        self.lp_terms |= {d["term"].split(":", 1)[1] for d in self.src.get("data-properties", [])}

    def iri(self, curie: str) -> URIRef:
        prefix, local = curie.split(":", 1)
        if prefix == "dm2":
            if local not in self.dm2_terms:
                self.errors.append(f"unknown DM2 term {curie}")
            return DM2[local]
        if prefix == "lp":
            if local not in self.lp_terms:
                self.errors.append(f"undeclared profile term {curie}")
            return self.LP[local]
        self.errors.append(f"unknown prefix in {curie}")
        return URIRef(curie)

    # ---- vocabulary -------------------------------------------------------------------------
    def vocabulary(self) -> Graph:
        g = Graph()
        g.bind("dm2", DM2); g.bind("lp", self.LP); g.bind("owl", OWL)
        onto = URIRef(self.src["profile/namespace"].rstrip("#"))
        g.add((onto, RDF.type, OWL.Ontology))
        g.add((onto, OWL.versionInfo, Literal(self.src["profile/version"])))
        g.add((onto, OWL.imports, URIRef(DM2_BASE)))
        for o in self.src["objects"]:
            t = self.iri(o["term"])
            g.add((t, RDF.type, OWL.Class))
            g.add((t, RDFS.subClassOf, self.iri(o["dm2"])))
            g.add((t, RDFS.label, Literal(o["linear"])))
            g.add((t, RDFS.comment, Literal(o["reason"])))
        for l in self.src["links"]:
            if l["predicate"].startswith("lp:"):
                p = self.iri(l["predicate"])
                g.add((p, RDF.type, OWL.ObjectProperty))
                g.add((p, RDFS.domain, self.iri(l["domain"])))
                g.add((p, RDFS.range, self.iri(l["range"])))
                g.add((p, RDFS.label, Literal(l["linear"])))
                g.add((p, RDFS.comment, Literal(l["reason"])))
        for d in self.src.get("data-properties", []):
            p = self.iri(d["term"])
            g.add((p, RDF.type, OWL.DatatypeProperty))
            g.add((p, RDFS.domain, self.iri(d["domain"])))
            g.add((p, RDFS.range, XSD.string))
            g.add((p, RDFS.label, Literal(d["linear"])))
        return g

    # ---- shapes -----------------------------------------------------------------------------
    def shapes(self) -> Graph:
        g = Graph()
        g.bind("dm2", DM2); g.bind("lp", self.LP); g.bind("lps", self.LPS); g.bind("sh", SH)
        decl_node = URIRef(self.src["profile/shapes-namespace"].rstrip("#"))
        g.add((decl_node, RDF.type, OWL.Ontology))
        for prefix, ns in (("dm2", str(DM2)), ("lp", str(self.LP))):
            d = BNode(f"decl{prefix}")
            g.add((decl_node, SH.declare, d))
            g.add((d, SH.prefix, Literal(prefix)))
            g.add((d, SH.namespace, Literal(ns, datatype=XSD.anyURI)))

        def path(s):
            if "inverse-path" in s:
                b = BNode(f"{s['id']}-path")
                g.add((b, SH.inversePath, self.iri(s["inverse-path"])))
                return b
            return self.iri(s["path"])

        for s in self.src["shapes"]:
            node = self.LPS[s["id"]]
            g.add((node, RDF.type, SH.NodeShape))
            g.add((node, SH.targetClass, self.iri(s["target"])))
            g.add((node, SH.message, Literal(s["message"])))
            if s["kind"] == "sparql":
                c = BNode(f"{s['id']}-sparql")
                g.add((node, SH.sparql, c))
                g.add((c, SH.prefixes, decl_node))
                g.add((c, SH.select, Literal(s["select"])))
                g.add((c, SH.message, Literal(s["message"])))
                continue
            ps = BNode(f"{s['id']}-property")
            g.add((node, SH.property, ps))
            g.add((ps, SH.path, path(s)))
            g.add((ps, SH.message, Literal(s["message"])))
            if s["kind"] == "class":
                g.add((ps, SH["class"], self.iri(s["class"])))
            elif s["kind"] == "qualified":
                q = BNode(f"{s['id']}-qualified")
                g.add((q, SH["class"], self.iri(s["class"])))
                g.add((ps, SH.qualifiedValueShape, q))
                g.add((ps, SH.qualifiedMinCount, Literal(s["min"])))
                g.add((ps, SH.qualifiedMaxCount, Literal(s["max"])))
            else:
                self.errors.append(f"shape {s['id']}: unknown kind {s['kind']}")
        for d in self.src.get("data-properties", []):
            node = self.LPS[d["term"].split(":", 1)[1] + "Values"]
            g.add((node, RDF.type, SH.NodeShape))
            g.add((node, SH.targetClass, self.iri(d["domain"])))
            ps = BNode(f"{d['term']}-values")
            g.add((node, SH.property, ps))
            g.add((ps, SH.path, self.iri(d["term"])))
            g.add((ps, SH.maxCount, Literal(1)))
            lst = BNode(f"{d['term']}-list")
            Collection(g, lst, [Literal(v) for v in d["values"]])
            g.add((ps, SH["in"], lst))
        return g

    # ---- mapping (workspace-ontology-profile-mapping-v1) -------------------------------------
    def mapping(self) -> dict:
        objects = [{
            "id": o["id"], "family": o["family"], "kind": "concrete",
            "targetType": str(self.iri(o["term"])), "parentType": str(self.iri(o["dm2"])),
            "dm2Parent": str(self.iri(o["dm2"])), "reason": o["reason"],
        } for o in self.src["objects"]]
        links = []
        for l in self.src["links"]:
            pred = self.iri(l["predicate"])
            dm2_parent = None if l["predicate"].startswith("lp:") else str(pred)
            links.append({
                "id": l["id"], "family": l["family"], "targetPredicate": str(pred), "parentType": str(pred),
                "domain": str(self.iri(l["domain"])), "range": str(self.iri(l["range"])),
                "dm2Parent": dm2_parent, "reason": l["reason"],
            })
        return {"schemaVersion": 1, "profileId": self.src["profile/id"], "profileVersion": self.src["profile/version"],
                "objects": objects, "links": links, "connectors": []}

    # ---- views ------------------------------------------------------------------------------
    def views(self) -> dict:
        catalog = plain(edn_format.loads(VIEWS_EDN.read_text()))
        models = {m["id"]: m for m in catalog["models"]}
        out = []
        for v in self.src["views"]:
            concepts = [str(self.iri(c)) for c in v["concepts"]]
            for mid in v["models"]:
                m = models.get(mid)
                if m is None:
                    self.errors.append(f"view {v['id']}: unknown DoDAF model {mid}")
                    continue
                missing = [c for c in concepts if c not in m["concepts"]]
                if missing:
                    self.errors.append(f"view {v['id']}: not in {mid}: {', '.join(c.split('#')[-1] for c in missing)}")
            out.append({"id": v["id"], "title": v["title"],
                        "models": [{"id": mid, "iri": models[mid]["iri"], "title": models[mid]["title"]} for mid in v["models"] if mid in models],
                        "concepts": concepts})
        terms = [{"id": o["id"], "linear": o["linear"], "term": str(self.iri(o["term"])), "dm2": str(self.iri(o["dm2"]))} for o in self.src["objects"]]
        terms += [{"id": l["id"], "linear": l["linear"], "term": str(self.iri(l["predicate"])), "dm2": None if l["predicate"].startswith("lp:") else str(self.iri(l["predicate"]))} for l in self.src["links"]]
        return {"profileId": self.src["profile/id"], "profileVersion": self.src["profile/version"], "dm2Version": self.src["dm2/version"],
                "generatedFrom": f"source/profiles/{self.name}.edn", "terms": terms, "views": out}

    def outputs(self) -> dict[Path, str]:
        base = ROOT / "ontology" / "profiles"
        header = f"# Generated by scripts/gen_profile.py from source/profiles/{self.name}.edn. Do not edit.\n"
        return {
            base / f"{self.name}.vocabulary.ttl": header + self.vocabulary().serialize(format="turtle"),
            base / f"{self.name}.shapes.ttl": header + self.shapes().serialize(format="turtle"),
            base / f"{self.name}.mapping.json": json.dumps(self.mapping(), indent=2, ensure_ascii=False) + "\n",
            base / f"{self.name}.views.json": json.dumps(self.views(), indent=2, ensure_ascii=False) + "\n",
        }


def violated(data_path: Path, shapes_text: str, vocab_text: str) -> set[str]:
    """The ids of the profile shapes the fixture violates."""
    from pyshacl import validate
    data = Graph().parse(data_path, format="turtle")
    data.parse(data=vocab_text, format="turtle")
    shapes = Graph().parse(data=shapes_text, format="turtle")
    _, report, _ = validate(data, shacl_graph=shapes, inference="rdfs", advanced=True)
    out = set()
    for r in report.subjects(RDF.type, SH.ValidationResult):
        src = report.value(r, SH.sourceShape)
        # A property constraint reports its property shape (a blank node); name it by its node shape.
        node = src if isinstance(src, URIRef) else next(iter(shapes.subjects(SH.property, src)), src)
        out.add(str(node).split("#")[-1])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="linear-projects")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    prof = Profile(a.profile)
    outputs = prof.outputs()
    if prof.errors:
        for e in sorted(set(prof.errors)):
            print(f"ERROR\t{e}", file=sys.stderr)
        return 1
    if not a.check:
        for path, text in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            print(f"WROTE\t{path.relative_to(ROOT)}")
        return 0
    stale = [p for p, t in outputs.items() if not p.exists() or p.read_text() != t]
    for p in stale:
        print(f"STALE\t{p.relative_to(ROOT)}", file=sys.stderr)
    fixtures = sorted((ROOT / "tests" / "profiles" / a.profile).glob("*.ttl"))
    if not fixtures:
        print(f"ERROR\tno fixtures in tests/profiles/{a.profile}", file=sys.stderr)
        return 1
    base = ROOT / "ontology" / "profiles"
    shapes_text = outputs[base / f"{a.profile}.shapes.ttl"]
    vocab_text = outputs[base / f"{a.profile}.vocabulary.ttl"]
    failed = 0
    for f in fixtures:
        m = re.match(r"#\s*expect:\s*(.*)", f.read_text().splitlines()[0])
        expect = set() if not m or m.group(1).strip() == "conforms" else set(m.group(1).split())
        got = violated(f, shapes_text, vocab_text)
        ok = got == expect
        failed += not ok
        print(f"{'OK' if ok else 'FAIL'}\t{f.relative_to(ROOT)}\texpect={sorted(expect) or 'conforms'}\tgot={sorted(got) or 'conforms'}")
    print(f"SCANNED\tobjects\t{len(prof.src['objects'])}\nSCANNED\tlinks\t{len(prof.src['links'])}\nSCANNED\tshapes\t{len(prof.src['shapes'])}\nSCANNED\tviews\t{len(prof.src['views'])}")
    if failed:
        return 1
    return 3 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
