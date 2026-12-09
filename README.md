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

Look for U.S. datasets on Data.gov from the optional panel beside the main search. Compare the same topic across the border. Open a U.S. record for files, dates and reuse terms from the publisher. Canadian filters and counts stay separate.
<!-- /coolcode:guide -->

## Using the explorer

Start with [groundwater](https://coolcode.ca/datasetexplorer/#q=groundwater), [railways](https://coolcode.ca/datasetexplorer/#q=railway) or [French-language flood searches](https://coolcode.ca/datasetexplorer/#q=inondation). Examples reset the filters. The address bar preserves the daily search, filters and open record. Search covers catalogue metadata. It does not inspect the contents of every linked file.

The optional live lookup reuses the same box and sends the words only when explicitly requested or when paging live results. It uses the portal’s own matching and ordering. Editing the words returns to the daily copy. If the live service is unavailable, follow the direct portal link or return to the saved daily results.

Previewing a linked resource contacts its publisher. Supported CSV and JSON files up to 2 MB can show up to 50 rows and 30 columns if the publisher allows browser access. The separate local file preview keeps the selected file on the device.

Run `node --test tests/*.test.mjs`. After building, run `python3 tests/browser_smoke.py` with Playwright and Chromium installed. The browser check uses the built catalogue and intercepts live requests to exercise success and failure reliably.

<!-- schedule-reliability -->
## Schedule reliability

Public GitHub repositories can have scheduled workflows disabled after 60 days of inactivity. A separate weekly [schedule guard](.github/workflows/schedule-guard.yml) calls GitHub's enable-workflow API for an explicit list of refresh workflows and itself. It can restore workflows disabled for inactivity, preserves manually disabled workflows, and runs independently of collection failures.

This is an interim mitigation, not a scheduling guarantee: GitHub does not document active-workflow renewal as a permanent exemption, and scheduled runs can be delayed or dropped. A scheduler on our own Linux server is the planned independent trigger. The guard does not collect data, create dummy commits, or change source/check timestamps; successful collection and published data freshness still need monitoring.
<!-- /schedule-reliability -->

## Optional Data.gov search

Only an explicit submission or example sends the separate query to the shared CoolCode Worker at `/api/datasetexplorer/us`. It uses a server secret, limits requests and returns up to ten linked records. Results stay out of saved data and exports. The source link also works during outages.
