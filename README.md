# DoDAF 2.02 DM2 vocabulary in Mithril

<!-- ontology-document: doc-readme -->

This repository is the Mithril source for a projection of the official DoDAF Meta-Model (DM2) 2.02. It covers the Data Dictionary terms and definitions, the supertype and tuple-place structure of the official Enterprise Architect model, and the dictionary's model-to-concept mapping. The ontology is [`ontology/dodaf-v2-02.mith`](ontology/dodaf-v2-02.mith) and the viewpoint/model catalog is [`ontology/dodaf-v2-02-views.edn`](ontology/dodaf-v2-02-views.edn). Both are generated from [`source/dm2-2.02.edn`](source/dm2-2.02.edn).

## Layers

The repository has one data source and one generator per consumer. [`scripts/gen-dm2.cljk`](scripts/gen-dm2.cljk) writes the Mithril outputs below; the Turtle/JSON and OSDK outputs follow in their own sections.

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
pnpm run typecheck                         # tsc --noEmit over osdk/.ontology/*.mts (osdk/tsconfig.json)
```

Mapping (checked counts in parentheses):

- **Entities.** Every class (196) and every association (100) is an entity; the three punned terms (`TupleType`, `tuple`, `WholePartType`) are one entity each, so there are 293. IDEAS treats an association as a tuple type, a kind of `Thing`, so associations get the same treatment as classes. Each entity is an interface `<Name>Interface` and an object type `<Name>` that implements it. An association's object type holds its tuples.
- **Hierarchy.** `rdfs:subClassOf` and `rdfs:subPropertyOf` are both the interface's `extends` (205 + 103 = 308). Querying an interface returns the individuals of every subclass, and the tuples of every sub-association: querying `WholePartTypeInterface` also returns `activityPartOfCapability` tuples. Both hierarchies end at `Thing`, which declares the shared property types `iri` (primary key), `name` (title) and an optional `description`; every other interface inherits them.
- **Places.** Each association has place links from its tuple to the individual in each place: an interface link constraint `place1` / `place2` (and `place3` for `associationOfInformation`), `toOne`, and a one-to-many link type whose foreign key is the tuple object's `place1` / `place2` / `place3` property (201). Domain is `place1Type` and range is `place2Type`, as above.
- **Direct links.** Each association is also a link from place1 to place2, for traversal without going through tuples: an interface link constraint (`toMany`) and a many-to-many link type, named after the association on the place1 side and `<association>Inverse` on the place2 side (100).
- **Untyped places.** Where the DM2 does not type a place, it is filled with the association's IDEAS `placeType` when one is stated (`TupleType` → `Type`, `tuple` → `Thing`), otherwise with `Thing`, the OWL default. The filled places (26) say so in the link description.
- **IDEAS instance links.** `powertypeInstance` (106) and `typeInstance` (6) relate classes to classes, and OSDK has no relation between types, so they are read at instance level as many-to-many link types: for `powertypeInstance(Activity, ActivityType)`, an `ActivityType` individual has `Activity` members (`Activity.memberOfActivityType`, `ActivityType.ActivityMembers`).
- All interface link constraints are `required: false`. A sub-association's interface restates `place1` / `place2` with its narrower place types; `maker` accepts this, but it has not been tried on a Foundry install.
- `Property` is an OSDK reserved word, so its object type is `Dm2Property`; its display name and interface (`PropertyInterface`) keep the DM2 name. It is the only renamed term.

In all, 293 object types, 293 interfaces, 301 interface link constraints and 413 link types (201 place, 100 direct, 112 IDEAS). Object types have no datasource configured; `maker` gives each the default dataset datasource. Only the EA connectors with an empty end (see above) are not expressed.

#### OSDK TypeScript SDK (local generation)

`pnpm run sdk` in `osdk/` builds a TypeScript OSDK client SDK from these definitions without a Foundry stack. It writes `osdk/sdk/`, which is not committed:

```bash
cd osdk && pnpm install
pnpm run sdk            # maker -> scripts/ir-to-wire.mjs -> osdk unstable typescript generate
pnpm run sdk:typecheck  # tsc over the generated SDK and examples/sdk-usage.ts
```

`scripts/ir-to-wire.mjs` converts the `maker` IR to the wire metadata that `@osdk/cli` reads, with `OntologyIrToFullMetadataConverter` from `@osdk/generator-converters.ontologyir`. That converter is local and does not fill in what a Foundry stack computes on the server, so the script adds it:

- For each interface: all its ancestors (`allExtendsInterfaces`), the properties and links it inherits (`allProperties`, `allPropertiesV2`, `allLinks`), and every object type that implements it directly or through a sub-interface (`implementedByObjectTypes`).
- For each object type: its own interface and all that interface's ancestors (`implementsInterfaces`), and the mapping from each interface property to the object's property (`implementsInterfaces2`), taken from the `maker` IR.

Without these, a sub-interface such as `ActivityInterface` has no properties in the SDK, and object types implement no interfaces. [`examples/sdk-usage.ts`](osdk/examples/sdk-usage.ts) shows an interface query that returns the tuples of every sub-association (`WholePartTypeInterface`), place links, direct links and IDEAS membership links. It is typechecked only; it has not been run against a Foundry stack. `--asPackage` is not used, because `@osdk/cli` 0.127.0 then tries to generate a v1 SDK and fails.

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

#### Information is not a subclass of Resource

The DM2 overview diagram draws Information inside Resource, and the dictionary defines Resource as "Data, Information, Performers, Materiel, or Personnel Types that are produced or consumed". The EA model has no `Information` → `Resource` generalization, so this projection does not assert `Information ⊂ Resource`. The EA model links them through the IDEAS powertype instead:

- `Information ⊂ Representation ⊂ SignType ⊂ IndividualType` (and `Data ⊂ Information`)
- `InformationType ⊂ RepresentationType ⊂ Resource` (and `DataType ⊂ InformationType`)
- `powertypeInstance(Information, InformationType)`, `powertypeInstance(Data, DataType)` and `powertypeInstance(Representation, RepresentationType)`

So on the Resource side it is InformationType, the powertype of Information, and not Information itself. An association whose place is typed `Resource` (for example place 2 of `activityProducesResource`) therefore does not accept an `Information` individual by `rdfs:subClassOf` alone. A consumer that wants the diagram's reading can apply the rule "a class fits a place when its powertype does", using the `ideas:powertypeInstance` triples (`ideas_relations.powertype_instance` in `dm2-2.02.json`). That rule gives Information and Data a Resource place. It does not do so for classes such as Condition or Capability, because their powertypes are not under Resource. The rule is a reading for consumers. Nothing is added to the generated hierarchy, and the counts above do not change.

### 3. View catalog (dictionary mapping)

`ontology/dodaf-v2-02-views.edn` contains the following:

- The 8 DoDAF viewpoints, with IRIs `https://mithril.fund/ontology/dm2/2.02/views#<Viewpoint>`: All, Capability, DataAndInformation, Operational, Project, Services, Standards, Systems. The names come from the [DoD CIO viewpoints page](https://dowcio.war.gov/Library/DoD-Architecture-Framework/dodaf20_viewpoints/).
- The 52 models, with IRIs `.../views#<Model-id>`, such as `#OV-4` and `#SvcV-10a`. Each model has the title and description from the dictionary header rows, its viewpoint, and `:concepts {term-IRI official-code}`.
- Per term: `:data-groups` (the dictionary's DM2 Submodel columns), `:ideas-kind` (the EA stereotype, for example `IDEAS:Powertype`) and the inverse `:models` map.

A consumer can label a page from `:title`. It can check that a view uses only its concepts by testing membership in that model's `:concepts`.

The mapping codes are `o`, `n`, `np`, `s`, `df`, `dfo`, `if` and `ifo`. They are kept verbatim. **The workbook publishes no legend for them, and none is assigned here.**

### Identity and conformance

DoD does not publish a stable public RDF namespace for DM2 terms. All IRIs here (`https://mithril.fund/ontology/dm2/2.02#`, `/shapes#`, `/views#` and `/ideas#`) are local identifiers, and must not be mistaken for DoD-issued IRIs. This repository is a machine-checkable projection of the DM2 2.02 terms, their supertype and tuple-place structure, the dictionary's model mapping, and the IDEAS instance links (`powertypeInstance`, `typeInstance`) and n-ary places — every EA connector with a named end is expressed somewhere. The IDEAS 4D extensional semantics themselves are a documented modeling convention, not axioms in OWL. It makes no DoDAF conformance claim: that also requires data exchange in accordance with the PES, which is not provided here.

## Profiles

A profile reads another vocabulary with DM2 terms, without adding DM2 terms. Each profile has one
hand-written source and four generated files:

| File | Role |
|---|---|
| [`source/profiles/linear-projects.edn`](source/profiles/linear-projects.edn) | Source: objects, links, shapes and view blocks |
| [`scripts/gen_profile.py`](scripts/gen_profile.py) | Generator and checker |
| [`ontology/profiles/linear-projects.vocabulary.ttl`](ontology/profiles/linear-projects.vocabulary.ttl) | Profile classes (`rdfs:subClassOf` a DM2 class) and properties (generated) |
| [`ontology/profiles/linear-projects.shapes.ttl`](ontology/profiles/linear-projects.shapes.ttl) | SHACL shapes for instance data (generated) |
| [`ontology/profiles/linear-projects.mapping.json`](ontology/profiles/linear-projects.mapping.json) | The same mapping in the workspace-ontology-profile-mapping-v1 form (generated) |
| [`ontology/profiles/linear-projects.views.json`](ontology/profiles/linear-projects.views.json) | Source term ↔ profile term ↔ DM2 term, and page blocks with their DoDAF models (generated) |

```bash
uv run scripts/gen_profile.py          # regenerate
uv run scripts/gen_profile.py --check  # exit 3 if a generated file is stale, 1 if a check fails
```

The checker fails when a profile names a DM2 term that is not in `ontology/dm2-2.02.json`, uses a
profile term it does not declare, or puts a concept in a view block that is not in that DoDAF
model's `:concepts` in `ontology/dodaf-v2-02-views.edn`. `--check` also validates the fixtures in
`tests/profiles/<profile>/` with pyshacl: each fixture's first line `# expect: <ShapeId> ...` (or
`conforms`) states the shapes it must violate.

