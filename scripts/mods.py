"""Validate PEAK mods and build manual-install release ZIPs."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
PLUGIN_VERSION = re.compile(
    r'^\s*\[BepInPlugin\(\s*(?:\w+|"[^"]+")\s*,\s*"[^"]+"\s*,\s*"([^"]+)"\s*\)\]',
    re.MULTILINE,
)


def find_mods():
    mods = {}
    for project in sorted(ROOT.glob("*/src/*/*.csproj")):
        slug = project.relative_to(ROOT).parts[0]
        if not SLUG.fullmatch(slug) or slug in mods:
            raise ValueError(f"{slug}: expected a lowercase mod slug with one project")
        mods[slug] = project
    if not mods:
        raise ValueError("No mod projects found at <mod>/src/<Project>/<Project>.csproj")
    return mods


def validate(slug, project):
    versions = ET.parse(project).findall("./PropertyGroup/Version")
    version = (versions[0].text or "").strip() if len(versions) == 1 else ""
    if not VERSION.fullmatch(version):
        raise ValueError(f"{slug}: set one <Version> to a numeric X.Y.Z in {project.name}")

    plugin_versions = PLUGIN_VERSION.findall(project.with_name("Plugin.cs").read_text(encoding="utf-8"))
    if plugin_versions != [version]:
        raise ValueError(f"{slug}: Plugin.cs must declare one BepInPlugin with version \"{version}\"")

    if not (ROOT / slug / "README.md").is_file():
        raise ValueError(f"{slug}: README.md is required")
    return version


def package(slug, project, version):
    mod_dir = ROOT / slug
    artifacts = ROOT / "artifacts"
    archive = artifacts / f"{slug}-v{version}.zip"
    with tempfile.TemporaryDirectory(prefix="peak-mods-") as work:
        output = Path(work) / "build"
        subprocess.run(
            ["dotnet", "build", str(project), "-c", "Release", "--no-incremental", "-o", str(output)],
            cwd=ROOT,
            check=True,
        )
        plugin = output / f"{project.stem}.dll"
        if not plugin.is_file() or not plugin.stat().st_size:
            raise ValueError(f"{slug}: build did not produce {plugin.name}")
        artifacts.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=artifacts) as staging:
            staged = Path(staging) / archive.name
            with ZipFile(staged, "w", compression=ZIP_DEFLATED) as release:
                release.write(plugin, f"BepInEx/plugins/{plugin.name}")
                release.write(mod_dir / "README.md", "README.md")
            staged.replace(archive)
    print(f"Built {archive.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="validate all mod versions and READMEs")
    pack = commands.add_parser("package", help="build and zip one mod")
    pack.add_argument("mod", help="mod folder name, e.g. catch-players")
    args = parser.parse_args()

    try:
        mods = find_mods()
        if args.command == "check":
            for slug, project in mods.items():
                print(f"{slug}: v{validate(slug, project)}")
        else:
            if args.mod not in mods:
                raise ValueError(f"Unknown mod '{args.mod}'. Available: {', '.join(mods)}")
            project = mods[args.mod]
            package(args.mod, project, validate(args.mod, project))
    except (OSError, ValueError, ET.ParseError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
