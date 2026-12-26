# Government Dataset Explorer

Explore Canada's Open Government catalogue from [CoolCode](https://coolcode.ca/datasetexplorer/). Search bilingual titles, keywords, publisher names, file names, formats and resource labels. Filter by format, organization and modified year. Open an entry to see its descriptions, reported licence and published resource links.

The build uses the government's [Open Data Portal Catalogue](https://open.canada.ca/data/en/dataset/c4c5c7f1-bfa6-4ff6-b4a0-c164cb2060f7) and its [compressed JSONL export](https://open.canada.ca/static/od-do-canada.jsonl.gz). The catalogue page also offers SQLite and CSV. The Explorer mirrors catalogue metadata and links out to resources; availability and terms of the underlying resource are set by its publisher.

Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada), published by the Treasury Board of Canada Secretariat. Individual catalogue entries can list different terms.

## Build

```sh
python3 scripts/build.py
python3 -m http.server 8080 --directory dist
```

Use Python 3.10+ and a current browser. The build can read an already downloaded export with `--input /path/to/catalogue.jsonl.gz`; `--output` sets a dedicated output directory. The build downloads the full compressed feed, then writes a browser search index and smaller resource-detail files. Description previews in the app are capped at 5,000 characters; the portal has the complete record.

GitHub Actions refreshes the app daily and on **Run workflow**, and deploys to Pages only after a successful import. The search worker loads the compressed index for local search. Individual resource-detail files load on demand. The site reports the publisher's export date and the build date separately.


<!-- coolcode:guide -->
Choose Groundwater or Railways to see matching catalogue entries. Open a title for the publisher, licence and file links. The search box checks the daily copy in your browser as you type. To check newer listings, choose Check live portal. This sends the same words to Canada’s portal without the local filters.

Choose Include removed listings and search for water quality or paste an old record ID. Open a removal for its original timestamp, archive links and possible newer releases. A removal only documents a catalogue change.

Look for U.S. datasets on Data.gov from the optional panel beside the main search. Compare the same topic across the border. Open a U.S. record for files, dates and reuse terms from the publisher. Canadian filters and counts stay separate.
Choose Compare catalogues for two live searches. Try water in British Columbia and the UK, or flood in Ontario and inondation in Québec. Pin records to compare their publishers, licences and file formats.
Choose Singapore and search resale. Compare the approval-date files with the registration-date files. A year filter checks the reported coverage, while Updated shows a catalogue edit.
<!-- /coolcode:guide -->

## Removed listings

