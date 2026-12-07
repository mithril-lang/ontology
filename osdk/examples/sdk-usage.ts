// Example use of the generated SDK (osdk/sdk/, built by `pnpm run sdk`). Typechecked by `pnpm run sdk:typecheck`;
// it is not run against a Foundry stack.
import { createClient } from "@osdk/client";
import {
  $ontologyRid,
  Activity,
  activityConsumesResource,
  activityPartOfCapability,
  WholePartTypeInterface,
} from "../sdk/index.js";

const client = createClient("https://example.invalid", $ontologyRid, async () => "token");

export async function demo(): Promise<void> {
  // Interface query: subPropertyOf is `extends`, so whole-part tuples of every sub-association come back.
  const parts = await client(WholePartTypeInterface).fetchPage({ $pageSize: 10 });
  for (const t of parts.data) {
    const iri: string | undefined = t.iri;
    const name: string | undefined = t.name;
    console.log(iri, name, t.$objectType);
    if (t.$objectType === "activityPartOfCapability") {
      const tuple = t.$as(activityPartOfCapability);
      // Place links of the tuple (toOne).
      const capability = await tuple.$link.place1.fetchOne();
      const activity = await tuple.$link.place2.fetchOne();
      console.log(capability.name, activity.name);
    }
  }

  // Concrete object links.
  const act = await client(Activity).fetchOne("https://example.invalid/activity/1");
  const consumed = await act.$link.activityConsumesResource.fetchPage();
  const types = await act.$link.memberOfActivityType.fetchPage();
  const tuples = await act.$link.activityConsumesResourceAsPlace1.fetchPage();
  for (const r of consumed.data) console.log(r.name);
  for (const ty of types.data) console.log(ty.name);
  for (const tu of tuples.data) {
    const resource = await tu.$link.place2.fetchOne();
    console.log(tu.iri, resource.name);
  }

  // Object set traversal through the tuple object type.
  const viaTuples = client(activityConsumesResource).where({ place1: "https://example.invalid/activity/1" });
  const page = await viaTuples.fetchPage();
  console.log(page.data.length);
}
