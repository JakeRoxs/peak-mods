"""Validate PEAK mods, build packages, and prepare GitHub release drafts."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from typing import cast
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
README_NAME = "README.md"
MOD_HELP = "mod folder name, e.g. catch-players"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = re.compile(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}")
PEAK_VERSION = re.compile(r"\d+(?:\.[A-Za-z0-9]+){1,3}")
PACKAGE_NAME = re.compile(r"\w{1,128}", re.ASCII)
BUILD_ID = re.compile(r"[1-9]\d*")
DEPENDENCY = re.compile(rf"{PACKAGE_NAME.pattern}-{PACKAGE_NAME.pattern}-{VERSION.pattern}")
PLUGIN_METADATA = re.compile(
    r'^\s*\[BepInPlugin\(\s*(?:\w+|"[^"]+")\s*,\s*"([^"\r\n]+)"\s*,\s*"([^"]+)"\s*\)\]',
    re.MULTILINE,
)


@dataclass(frozen=True)
class PackageArgs:
    thunderstore: bool
    both: bool
    peak_dir: Path | None
    bepinex_core_dir: Path | None
    output_dir: Path


class ParsedArgs(argparse.Namespace):
    command: str = ""
    mod: str = ""
    select: bool = False
    thunderstore: bool = False
    both: bool = False
    peak_dir: Path | None = None
    bepinex_core_dir: Path | None = None
    output_dir: Path = ROOT / "artifacts"
    title: str | None = None


def find_mods() -> dict[str, Path]:
    mods: dict[str, Path] = {}
    for project in sorted(ROOT.glob("*/src/*/*.csproj")):
        slug = project.relative_to(ROOT).parts[0]
        if not SLUG.fullmatch(slug) or slug in mods:
            raise ValueError(f"{slug}: expected a lowercase mod slug with one project")
        mods[slug] = project
    if not mods:
        raise ValueError("No mod projects found at <mod>/src/<Project>/<Project>.csproj")
    return mods


def validate(slug: str, project: Path) -> tuple[str, str]:
    versions = ET.parse(project).findall("./PropertyGroup/Version")
    version = (versions[0].text or "").strip() if len(versions) == 1 else ""
    if not VERSION.fullmatch(version):
        raise ValueError(f"{slug}: set one <Version> to a numeric X.Y.Z in {project.name}")

    plugins = list(PLUGIN_METADATA.finditer(project.with_name("Plugin.cs").read_text(encoding="utf-8")))
    if len(plugins) != 1 or plugins[0].group(2) != version or not (name := plugins[0].group(1).strip()):
        raise ValueError(f"{slug}: Plugin.cs must declare one BepInPlugin with version \"{version}\"")

    readme = ROOT / slug / README_NAME
    if not readme.is_file():
        raise ValueError(f"{slug}: README.md is required")
    _ = readme.read_text(encoding="utf-8")
    return name, version


def peak_target(mod_dir: Path) -> tuple[str, str]:
    path = mod_dir / "peak.json"
    target: object = cast(object, json.loads(path.read_text(encoding="utf-8")))
    if not isinstance(target, dict):
        raise ValueError(f"{path}: expected a JSON object")
    values = cast(dict[str, object], target)
    version = values.get("version")
    build = values.get("steam_build")
    if not isinstance(version, str) or not PEAK_VERSION.fullmatch(version):
        raise ValueError(f"{path}: invalid PEAK version")
    if not isinstance(build, str) or not BUILD_ID.fullmatch(build):
        raise ValueError(f"{path}: steam_build must be a string containing the Steam build ID")
    return version, build


def default_peak_install(steam_build: str) -> Path:
    library = os.environ.get("PEAK_INSTALLS_DIR")
    if library:
        steam = Path(library) / steam_build
    elif os.name == "nt":
        steam = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam"
    else:
        steam = Path.home() / ".local/share/Steam"
    return steam / "steamapps/common/PEAK"


def verify_peak_install(peak_dir: Path, expected_build: str) -> Path:
    manifest_path = peak_dir.parent.parent / "appmanifest_3527290.acf"
    managed = peak_dir / "PEAK_Data" / "Managed"
    if not manifest_path.is_file() or not (managed / "Assembly-CSharp.dll").is_file():
        raise ValueError(f"{peak_dir}: expected a Steam PEAK installation with its app manifest")
    manifest = manifest_path.read_text(encoding="utf-8")
    installs = re.findall(r'^\s*"installdir"\s+"([^"]+)"', manifest, re.MULTILINE | re.IGNORECASE)
    builds = re.findall(r'^\s*"buildid"\s+"(\d+)"', manifest, re.MULTILINE | re.IGNORECASE | re.ASCII)
    if installs != [peak_dir.name] or peak_dir.parent.name != "common" or len(builds) != 1:
        raise ValueError(f"{manifest_path}: does not identify the selected PEAK installation and build")
    if builds[0] != expected_build:
        raise ValueError(f"Expected PEAK Steam build {expected_build}, but found {builds[0]}")
    return managed


def thunderstore_files(package_dir: Path, version: str) -> list[Path]:
    manifest_path = package_dir / "manifest.json"
    icon = package_dir / "icon.png"
    manifest: object = cast(object, json.loads(manifest_path.read_text(encoding="utf-8")))
    if not isinstance(manifest, dict):
        raise ValueError(f"{manifest_path}: expected a JSON object")
    values = cast(dict[str, object], manifest)
    name = values.get("name")
    if not isinstance(name, str) or not PACKAGE_NAME.fullmatch(name):
        raise ValueError(f"{manifest_path}: invalid package name")
    if values.get("version_number") != version:
        raise ValueError(f"{manifest_path}: version_number must match {version}")
    description = values.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 250:
        raise ValueError(f"{manifest_path}: expected a description of 1–250 characters")
    if not isinstance(values.get("website_url"), str):
        raise ValueError(f"{manifest_path}: website_url must be a string (it can be empty)")
    dependencies = values.get("dependencies")
    if not isinstance(dependencies, list) or not all(
        isinstance(dep, str) and DEPENDENCY.fullmatch(dep) for dep in cast(list[object], dependencies)
    ):
        raise ValueError(f"{manifest_path}: dependencies must use Team-Package-X.Y.Z")
    with icon.open("rb") as image:
        header = image.read(24)
    if (
        len(header) != 24
        or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        or struct.unpack(">II", header[16:]) != (256, 256)
    ):
        raise ValueError(f"{icon}: expected a 256×256 PNG")
    files = [manifest_path, icon]
    changelog = package_dir / "CHANGELOG.md"
    if changelog.is_file():
        _ = changelog.read_text(encoding="utf-8")
        files.append(changelog)
    return files


def package(slug: str, project: Path, version: str, args: PackageArgs) -> list[Path]:
    mod_dir = ROOT / slug
    peak_version, steam_build = peak_target(mod_dir)
    peak_dir = (args.peak_dir or default_peak_install(steam_build)).expanduser().resolve()
    managed = verify_peak_install(peak_dir, steam_build)
    variants: list[tuple[str, str, list[Path]]] = []
    if not args.thunderstore:
        variants.append(("manual", "BepInEx/plugins", []))
    if args.thunderstore or args.both:
        variants.append(("thunderstore", "plugins", thunderstore_files(mod_dir / "thunderstore", version)))

    artifacts = args.output_dir.expanduser().resolve()
    prefix = f"{slug}-v{version}-peak-{peak_version}-steam-{steam_build}"
    archives: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="peak-mods-") as work:
        output = Path(work) / "build"
        properties = [f"-p:PeakDir={peak_dir}", f"-p:GameManagedDir={managed}"]
        if args.bepinex_core_dir:
            properties.append(f"-p:BepInExCoreDir={args.bepinex_core_dir.expanduser().resolve()}")
        _ = subprocess.run(
            ["dotnet", "build", str(project), "-c", "Release", "--no-incremental", "-o", str(output), *properties],
            cwd=ROOT,
            check=True,
        )
        plugin = output / f"{project.stem}.dll"
        if not plugin.is_file() or not plugin.stat().st_size:
            raise ValueError(f"{slug}: build did not produce {plugin.name}")
        artifacts.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=artifacts) as staging:
            for kind, plugin_dir, extra_files in variants:
                staged = Path(staging) / f"{prefix}-{kind}.zip"
                with ZipFile(staged, "w", compression=ZIP_DEFLATED) as release:
                    release.write(plugin, f"{plugin_dir}/{plugin.name}")
                    release.write(mod_dir / README_NAME, README_NAME)
                    for file in extra_files:
                        release.write(file, file.name)
            for staged in sorted(Path(staging).iterdir()):
                archive = staged.replace(artifacts / staged.name)
                archives.append(archive)
                print(f"Built {archive}")
    return archives


def prepare_release(tag: str) -> None:
    def read(*command: str) -> str:
        return subprocess.check_output(command, cwd=ROOT, text=True).strip()

    if read("git", "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Commit or move uncommitted files before building a release")
    commit = read("git", "rev-parse", "HEAD")
    try:
        remote_commit = read("gh", "api", f"repos/{{owner}}/{{repo}}/commits/refs%2Ftags%2F{tag}", "--jq", ".sha")
    except subprocess.CalledProcessError as error:
        raise ValueError(f"Could not resolve {tag} on GitHub; push the tag and check gh authentication") from error
    if remote_commit != commit:
        raise ValueError(f"GitHub tag {tag} points to {remote_commit}, not the checked-out commit {commit}")

    existing = subprocess.run(
        ["gh", "release", "view", tag, "--json", "url", "--jq", ".url"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if existing.returncode == 0:
        raise ValueError(f"Release already exists and was not changed: {existing.stdout.strip()}")
    if (existing.returncode, existing.stderr.strip()) != (1, "release not found"):
        raise ValueError(existing.stderr.strip() or f"Could not check for existing release {tag}")


def release_notes(changelog: Path, version: str) -> str:
    if not changelog.exists():
        return ""
    versions = {version, f"v{version}", f"[{version}]", f"[v{version}]"}
    lines: list[str] = []
    found = 0
    in_section = False
    for line in changelog.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.startswith(("## ", "##\t")) and (heading := line[3:].split(maxsplit=2)):
            in_section = heading[0] in versions and (
                len(heading) == 1 or (len(heading) == 3 and heading[1] in {"-", "–", "—"})
            )
            if in_section:
                found += 1
        elif in_section:
            lines.append(line)
    if found != 1:
        raise ValueError(f"{changelog}: expected one '## {version}' section")
    notes = "".join(lines).strip("\n")
    if not notes.strip():
        raise ValueError(f"{changelog}: the '## {version}' section is empty")
    return notes


def create_draft(tag: str, title: str, notes: str, archives: list[Path]) -> None:
    _ = subprocess.run(
        [
            "gh", "release", "create", tag, "--verify-tag", "--draft",
            "--title", title, "--notes-file", "-", *map(str, archives),
        ],
        cwd=ROOT,
        input=notes,
        text=True,
        check=True,
    )


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    _ = commands.add_parser("check", help="validate mod versions, PEAK targets, READMEs, and Thunderstore metadata")
    release_tag = commands.add_parser("release-tag", help="validate one mod and print its release tag")
    _ = release_tag.add_argument("mod", help=MOD_HELP)
    release_info = commands.add_parser("release-info", help="validate one mod and print its release metadata as JSON")
    _ = release_info.add_argument("mod", help=MOD_HELP)
    pack = commands.add_parser("package", help="build and zip one mod")
    release = commands.add_parser("release", help="build both ZIPs and attach them to a new GitHub draft")
    _ = release.add_argument("--title", help="override the default release title")
    variants = pack.add_mutually_exclusive_group()
    _ = variants.add_argument("--thunderstore", action="store_true", help="build only the Thunderstore ZIP")
    _ = variants.add_argument("--both", action="store_true", help="build both ZIPs with the same plugin DLL")
    for command in (pack, release):
        selection = command.add_mutually_exclusive_group(required=True)
        _ = selection.add_argument("mod", nargs="?", default="", help=MOD_HELP)
        _ = selection.add_argument("--select", action="store_true", help="choose a mod from a terminal menu")
        _ = command.add_argument(
            "--peak-dir",
            type=Path,
            default=Path(os.environ["PEAK_DIR"]) if os.environ.get("PEAK_DIR") else None,
            help="path to a Steam PEAK install",
        )
        _ = command.add_argument(
            "--bepinex-core-dir",
            type=Path,
            default=Path(os.environ["BEPINEX_CORE_DIR"]) if os.environ.get("BEPINEX_CORE_DIR") else None,
        )
        _ = command.add_argument("--output-dir", type=Path, default=ROOT / "artifacts")
    return parser


def check_mods(mods: dict[str, Path]) -> None:
    for slug, project in mods.items():
        _, version = validate(slug, project)
        peak_version, steam_build = peak_target(ROOT / slug)
        package_dir = ROOT / slug / "thunderstore"
        if package_dir.is_dir():
            _ = thunderstore_files(package_dir, version)
        print(f"{slug}: v{version} — PEAK {peak_version} (Steam build {steam_build})")


def select_mod(mods: dict[str, Path]) -> str | None:
    choices = {str(number): slug for number, slug in enumerate(sorted(mods), start=1)}
    for number, slug in choices.items():
        print(f"  {number}. {slug}")
    while True:
        try:
            answer = input("Select a mod by number (q to cancel): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if answer in choices:
            return choices[answer]
        if answer == "q":
            return None
        print("Enter a listed number or q to cancel.")


def run_mod_command(args: ParsedArgs, mods: dict[str, Path]) -> None:
    if args.mod not in mods:
        raise ValueError(f"Unknown mod '{args.mod}'. Available: {', '.join(mods)}")
    project = mods[args.mod]
    name, version = validate(args.mod, project)
    tag = f"{args.mod}-v{version}"
    title = args.title or f"{name} v{version}"
    mod_dir = ROOT / args.mod
    notes = ""
    if args.command in {"release-info", "release"}:
        notes = release_notes(mod_dir / "thunderstore" / "CHANGELOG.md", version)
    if args.command in {"release-tag", "release-info"}:
        _ = peak_target(mod_dir)
        _ = thunderstore_files(mod_dir / "thunderstore", version)
        print(tag if args.command == "release-tag" else json.dumps({"tag": tag, "title": title, "notes": notes}))
        return

    is_release = args.command == "release"
    if is_release:
        prepare_release(tag)
    archives = package(
        args.mod,
        project,
        version,
        PackageArgs(
            thunderstore=args.thunderstore,
            both=args.both or is_release,
            peak_dir=args.peak_dir,
            bepinex_core_dir=args.bepinex_core_dir,
            output_dir=args.output_dir,
        ),
    )
    if is_release:
        create_draft(tag, title, notes, archives)


def dispatch(args: ParsedArgs) -> None:
    mods = find_mods()
    if args.command == "check":
        check_mods(mods)
    else:
        if args.select:
            slug = select_mod(mods)
            if slug is None:
                print("Cancelled.")
                return
            args.mod = slug
        run_mod_command(args, mods)


def main() -> None:
    parser = create_parser()
    args = parser.parse_args(namespace=ParsedArgs())
    try:
        dispatch(args)
    except (OSError, ValueError, ET.ParseError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
