---
name: ext-ml-pipeline-maintenance
description: Who maintains the ext-ml-pipeline pack and how it changes
---

# ML pipeline pack: maintenance

| Topic | Policy |
|---|---|
| Owner | sky2464 |
| Review | Every quarter, and whenever an Agtoosa release changes the commands named here |
| Problems | [Open an issue](https://github.com/sky2464/Agtoosa/issues) and name the pack `ext-ml-pipeline` |
| Changing it | Edit the files, raise `version` in `manifest.json`, then run `agtoosa registry validate` |
| Retiring it | Announce it in the changelog, set `lifecycle` to `deprecated`, and keep it installable for one more release |

## Origin

The older AgToosa catalog listed this extension, but its files were not in that repository. The content here was written new from the catalog summary.

"Official" means reviewed under this policy. It does not promise that the rules fit every project.
