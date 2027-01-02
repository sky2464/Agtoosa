"""Automated verification suite for Standalone Binary Packaging & Multi-Platform Distribution (DEV-012)."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import tomllib
import unittest
from unittest.mock import patch

from agtoosa import __version__
from agtoosa.cli.main import main
from scripts.build_standalone import (
    compute_sha256,
    create_release_archive,
    detect_target_platform,
    get_archive_name,
)
from scripts.generate_homebrew_formula import (
    generate_formula,
    parse_checksums_from_dir,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestDistributionManifests(unittest.TestCase):
    """Test project metadata, version consistency, and distribution entrypoints."""

    def test_version_synchronization_across_project(self):
        """Verify version strings match across pyproject.toml, package, and docs."""
        pyproject_path = REPO_ROOT / "pyproject.toml"
        self.assertTrue(pyproject_path.exists())

        with open(pyproject_path, "rb") as f:
            pyproject_data = tomllib.load(f)

        toml_version = pyproject_data["project"]["version"]
        self.assertEqual(
            toml_version,
            __version__,
            f"pyproject.toml version ({toml_version}) does not match agtoosa.__version__ ({__version__})"
        )

        # Check MCP server version
        from agtoosa.mcp.server import MCPServer
        server = MCPServer(REPO_ROOT)
        init_resp = server.handle_message({"id": 1, "method": "initialize", "params": {}})
        assert init_resp is not None
        server_version = init_resp["result"]["serverInfo"]["version"]
        clean_pkg_version = __version__.split("-")[0]
        self.assertTrue(
            server_version.startswith(clean_pkg_version),
            f"MCPServer version ({server_version}) does not match clean package version ({clean_pkg_version})"
        )

    def test_pyproject_zero_runtime_dependencies(self):
        """Agtoosa core must maintain zero required runtime dependencies."""
        pyproject_path = REPO_ROOT / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        self.assertEqual(data["project"]["dependencies"], [])
        self.assertEqual(data["project"]["scripts"]["agtoosa"], "agtoosa.cli.main:main")
        self.assertEqual(data["project"]["requires-python"], ">=3.11")


class TestHomebrewFormula(unittest.TestCase):
    """Test Homebrew formula structure and generator script."""

    def test_formula_structure(self):
        formula_path = REPO_ROOT / "Formula" / "agtoosa.rb"
        self.assertTrue(formula_path.exists())
        content = formula_path.read_text(encoding="utf-8")

        self.assertIn("class Agtoosa < Formula", content)
        self.assertIn("homepage \"https://github.com/sky2464/Agtoosa\"", content)
        self.assertIn("bin.install \"agtoosa\"", content)
        self.assertIn("assert_match \"AgToosa\", shell_output(\"#{bin}/agtoosa version\")", content)
        self.assertIn("darwin-arm64", content)
        self.assertNotIn("darwin-x86_64", content)  # DEV-424 AC-2
        self.assertIn("linux-x86_64", content)

    def test_intel_mac_gets_a_clear_message(self):  # DEV-425 AC-1 AC-2
        msg = "odie \"AgToosa has no Homebrew build for Intel Macs. Install it with: uv tool install agtoosa\""
        committed = (REPO_ROOT / "Formula" / "agtoosa.rb").read_text(encoding="utf-8")
        rendered = generate_formula(version="0.2.1", darwin_arm64_sha="a", linux_x86_64_sha="c")
        for text in (committed, rendered):
            macos = text[text.index("on_macos do"):text.index("on_linux do")]
            self.assertIn("Hardware::CPU.intel?", macos)
            self.assertIn(msg, macos)

    def test_generate_formula_output(self):
        rendered = generate_formula(
            version="0.2.1",
            darwin_arm64_sha="aaa111",
            linux_x86_64_sha="ccc333"
        )
        self.assertIn("version \"0.2.1\"", rendered)
        self.assertIn("sha256 \"aaa111\"", rendered)
        self.assertIn("sha256 \"ccc333\"", rendered)
        self.assertIn("#{bin}/agtoosa version", rendered)

    def test_parse_checksums_from_dir(self):
        with tempfile.TemporaryDirectory() as td:
            dir_path = Path(td)
            (dir_path / "agtoosa-v0.2.1-darwin-arm64.tar.gz.sha256").write_text("hash_arm64  file.tar.gz\n", encoding="utf-8")
            (dir_path / "agtoosa-v0.2.1-linux-x86_64.tar.gz.sha256").write_text("hash_linux  file.tar.gz\n", encoding="utf-8")

            checksums = parse_checksums_from_dir(dir_path)
            self.assertEqual(checksums["darwin_arm64"], "hash_arm64")
            self.assertEqual(checksums["linux_x86_64"], "hash_linux")


class TestStandalonePackagingScripts(unittest.TestCase):
    """Test PyInstaller spec and build_standalone helpers."""

    def test_pyinstaller_spec_structure(self):
        spec_path = REPO_ROOT / "scripts" / "agtoosa.spec"
        self.assertTrue(spec_path.exists())
        content = spec_path.read_text(encoding="utf-8")
        self.assertIn("__main__.py", content)
        self.assertIn("agtoosa", content)
        self.assertIn("sqlite3", content)
        self.assertIn("excludes=", content)
        self.assertIn("'tkinter'", content)
        self.assertIn("name='agtoosa'", content)

    def test_detect_target_platform_and_archive_naming(self):
        os_name, arch_name = detect_target_platform()
        self.assertIn(os_name, ("darwin", "linux", "windows"))
        self.assertIn(arch_name, ("arm64", "x86_64"))

        archive_unix = get_archive_name("0.2.1", "darwin", "arm64")
        self.assertEqual(archive_unix, "agtoosa-v0.2.1-darwin-arm64.tar.gz")

        archive_win = get_archive_name("v0.2.1", "windows", "x86_64")
        self.assertEqual(archive_win, "agtoosa-v0.2.1-windows-x86_64.zip")

    def test_compute_sha256_and_create_archive(self):
        with tempfile.TemporaryDirectory() as td:
            temp_dir = Path(td)
            dummy_bin = temp_dir / "agtoosa"
            dummy_bin.write_bytes(b"Simulated standalone binary content")

            expected_hash = hashlib.sha256(b"Simulated standalone binary content").hexdigest()
            self.assertEqual(compute_sha256(dummy_bin), expected_hash)

            out_dir = temp_dir / "dist"
            archive_path, digest = create_release_archive(dummy_bin, out_dir, "test-archive.tar.gz")

            self.assertTrue(archive_path.exists())
            self.assertEqual(archive_path.name, "test-archive.tar.gz")
            checksum_file = Path(str(archive_path) + ".sha256")
            self.assertTrue(checksum_file.exists())


class TestCLIVersionDiagnostics(unittest.TestCase):
    """Test agtoosa version command output and diagnostics."""

    def test_cli_version_human_readable(self):
        import io
        from contextlib import redirect_stdout
        from agtoosa import __version__

        f = io.StringIO()
        with redirect_stdout(f):
            ret = main(["version"])

        output = f.getvalue()
        self.assertEqual(ret, 0)
        self.assertIn(f"AgToosa v{__version__}", output)
        self.assertIn("Execution Mode:", output)
        self.assertIn("Platform:", output)
        self.assertIn("SQLite Engine:", output)
        self.assertIn("FTS5: ✅ Supported", output)

    def test_cli_version_json(self):
        import io
        from contextlib import redirect_stdout
        from agtoosa import __version__

        f = io.StringIO()
        with redirect_stdout(f):
            ret = main(["version", "--json"])

        output = f.getvalue()
        self.assertEqual(ret, 0)
        data = json.loads(output)
        self.assertEqual(data["version"], __version__)
        self.assertTrue(data["fts5_enabled"])
        self.assertIn("sqlite_version", data)
        self.assertIn("execution_mode", data)


class TestStudioAssetsPackaging(unittest.TestCase):
    """Verify web studio assets are packaged and resilient across distributions."""

    def test_web_studio_assets_present(self):
        web_dir = REPO_ROOT / "agtoosa" / "graph" / "web"
        self.assertTrue((web_dir / "index.html").exists(), "index.html must exist")
        self.assertTrue((web_dir / "css" / "layout.css").exists(), "layout.css must exist")
        self.assertTrue((web_dir / "css" / "theme.css").exists(), "theme.css must exist")
        self.assertTrue((web_dir / "css" / "views.css").exists(), "views.css must exist")
        self.assertTrue((web_dir / "js" / "app.js").exists(), "app.js must exist")

    def test_pyproject_package_data_configured(self):
        pyproject_path = REPO_ROOT / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)
        pkg_data = data.get("tool", {}).get("setuptools", {}).get("package-data", {})
        self.assertIn("agtoosa", pkg_data)
        patterns = pkg_data["agtoosa"]
        self.assertTrue(any("graph/web" in p for p in patterns))

    def test_manifest_in_configured(self):
        manifest_path = REPO_ROOT / "MANIFEST.in"
        self.assertTrue(manifest_path.exists())
        content = manifest_path.read_text(encoding="utf-8")
        self.assertIn("recursive-include agtoosa/graph/web *", content)

    def test_visualizer_html_fallback_on_missing_dir(self):
        from agtoosa.graph.store import GraphStore
        from agtoosa.graph.visualizer import VisualizerEngine

        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "test.db"
            store = GraphStore(db_path)
            vis = VisualizerEngine(store)
            # Point to empty non-existent directory
            vis.web_dir = Path(td) / "missing_web"
            html = vis.generate_html()
            self.assertIn("Agtoosa Studio", html)
            self.assertIn("agtoosa update", html)


if __name__ == "__main__":
    unittest.main()



class TestPluginManifests(unittest.TestCase):
    """DEV-323 AC-3 AC-4: generated plugin manifests and the pre-commit hook."""

    def test_ac3_manifest_versions_match_pyproject_and_are_current(self):
        """DEV-323 AC-3"""
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_manifests", REPO_ROOT / "scripts" / "build_manifests.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with open(REPO_ROOT / "pyproject.toml", "rb") as f:
            version = tomllib.load(f)["project"]["version"]
        for rel, expected in mod.manifests().items():
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], version, rel)
            self.assertEqual(data["version"], __version__, rel)
            self.assertEqual(path.read_text(encoding="utf-8"), mod.render(expected), f"{rel} is stale; run scripts/build_manifests.py")
        self.assertEqual(mod.main(["--check"]), 0)

    def test_ac4_pre_commit_hook_runs_build_then_strict_review(self):
        """DEV-323 AC-4"""
        text = (REPO_ROOT / ".pre-commit-hooks.yaml").read_text(encoding="utf-8")
        self.assertIn("- id: agtoosa-review", text)
        entry = next(line for line in text.splitlines() if line.strip().startswith("entry:"))
        self.assertLess(entry.index("agtoosa graph build"), entry.index("agtoosa review --strict"))
        self.assertIn("pass_filenames: false", text)


class TestContainerImage(unittest.TestCase):
    """DEV-323 AC-5: non-root image, version smoke in CI, no secrets copied."""

    def test_ac5_dockerfile_non_root_and_dockerignore_excludes_secrets(self):
        """DEV-323 AC-5"""
        docker = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM python:3.12-slim", docker)
        user_lines = [l for l in docker.splitlines() if l.startswith("USER ")]
        self.assertTrue(user_lines and user_lines[-1].split()[1].split(":")[0] not in ("0", "root"))
        self.assertNotRegex(docker, r"(?m)^COPY \. ")
        ignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        for entry in (".env", ".agtoosa/"):
            self.assertIn(entry, ignore)
        ci = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("docker build", ci)
        self.assertIn("--version", ci)


SHA = {"darwin-arm64": "a" * 64, "linux-x86_64": "c" * 64}


class TestReleaseAndHomebrew(unittest.TestCase):
    """DEV-339: formula, release assets, versions, README and the Homebrew job."""

    def _generate(self, hashes):
        from scripts import generate_homebrew_formula as gen
        with tempfile.TemporaryDirectory() as td:
            for platform, digest in hashes.items():
                name = f"agtoosa-v9.0.0-{platform}.tar.gz"
                (Path(td) / f"{name}.sha256").write_text(f"{digest}  {name}\n", encoding="utf-8")
            out = Path(td) / "agtoosa.rb"
            with patch("sys.argv", ["gen", "--version", "9.0.0", "--dist-dir", td, "--output", str(out)]):
                code = gen.main()
            return code, out.read_text(encoding="utf-8") if out.exists() else None

    def test_ac1_formula_is_written_only_with_every_checksum(self):
        """DEV-339 AC-1"""
        code, text = self._generate(SHA)
        self.assertEqual(code, 0)
        self.assertTrue(all(digest in text for digest in SHA.values()))
        for platform in SHA:
            self.assertEqual(self._generate({k: v for k, v in SHA.items() if k != platform}), (1, None))
            self.assertEqual(self._generate({**SHA, platform: "not-a-hash"}), (1, None))

    def _asset_check(self, leave_out=None):
        """Run the release job's own asset check on a folder of stand-in files."""
        text = (REPO_ROOT / ".github/workflows/release-binaries.yml").read_text(encoding="utf-8")
        block = text.split("- name: Verify release archives and checksums", 1)[1].split("<<'PY'\n", 1)[1]
        code = textwrap.dedent(block.split("\n          PY\n", 1)[0])
        names = ["agtoosa-9.0.0-py3-none-any.whl", "agtoosa-9.0.0.tar.gz", "agtoosa-vscode-9.0.0.vsix",
                 "agtoosa-explainer.gif", "agtoosa-v9.0.0-windows-x86_64.zip",
                 *(f"agtoosa-v9.0.0-{platform}.tar.gz" for platform in SHA)]
        with tempfile.TemporaryDirectory() as td:
            assets = Path(td) / "final_assets"
            assets.mkdir()
            for name in names:
                if name != leave_out:
                    (assets / name).write_bytes(name.encode())
            env = {**os.environ, "GITHUB_REF_NAME": "v9.0.0"}
            done = subprocess.run([sys.executable, "-c", code], cwd=td, env=env, capture_output=True, text=True)
        return names, done

    def test_ac2_release_fails_when_an_asset_is_missing(self):
        """DEV-339 AC-2"""
        names, done = self._asset_check()
        self.assertEqual(done.returncode, 0, done.stderr)
        for name in names:
            _, done = self._asset_check(leave_out=name)
            self.assertNotEqual(done.returncode, 0, name)
            self.assertIn("missing release assets", done.stderr)
        text = (REPO_ROOT / ".github/workflows/release-binaries.yml").read_text(encoding="utf-8")
        self.assertIn("cp docs/assets/agtoosa-explainer.gif final_assets/", text)
        self.assertTrue((REPO_ROOT / "docs/assets/agtoosa-explainer.gif").is_file())

    def test_release_checks_real_manifests_before_build(self):
        """DEV-375 AC-2: run the release gate on the real MCP handshake and all manifests."""
        workflow = (REPO_ROOT / ".github/workflows/release-binaries.yml").read_text(encoding="utf-8")
        block = workflow.split("  verify-version:", 1)[1].split("<<'PY'\n", 1)[1]
        script = textwrap.dedent(block.split("\n          PY\n", 1)[0])
        result = subprocess.run([sys.executable, "-"], input=script, cwd=REPO_ROOT, text=True,
                                capture_output=True, env={**os.environ, "GITHUB_REF": f"refs/tags/v{__version__}"})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ac3_readme_shows_the_workflow_the_demo_and_the_legacy_repo(self):
        """DEV-339 AC-3"""
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        for wanted in ('src="docs/assets/readme-flow.png"', "(docs/assets/agtoosa-explainer.gif)",
                       "(https://github.com/sky2464/AgToosa-legacy)"):
            self.assertIn(wanted, readme)

    def test_ac4_versions_agree_and_the_formula_is_not_newer(self):
        """DEV-339 AC-4"""
        from agtoosa.mcp.server import MCPServer
        with open(REPO_ROOT / "pyproject.toml", "rb") as f:
            version = tomllib.load(f)["project"]["version"]
        found = {"agtoosa/__init__.py": __version__}
        reply = MCPServer(REPO_ROOT).handle_message({"id": 1, "method": "initialize", "params": {}})
        found["MCP server"] = reply["result"]["serverInfo"]["version"]
        for rel in ("extension/package.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
                    "gemini-extension.json"):
            found[rel] = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))["version"]
        self.assertEqual({name: value for name, value in found.items() if value != version}, {})
        formula = (REPO_ROOT / "Formula/agtoosa.rb").read_text(encoding="utf-8")
        named = re.search(r'^  version "([\d.]+)"$', formula, re.M).group(1)
        self.assertLessEqual([int(p) for p in named.split(".")], [int(p) for p in version.split(".")])

    def test_ac5_homebrew_job_installs_the_committed_formula(self):
        """DEV-339 AC-5"""
        text = (REPO_ROOT / ".github/workflows/homebrew.yml").read_text(encoding="utf-8")
        self.assertIn("runs-on: ubuntu-latest", text)  # DEV-424 AC-3
        self.assertNotIn("macos", text)
        self.assertIn("Homebrew/actions/setup-homebrew", text)
        self.assertEqual(text.count("- 'Formula/**'"), 2)
        steps = [text.index(step) for step in ("cp Formula/agtoosa.rb", "brew install local/ci/agtoosa",
                                               'bin/agtoosa" version', "brew test local/ci/agtoosa")]
        self.assertEqual(steps, sorted(steps))
