# Dependency security

The Agtoosa core has no runtime dependencies. This page covers the optional extras (`uv.lock`), the video project (`video/`) and the GitHub Actions in `.github/workflows/`.

| When | What happens |
|---|---|
| A pull request adds or changes a dependency | The `dependencies` job in `pytest.yml` compares it with the GitHub Advisory Database. Any known vulnerability, of any severity, fails `Tests passed`, which `main` requires. |
| An advisory appears for a version already in use | GitHub raises a Dependabot alert and, when it can reach a fixed version, opens a pull request. |
| Every week | Dependabot proposes newer versions, in one pull request per ecosystem (`.github/dependabot.yml`). Releases younger than 3 days wait, in case one is withdrawn as malicious. |

## What this does not cover

- New advisories are published for versions already in use, so alerts will still appear. The aim is to fix them quickly, not to have none.
- A vulnerability that nobody has reported yet is invisible to all of these checks.
- An advisory can lack its fixed version, as CVE-2026-137940 for Pillow did after 13.1.0 was out. Check the package's own releases before treating an alert as unfixable.
- Tools that CI installs without a lockfile (pytest, ruff) and the Docker base image are not checked.

## When Dependabot cannot fix an alert

A parent package can pin the vulnerable version exactly, as Remotion does with `ws`. Force the fixed version with `overrides` in `video/package.json`, run `npm install --package-lock-only` there, and check that the video still renders. Remove the override once the parent package uses a fixed version.
