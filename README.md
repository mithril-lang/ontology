# DoDAF 2.02 DM2 vocabulary in Mithril

This repository is the Mithril source for a projection of the official DoDAF Meta-Model (DM2) 2.02. It covers the Data Dictionary terms and definitions, the supertype and tuple-place structure of the official Enterprise Architect model, and the dictionary's model-to-concept mapping. The ontology is [`ontology/dodaf-v2-02.mith`](ontology/dodaf-v2-02.mith) and the viewpoint/model catalog is [`ontology/dodaf-v2-02-views.edn`](ontology/dodaf-v2-02-views.edn). Both are generated from [`source/dm2-2.02.edn`](source/dm2-2.02.edn).

## Layers

The repository has one data source and two generated outputs:

| File | Role |
|---|---|
| [`source/dm2-2.02.edn`](source/dm2-2.02.edn) | Extract of the two official DoD files (data, committed) |
| [`scripts/gen-dm2.cljk`](scripts/gen-dm2.cljk) | Deterministic generator and checker |
| [`ontology/dodaf-v2-02.mith`](ontology/dodaf-v2-02.mith) | Mithril ontology (generated) |
| [`ontology/dodaf-v2-02-views.edn`](ontology/dodaf-v2-02-views.edn) | Viewpoint / model catalog (generated) |

### Turtle / JSON outputs (for non-Mithril consumers)

[`scripts/gen_dm2_ttl.py`](scripts/gen_dm2_ttl.py) derives the same axioms from the same source with the same IRIs, and writes them as plain OWL/SHACL Turtle and JSON. mithril-fund (TypeScript / Python / Iceberg) reads these instead of the `.mith` file.

| File | Role |
|---|---|
| [`ontology/dm2-2.02.ttl`](ontology/dm2-2.02.ttl) | OWL classes and object properties, subClassOf / subPropertyOf, domain / range, SHACL node shapes (generated) |
| [`ontology/dm2-2.02.json`](ontology/dm2-2.02.json) | The same content as JSON, plus `ideas_relations`, `ideas_kinds` and `resolutions` (generated) |

```bash
uv run scripts/gen_dm2_ttl.py          # regenerate
uv run scripts/gen_dm2_ttl.py --check  # exit 3 if the committed files are stale, 1 if a count check fails
```

The script checks the counts stated in this README (196 classes, 100 object properties, 205 sub-class edges, 103 sub-property edges, 86 domains, 88 ranges, 83 node shapes) and that no IRI is dangling.

### Palantir OSDK ontology-as-code (for Foundry / OSDK consumers)

