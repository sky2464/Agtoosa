---
name: web-maintenance
description: Who maintains the web pack and how it changes
---

# Web pack: maintenance

| Topic | Policy |
|---|---|
| Owner | sky2464 |
| Review | Every quarter, and whenever an Agtoosa release changes the commands named here |
| Problems | [Open an issue](https://github.com/sky2464/Agtoosa/issues) and name the pack `web` |
| Changing it | Edit the files, raise `version` in `manifest.json`, then run `agtoosa registry validate` |
| Retiring it | Announce it in the changelog, set `lifecycle` to `deprecated`, and keep it installable for one more release |

## Origin

The content comes from the older AgToosa generator (`packs/official-web 0.1.0`), rewritten for the `agtoosa` command.

"Official" means reviewed under this policy. It does not promise that the rules fit every project.
