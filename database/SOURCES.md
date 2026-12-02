# Data sources and attribution

The initial database imports only accepted rows from the English Salaya evidence
release at `/Users/blimmy/restaurant-dataset/next-release`. The importer verifies
its validation result and file hashes before loading it. No application demo
or sample file is an evidence source.

The accepted map database combines **© OpenStreetMap contributors** data under
the **Open Database License 1.0 (ODbL)** and **AllThePlaces contributors** data
under **CC0 1.0**. Preserve these notices when sharing the database or derived
catalog. ODbL applies to the combined database; source-specific CC0 facts retain
their public-domain waiver.

- [OpenStreetMap attribution and license](https://www.openstreetmap.org/copyright)
- [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
- [AllThePlaces download and license statement](https://alltheplaces.xyz/)
- [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)

Per-record URLs, license/reuse statements and source timestamps are retained in
the private `audit.sources` table and the source release. These metadata are not
user-facing restaurant fields. A readable web page is not itself reuse permission.

Positions represent checked source records and are approximate, not surveyed
entrances. The dataset does not establish current operation or complete area
coverage.

At the user's request, the database also preserves the supplied
`mahidol-salaya-restaurants-app-v1.11-real.zip` in private audit tables. Its original
source-rights records remain intact. This does not grant a new redistribution
license for third-party content or relabel that content as ODbL/CC0.

Fourteen menu variants from thirteen ZIP rows were visually rechecked against
five Anya's Place images still linked by the merchant's menu pages:
[soups](https://kakes24.wixsite.com/anyaplacemenu/soup-2?lang=th) and
[desserts](https://kakes24.wixsite.com/anyaplacemenu/copy-of-desserts?lang=th).
Only factual dish names, variants and printed prices enter the local app; menu
images, prose and page designs are not served or republished. These records
retain `source_listed` status, unknown effective dates and unknown current
transaction prices. Source rights remain recorded for any future redistribution
review. The subsequent bulk import, explicitly requested by the user, normalizes all
880 ZIP rows without new source checks. Only existing mapped branch identities
feed the branch catalog; brand menus remain separately labeled. Imported prices
retain their original source-listed status, and unpriced values remain null.
English translations are collector translations, not merchant-confirmed names.

## 2026-12-02 broader collection

The separate collection uses saved Overture provider points, government and
university identity/address records, explicit mall tenants and public branch
menu pages. Provider records retain their original source-specific licenses
(including CDLA-Permissive-2.0 where recorded); third-party menu pages and images
do not acquire an ODbL/CC0 license by being read. Only factual normalized names,
variants and listed prices are served by the app. Original text and source
references remain in audit and the local collection evidence.

Collection evidence and current identity mappings are under
`next-release/collections/2026-12-02-expansion/`. Delivery prices are identified
as delivery; unknown channels and effective dates remain unknown. English dish
translations are collector labels, not merchant-confirmed English spellings.
Existing ZIP menus were not reverified, and their original evidence status and
known corrections remain unchanged.

## Expansion 02 and area assignments

Evidence lives in `next-release/collections/2026-12-02-expansion-02/`.
The official [Paseo directory](https://thepaseo.co.th/) supplies tenant identities
for the Park/Kanchanaphisek branch. Saved provider coordinates and explicit
parent-location approximations remain distinguished. Branch menu observations
come from public merchant/delivery pages and dated reviews, retaining source,
inspection time, original text, translations, channel and price qualifier.
Fourteen new Tang Sin identities were added in this batch, including nine in the final checkpoint; the Salaya Pizza/Little Red Oven alias
is represented by one canonical identity. Closed or unresolved candidates remain
in collection hold files. Original ZIP menus were not checked again.

Area classification uses saved place evidence and source-backed branch metadata;
it is not a new survey of exact storefronts. Original addresses remain in audit.
The separately versioned area manifest records the reason and source for every
assignment, including conservative Other-area fallbacks.

## Expansion 03 — canteens and market/station

The current batch is `next-release/collections/2026-12-02-expansion-03/`.
Named MLC/SH affiliations come from the [MU-Eat student directory](https://mueat.ryangl.com/),
with original indexed snapshots saved because direct DNS access was unavailable.
MLC identities are additionally matched to the university selected-operator list;
that evidence does not prove completed tenancy or current operation. Saved
parent-building coordinates are explicit approximations. Market/station merchants
use branch-specific public listings and metadata, with five explicit market
tenants located approximately at the existing OSM market point. No exact storefront
coordinates were invented. Every normalized record retains its source URL and
inspection timestamp, and original names/text are retained in audit.

Menu evidence remains source-listed or unpriced. Historical review and posted
photo prices are labeled in evidence; notably the single priced canteen entry
is from 2018-01-13. Known closure/identity conflicts remain in collector hold
reports. No ZIP price was reverified or promoted to verified-current status.

## Expansion 04 — menu breadth

Batch: `next-release/collections/2026-12-02-expansion-04/`. Fifteen additional identities use saved provider geometry or explicitly approximate market/building locations. Ninety-five menu observations cover 22 restaurants, including seven previously mapped branches with no menus. Sources include branch-specific Wongnai merchant listings, dated reviews and a visually inspected 2024 MUIC GET A menu photograph. Raw text, images, inspection times, names and source dates remain in collector evidence and database audit manifests.

Four A-Yoi 149-baht base items are conservatively classified starting_at because required ingredient choices were not inspected; that classification is explicitly a collector decision. They are excluded from the exact-price picker. KinDeeYouLean prices are branch retailer delivery observations for prepared products, with product brands and warming caveats retained. No brand-wide price is assigned to an unconfirmed branch. Yamazaki and Brek Taek historical dish mentions without prices remain null. MLC/SH stall menus remain a collection gap. Closed or ambiguous candidates remain on hold; no ZIP source was reverified.

## Existing restaurant menu fill 05

`next-release/collections/2026-12-02-menu-fill-05/` adds 74 branch observations across 19 existing empty restaurants, with no new identities. Branch-specific merchant delivery pages supply 40 priced entries; dated reviews, menu-board transcriptions and unpriced dish mentions retain original source dates/text and unknown currentness. Hachiban Lotus's member-menu prices retain unknown channel/date. Guaytiaw Mae historical 2011 menu-board prices remain explicitly historical, and direct campus location text supports its area reassignment. L'Orangerie's exact matching phone identifies the existing business, while differing address numbers/provider pin are recorded as unresolved location evidence; no coordinates changed. Known closure or unresolved branch candidates remain held. Original ZIP evidence was not reverified.

## Existing small-menu fill 06 — 2026-12-02

Imported 275 additional branch menu observations into 59 existing branches with one to five baseline menus. Branch-specific retained evidence was reused first; selected fresh public sources supplement it. 263 exact source-listed amounts and 12 null prices remain current-price unknown, with channels and historical source dates retained. No original ZIP re-verification, restaurant additions, coordinate changes, area changes or brand-row changes. Translation and raw source evidence are preserved in audit. Collector provenance, exclusions and import results: `/Users/blimmy/restaurant-dataset/next-release/collections/2026-12-02-menu-fill-06/README.md`.

## Italian and empty-menu collection 07 — 2026-12-02

91 additional source observations across 18 existing branches, including 66 Italian dishes and eight newly covered empty branches. 81 exact listed amounts and ten null prices; current transaction prices unknown. Branch delivery listings and printed public menu photographs retain URLs, inspection timestamps, channel qualifiers and historical dates. Independent review removed one misassociated amount before import. Original ZIP statuses, existing menu rows, locations and areas are unchanged. The shared seed is regenerated with compact public provenance; raw pages/photos and private account/edit/import records remain outside Git. Evidence: `/Users/blimmy/restaurant-dataset/next-release/collections/2026-12-02-italian-menu-fill-07/README.md`.
