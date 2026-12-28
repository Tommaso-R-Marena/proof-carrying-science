# Status of the manifest

`MANIFEST.sha256.json` lists 118 files. The 14 that are kept here match their digests. The other 104, one record per generated candidate, are missing. An earlier state of pull request #220 held records for the same candidates under names with `->`, but their contents do not match the listed digests, so the files that the manifest describes cannot be recovered from the repository. This folder therefore cannot reproduce the full generation history. What remains is `champion.json`, `lineage.json`, `hard_suite.json`, six candidate records and the formal build record.
