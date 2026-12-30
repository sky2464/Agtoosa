---
name: security-maintenance
description: Who maintains the security pack and how it changes
---

# Security pack: maintenance

| Topic | Policy |
|---|---|
| Owner | sky2464 |
| Review | Every quarter, and whenever an Agtoosa release changes the commands named here |
| Problems | [Open an issue](https://github.com/sky2464/Agtoosa/issues) and name the pack `security` |
| Changing it | Edit the files, raise `version` in `manifest.json`, then run `agtoosa registry validate` |
| Retiring it | Announce it in the changelog, set `lifecycle` to `deprecated`, and keep it installable for one more release |

## Origin

The content comes from the older AgToosa generator (`packs/official-security 0.1.0`), rewritten for the `agtoosa` command.

"Official" means reviewed under this policy. It does not promise that the rules fit every project.