### Linear Projects

`linear-projects` reads Linear's project vocabulary. Linear is named only to say which vocabulary is
read; the profile is not published by or affiliated with Linear.

| Linear | Profile | DM2 2.02 |
|---|---|---|
| Initiative | `lp:Initiative` | `Vision` |
| Project | `lp:Project` | `Project` |
| Project milestone | `lp:ProjectMilestone` | `MeasureOfDesire`, measuring the project (`measureOfIndividual`) |
| Issue | `lp:Issue` | `IndividualActivity`, part of the project (`wholePart`) |
| Issue relation `blocks` | — | `beforeAfter` (finish-to-start) |
| Assignee | `lp:User` | `IndividualPerformer` (`activityPerformedByPerformer`) |
| Project update | `lp:ProjectUpdate` | `MeasureOfEffect` (`measureOfIndividual`) |
| Project label `cap:<id>` | `lp:Capability` | `Capability` (`activityPartOfCapability`; taxonomy by `WholePartType`) |
| Team | `lp:Team` | `Organization` |
| Initiative → projects | `lp:initiativeProject` | none: reads as `visionIsRealizedByDesiredEffect` then `desiredEffectIsRealizedByProjectType` |

An issue is related to its project with `wholePart` between individuals, not
`activityPartOfProjectType`, whose place 1 is the project's type.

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

`source/dm2-2.02.edn` is the canonical source. Every file under `ontology/` (`dodaf-v2-02.mith`, `dodaf-v2-02-views.edn`, `dm2-2.02.ttl`, `dm2-2.02.json`) and `osdk/.ontology/ontology.mts` is generated from it, so do not hand-edit them. Change the source or the generator, then regenerate.

Reference compile output (MITHRIL-2320): `graph-digest: sha256:ad939f2f7610da676bb23c3db09129f9260589a6a7efdca40de519c5d7d33bed`.
