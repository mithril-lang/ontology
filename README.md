# DoDAF 2.02 in Mithril

[Download the Mithril ontology](ontology/dodaf-v2-02.mith). This release contains
the DM2 vocabulary projected into Mithril. No SDK is needed to use the file.

The [official logical model](https://dowcio.war.gov/Library/DoD-Architecture-Framework/dodaf20_logical/)
provides the source dictionary and Enterprise Architect model. The projection
includes all 254 in-model dictionary terms, external declarations, inheritance,
typed binary positions and 83 SHACL node shapes. The identifiers under
https://mithril.fund/ontology/dm2/2.02 are local. Domain follows place 1 and
range follows place 2, regardless of the English reading of the name.

This projection does not encode all IDEAS membership assertions or the third
position of associationOfInformation. A local converter cannot reconstruct these
from the file alone. The file does not establish PES exchange conformance.

## Migration

This version distributes only the reviewed .mith ontology. The former SDK
integration, JSON, Turtle, EDN catalogs and Linear profile are no longer shipped.
Existing consumers should keep their tested, immutable pins until they have
validated a replacement. The .mith file is unchanged from a0c9f1a.
Removing files from the current release does not erase earlier Git history.

## Verification

Run `python3 scripts/check_release.py` after staging changes. The check inspects
the Git index and verifies the ontology SHA-256. Changes to the allowed files or
the digest require explicit review. This check does not authorize publication.