[`scripts/gen_dm2_osdk.py`](scripts/gen_dm2_osdk.py) writes the same DM2 content as [Palantir OSDK ontology-as-code](https://palantir.github.io/osdk-ts/ontology-as-code.md) for `@osdk/maker`. It reuses the derivation and count checks of `scripts/gen_dm2_ttl.py`, so the IRIs, edges and places are the same.

| File | Role |
|---|---|
| [`osdk/.ontology/ontology.mts`](osdk/.ontology/ontology.mts) | `defineSharedPropertyType` / `defineInterface` / `defineObject` / `defineInterfaceLinkConstraint` / `defineLink` calls (generated) |
| [`osdk/package.json`](osdk/package.json) | Pins `@osdk/maker` 0.97.0 exactly (the maker CLI and IR are pre-1.0) |

```bash
uv run scripts/gen_dm2_osdk.py           # regenerate osdk/.ontology/ontology.mts
uv run scripts/gen_dm2_osdk.py --check   # exit 3 if the committed file is stale, 1 if a count check fails
cd osdk && pnpm install && pnpm run build # maker validates the definitions and writes osdk/ontology.json (IR, not committed)
```

Mapping (checked counts in parentheses):

- Each class (196, including external and punned Class facets) is an interface `<Class>Interface` and an object type `<Class>` that implements it. `rdfs:subClassOf` is the interface's `extends` (205).
- Every individual has three shared property types: `iri` (primary key), `name` (title) and an optional `description`. The roots of the class hierarchy (`Thing`, `WholePartType`) declare them; every other interface inherits them through `extends`.
- Each association with both places typed (83, the same set as the SHACL node shapes) is an interface link constraint from the domain interface to the range interface (`toMany`, `required: false`, so subclasses inherit it), and a many-to-many link type between the domain and range object types. The link is named after the association on the domain side and `<association>Inverse` on the range side. Domain is `place1Type` and range is `place2Type`, as above.
- `Property` is an OSDK reserved word, so its object type is `Dm2Property`; its display name and interface (`PropertyInterface`) keep the DM2 name. It is the only renamed term.

These are not in the OSDK definitions yet; they stay in the TTL/JSON only:

- `rdfs:subPropertyOf` (103 edges). OSDK link types have no supertype, so this has no native counterpart.
- The 17 associations without both places typed. An OSDK link needs both ends. A missing place could be given `Thing` (the OWL default) or taken from a super-association, but the source states neither, so nothing is invented here.
- `powertypeInstance` (106) and `typeInstance` (6). These relate classes to classes, and OSDK has no relation between object types or interfaces. Their instance-level reading (an `ActivityType` individual has `Activity` members) could be a link type between the two object types.
- The n-ary places (3). Object types have no datasource configured; `maker` gives each the default dataset datasource.

### Sources

Both files come from the DoD CIO [DM2 Data Dictionary and Model Files](https://dowcio.war.gov/Library/DoD-Architecture-Framework/dodaf20_logical/) page:

- `DM2_Data_Dictionary_and_Mappings_v202.xls`, SHA-256 `7ff87dd7db559c1402987674478f1204d54586fe4025dec96fcfe0631e8aec0e` ([url](https://dowcio.war.gov/Portals/0/Documents/DODAF/DM2_Data_Dictionary_and_Mappings_v202.xls)).
- `DM2_EA_v2.02.eap.zip`, SHA-256 `81617769195b6d5d5d7cda8fb3d40a8b6fdd03b14241fb9e122fddd7be480457`; inner `DM2_EA_v2.02.eap`, SHA-256 `4321f814fbf47ec84103cfccc5d162301b1993f723a11cdbfa77fddfbdc6034f` ([url](https://dowcio.war.gov/Portals/0/Documents/DODAF/DM2_EA_v2.02.eap.zip)). This is the official Sparx Enterprise Architect model; it was read with mdbtools (`mdb-export DM2_EA_v2.02.eap t_object` / `t_connector`).

The column-by-column extraction procedure is recorded under `:sources` in `source/dm2-2.02.edn`.

### 1. Terms and definitions (dictionary)

Every dictionary row marked `a. In Model` is included: 254 terms, with the official spelling and definition (column C; CRLF normalized to LF and surrounding whitespace trimmed). The dictionary's `Association?` flag decides whether a term is an OWL object property (81 terms) or a class (173 terms). Deleted, alias/composite and new dictionary-only entries are excluded. The `:id`, `:name` and `:description` of every in-model node are unchanged from the earlier term-only projection.

Names referenced by EA connectors but outside the in-model dictionary set are declared as external nodes (39: 20 classes, 19 properties; `:description` starts with `External to the DM2 in-model dictionary set.`). Three in-model associations also carry a Class facet on their property IRI (OWL punning): `TupleType` and `tuple`, which the EA model asserts as subtypes of the classes `Type` and `Thing`, and `WholePartType`, which is referenced as a place type.

### 2. Supertypes and tuple places (EA model)

The logical structure is taken from connectors in the EA model. It adds only what those connectors state:

- **Subtypes.** Every EA `Generalization` (IDEAS `superSubtype`) is expressed: between two classes as `:rdfs/sub-class-of`, otherwise as `:rdfs/sub-property-of`. This gives 205 class edges and 103 property edges, including all ends outside the in-model set. The dictionary spelling `superSubType` and the EA spelling `superSubtype` are normalized to the one concept (recorded under `:resolutions` in the view catalog). When a term has several supertypes, the value is a vector.
- **Tuple places.** DM2 associations are IDEAS tuple types whose places are typed by `place1Type` / `place2Type` connectors. **Convention used here: `:rdfs/domain` is the `place1Type` and `:rdfs/range` is the `place2Type`.** This is the IDEAS place order. It is not always the order that the association's English name suggests: for example, the EA gives `activityPerformedByPerformer` place1 `Performer` and place2 `Activity`. This gives 86 domains and 88 ranges.
- **SHACL.** Each association that has both places typed also gets a `shacl/node-shape` (IRI `https://mithril.fund/ontology/dm2/2.02/shapes#<association>`), 83 in total. It has `:sh/target-class` set to the place1 type and one property shape whose `:sh/path` is the association and whose `:sh/class` is the place2 type. No cardinality is asserted, because the EA model states none.
- **Instance links and n-ary places.** IDEAS `powertypeInstance` (106 pairs, e.g. `Activity` to `ActivityType`) and `typeInstance` (6 pairs) are triples in the TTL/JSON outputs under the `ideas:` namespace (`.../dm2/2.02/ideas#`), as are the `place3Type` (1) and `placeType` (2) places, which have no binary OWL counterpart. The Mithril form surface has no keys for custom predicates, so the `.mith` carries the RDFS backbone, domains/ranges and shapes, and the TTL/JSON carry these triples; the view catalog records both under `:resolutions`.

Only EA connectors with an empty (unnamed) end are unrepresentable and stay under `:axiom-gaps` in the view catalog: 3 `typeInstance` connectors and 1 tuple-place connector with no name. Nothing else is dropped.

### 3. View catalog (dictionary mapping)

`ontology/dodaf-v2-02-views.edn` contains the following:

- The 8 DoDAF viewpoints, with IRIs `https://mithril.fund/ontology/dm2/2.02/views#<Viewpoint>`: All, Capability, DataAndInformation, Operational, Project, Services, Standards, Systems. The names come from the [DoD CIO viewpoints page](https://dowcio.war.gov/Library/DoD-Architecture-Framework/dodaf20_viewpoints/).
- The 52 models, with IRIs `.../views#<Model-id>`, such as `#OV-4` and `#SvcV-10a`. Each model has the title and description from the dictionary header rows, its viewpoint, and `:concepts {term-IRI official-code}`.
- Per term: `:data-groups` (the dictionary's DM2 Submodel columns), `:ideas-kind` (the EA stereotype, for example `IDEAS:Powertype`) and the inverse `:models` map.

A consumer can label a page from `:title`. It can check that a view uses only its concepts by testing membership in that model's `:concepts`.

The mapping codes are `o`, `n`, `np`, `s`, `df`, `dfo`, `if` and `ifo`. They are kept verbatim. **The workbook publishes no legend for them, and none is assigned here.**

### Identity and conformance

DoD does not publish a stable public RDF namespace for DM2 terms. All IRIs here (`https://mithril.fund/ontology/dm2/2.02#`, `/shapes#`, `/views#` and `/ideas#`) are local identifiers, and must not be mistaken for DoD-issued IRIs. This repository is a machine-checkable projection of the DM2 2.02 terms, their supertype and tuple-place structure, the dictionary's model mapping, and the IDEAS instance links (`powertypeInstance`, `typeInstance`) and n-ary places — every EA connector with a named end is expressed somewhere. The IDEAS 4D extensional semantics themselves are a documented modeling convention, not axioms in OWL. It makes no DoDAF conformance claim: that also requires data exchange in accordance with the PES, which is not provided here.

## Regenerate and check

```sh
kbb --backend sci scripts/gen-dm2.cljk           # write both generated files
kbb --backend sci scripts/gen-dm2.cljk --check   # regenerate in memory and compare
```

`--check` exits non-zero and names the first file and line that differ. It also re-reads the files on disk and prints `SCANNED<TAB>name<TAB>n` counts, where a zero count fails. The counts cover classes (including external declarations and punned extra Class facets), properties, sub-class edges, domain/range pairs, shapes, viewpoints, models and descriptions equal to the source definition. The check also requires the following, and fails otherwise:

- No dangling IRIs: every IRI used by an axiom, shape or the view catalog is declared in the `.mith`.
- No IRI used as the wrong kind, for example a property used where a class is expected.
- Every name referenced by the EA source (edges, places, instance links, after spelling normalization) is declared in the `.mith` — as an in-model term or an external declaration — or recorded as an empty source name.
- Every external declaration has its marker in `:description`; the view catalog's `:resolutions` instance-link counts agree with the source.
- Acyclic `subClassOf` and `subPropertyOf` graphs.

`--check --root <dir>` checks a copy.

## Fund–Mithril mapping

DM2 2.02 has no in-model `Fund`, `Funding`, or `ResourceFlow` term. `Cost` is listed as an alias/composite, not as an in-model concept. The model therefore uses only these official DM2 concepts when describing the domain:

- Mithril work can be represented as a `Project`.
- A concrete funding action can be represented as an `Activity`.
- Resources consumed or produced by an activity use `Resource`, `activityConsumesResource`, and `activityProducesResource`.
- Cost is not a standalone DM2 class or relationship; a financial amount needs a domain-specific measurement mapping and source evidence.

This does not assert that a fund transfer occurred or that a monetary fund is a DM2 `Resource`. Those claims need an explicit domain classification and evidence. No Fund-specific DM2 terms are minted here.

## Compile

Compile with the Mithril compiler from [`mithril-lang/mithril`](https://github.com/mithril-lang/mithril). Run this from a mithril checkout, where `nbb.edn` supplies the classpath:

```sh
kbb --backend sci --classpath "$(kbb -Spath)" \
  bin/mithril.cljk compile-ontology <path-to>/ontology/dodaf-v2-02.mith
```

`source/dm2-2.02.edn` is the canonical source. Both files under `ontology/` are generated from it, so do not hand-edit them. Change the source or the generator, then regenerate.

Reference compile output (MITHRIL-2320): `graph-digest: sha256:ad939f2f7610da676bb23c3db09129f9260589a6a7efdca40de519c5d7d33bed`.
