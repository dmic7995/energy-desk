# Energy coverage tracker — legacy page code

These files (`index.html`, `lib.js`, `brief.js`) were copied verbatim on 2026-11-29 from the tracker's database collection `files`. Sizes, versions and SHA-256 checksums are in `MANIFEST.json`.

They run only inside the claude.ai Dashboard type runtime: they need its `dash` data layer, d3, and `window.claude.use('db')` access to the tracker's database. They are not a working page on their own.

They are the reference source for the standalone port described in section 2.11 of the architecture spec (`site/src/tracker/dash_adapter.js`).