[Include removed listings](https://coolcode.ca/datasetexplorer/#q=water+quality&removed=1) searches the same words locally in the separate [Open Data Graveyard](https://coolcode.ca/datasetexplorer/opendatagraveyard/). Only the current listings use the daily catalogue filters. The log has its own organization, year and month filters. Open a removal to see its time, ID, original URL and archive links. Search for newer releases looks for similar titles in the current catalogue, omitting standalone years. Check the publisher, coverage and licence before treating any match as a replacement. A removal does not establish that the underlying data was destroyed.

The [original source](https://github.com/jsdyer/opendatagraveyard/tree/5b49ad7c08eaf186207437982f89fafa3a6e8bff) now lives in [merged/opendatagraveyard](merged/opendatagraveyard/). All 3,934 removal events in the initial snapshot match the original public index, including repeated IDs and timestamps. The nested page keeps its own metrics ID and original fragment parameters, including record and date.

The independent [removal workflow](.github/workflows/refresh-removals.yml) checks the [official CSV](https://open.canada.ca/data/en/dataset/2916fad5-ebcc-4c86-b0f3-4f619b29f412) daily at 12:34 UTC. It stores the complete bilingual export and [manifest](https://coolcode.ca/datasetexplorer/opendatagraveyard/data/manifest.json) before requesting a Pages build. A malformed or older export, an unaccounted event or a change to earlier evidence stops the import for review. The regular catalogue build always uses the last checked log offline and keeps its original check date. Run `python3 merged/opendatagraveyard/scripts/build.py --refresh` to collect and `python3 -m unittest discover -s tests -v` to check the result.

## Singapore

[Find Singapore datasets](https://coolcode.ca/datasetexplorer/singapore/) by title, agency, format, collection, dataset ID and year of coverage. [Resale flats](https://coolcode.ca/datasetexplorer/singapore/#q=resale) illustrates a definition change in March 2012. [Historical rainfall](https://coolcode.ca/datasetexplorer/singapore/#q=rainfall) shows why a year in a title can cover fewer than twelve months. A title opens the official dataset. Expand the dates to read the original timestamps with offsets and follow the collection link. Link to this search preserves filters in the fragment. Searches stay on the device.

Contains information from the selected collections on [data.gov.sg](https://data.gov.sg/datasets), accessed on the date shown in the [saved sample](https://coolcode.ca/datasetexplorer/singapore.json) and made available under the [Singapore Open Data Licence](https://data.gov.sg/open-data-licence). [API terms](https://data.gov.sg/privacy-and-terms) apply to collection. The daily check uses one [metadata request per collection](https://guide.data.gov.sg/developer-guide/collection-apis) with child metadata included, spaced at least three seconds apart. The selection covers housing, property prices and rents, rainfall, food licensing, community sites and planning. It represents a small selection of Singapore’s catalogue. Only an allowlist of fields is retained. No dataset contents, publisher free-text descriptions, contacts or API headers are published.

The import checks each requested collection and the exact set of unique child IDs, validates membership in both directions and rejects older update timestamps for previously seen records. A failed request or malformed record preserves the last complete copy with its original capture time. New or removed child datasets can change the total. Years use the dates in each dataset’s original time zone. Either endpoint can be missing. Only records with both dates are included when filtering by year. Bars represent reported date ranges across the common scale. Coverage can have gaps, and a metadata edit can be much newer than the observations.

### Setup and refresh

1. Store the raw [data.gov.sg key](https://guide.data.gov.sg/developer-guide/api-overview/how-to-use-your-api-key) as the repository Actions secret `DATA_GOV_SG_API_KEY`. The collector sends it as `x-api-key` to a fixed HTTPS host and refuses redirects. Never place it in the collection settings or web files. Check the [dashboard expiry](https://guide.data.gov.sg/developer-guide/api-overview/deleting-and-expiring-api-keys) separately.
2. To extend the selection, add a unique numeric collection ID as a string in [scripts/sg-collections.json](scripts/sg-collections.json). Use the number from an official collection URL such as [189](https://data.gov.sg/collections/189/view). Choose collections with distinct child datasets. The cap of 20 bounds daily traffic. An earlier copy remains readable if the selection changes.
3. Run `node --test tests/*.test.mjs` and the offline build above. For browser checks, install Playwright and Chromium, then run `python3 tests/browser_smoke.py`. Set `CHROMIUM` to use an existing browser. Tests simulate success and outage cases. A build without saved Singapore data shows a pending status.
4. Push to main or use [Run workflow](https://github.com/jsdyer/datasetexplorer/actions/workflows/pages.yml) on main. Each eligible run checks Singapore alongside the existing daily Canadian build at 13:55 UTC. The build retains the tested metadata and publishes a [health receipt](https://coolcode.ca/datasetexplorer/api-health.json) with a fixed state and timestamps. After publishing a failed Singapore check, the health job fails visibly. If the Canadian catalogue itself cannot build, the prior deployment remains in place.

The receipt distinguishes missing or rejected access, quota limits, upstream failures and invalid data. A pass means requests with the configured credential returned validated metadata. The [service also permits anonymous tests](https://guide.data.gov.sg/developer-guide/api-overview), and its public metadata response does not establish a subscription tier or expiry. This collector never retries without a key.

## Using the explorer

Start with [groundwater](https://coolcode.ca/datasetexplorer/#q=groundwater), [railways](https://coolcode.ca/datasetexplorer/#q=railway) or [French-language flood searches](https://coolcode.ca/datasetexplorer/#q=inondation). Examples reset the filters. The address bar preserves the daily search, filters and open record. Search covers catalogue metadata. It does not inspect the contents of every linked file.

The optional live lookup reuses the same box and sends the words only when explicitly requested or when paging live results. It uses the portal’s own matching and ordering. Editing the words returns to the daily copy. If the live service is unavailable, follow the direct portal link or return to the saved daily results.

Previewing a linked resource contacts its publisher. Supported CSV and JSON files up to 2 MB can show up to 50 rows and 30 columns if the publisher allows browser access. The separate local file preview keeps the selected file on the device.

Run `node --test tests/*.test.mjs`. After building, run `python3 tests/browser_smoke.py` with Playwright and Chromium installed. The browser check uses the built catalogue and intercepts live requests to exercise success and failure reliably.

<!-- schedule-reliability -->
## Schedule reliability

GitHub Actions schedules refreshes through [pages.yml](.github/workflows/pages.yml) and [refresh-removals.yml](.github/workflows/refresh-removals.yml). GitHub can disable public schedules after 60 days of inactivity. The weekly [schedule guard](.github/workflows/schedule-guard.yml) asks GitHub to keep the listed workflows and the guard itself enabled. It can restore workflows disabled for inactivity, respects manual disables and never collects data.

The [CoolCode VPS watchdog](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog) checks the central registry every five minutes. With GitHub App access, it can request an overdue run through GitHub Actions after a grace period. A dispatch alone does not confirm publication. Compare the [run history](https://github.com/jsdyer/datasetexplorer/actions) with the published timestamps in the [target list](https://github.com/jsdyer/jsdyer.github.io/blob/main/services/refresh-watchdog/targets.json).
<!-- /schedule-reliability -->

## Optional Data.gov search

Only an explicit submission or example sends the separate query to the shared CoolCode Worker at `/api/datasetexplorer/us`. It uses a server secret, limits requests and returns up to ten linked records. Results stay out of saved data and exports. The source link also works during outages.

## Compare catalogues

[Search two portals](https://coolcode.ca/datasetexplorer/portals/) opens without sharing a search. Change one or both terms to compare translated queries. Submit once or choose a preset. Page each side independently. Pin a record on each side to save a two-row CSV with links to the original records. The settings link includes your words and portal IDs in a fragment. It reopens the form. Results can change and pinned records live only in this tab. No new scheduled task or key is needed.

Read the [catalogue registry](web/portals/catalogues.mjs) for every participating host. Counts include whatever each portal indexes. Dates generally indicate metadata edits or a reported update. Reporting completeness, overlap, languages, definitions and dates vary. Always check the original licence and coverage. File format labels are compared ignoring case. The search results never download the underlying datasets. Portal and browser outages can affect one side of the search independently.

| Adapter | Query and keys |
| --- | --- |
| [CKAN](https://docs.ckan.org/en/latest/api/) | package_search by q, rows and start, then local name or UUID. Includes provincial, national and municipal catalogues, Japan's G-Spatial Information Center and the Humanitarian Data Exchange. |
| [Socrata Discovery](https://dev.socrata.com/docs/other/discovery) | api.us.socrata.com handles queries for selected domains. Match portal and resource ID. Objects may include views, links and maps. |
| [udata](https://guides.data.gouv.fr/guide-data.gouv.fr/readme-1/api) | France and Luxembourg, q and page, then page URL. |
| [Explore v2.1](https://help.opendatasoft.com/apis/ods-explore-v2/) | Vancouver, Paris and Brussels, search via where, limit and offset. Match host and dataset_id. |

To extend the list, add a unique key in portals, choose an adapter, check one official record link and query from the CoolCode origin, and optionally add a bilingual pair in pairs. The count follows the registry. Run the Node tests, build and run the browser test above, then push main. The existing daily federal build also publishes the new interface.

## Verifying each snapshot

The [manifest](https://coolcode.ca/datasetexplorer/data/manifest.json) reports the number of source entries, resources, web links and metadata-only resources. FTP or message feeds and missing or unusable URLs retain their titles and formats. Open the government record for access instructions. No link is constructed from a malformed address.

The daily build compares unique dataset IDs in the export with the portal’s [package list](https://open.canada.ca/data/api/3/action/package_list). The two lists can change at different times. Both difference counts are reported. The published snapshot follows the export and never fills gaps with guessed records. Each search ID must lead to exactly one detail in the right file with the expected resource count. Invalid IDs, duplicates, missing titles, malformed resource lists or corrupt gzip files stop publication.

The import also stops if either source is unavailable, fewer than 99% of the larger list's IDs are shared, or the export drops below 90% of the 48,567 entries checked on 16 December 2026. The last rule catches large losses affecting both channels. These are review thresholds. A smaller discrepancy could reflect a missing record or normal publication timing. Compare both lists, inspect changed IDs and check for a publisher change before adjusting the reference in scripts/build.py. A failed build leaves the last successful Pages release online.

To reproduce with saved inputs, use `python3 scripts/build.py --input catalogue.jsonl.gz --directory package-list.json`. A local build with only `--input` omits the live comparison and records a null portal check. Run `node --test tests/*.test.mjs` to exercise the import checks offline, including a duplicate substitution with an unchanged row count.
