# PEAK Mods

One repository for independently versioned BepInEx mods for PEAK.

| Mod | Description |
| --- | --- |
| [Catch Players](catch-players/README.md) | Reach to catch a falling teammate. |

## Development and CI

- Use the .NET 10 SDK and install PEAK and the [BepInEx pack for PEAK](https://thunderstore.io/c/peak/p/BepInEx/BepInExPack_PEAK/) locally. See each mod’s README for its target game version and build setup.
- On pull requests and pushes to `main`, GitHub Actions lints workflows with `actionlint` and runs `python3 scripts/mods.py check` to validate mod versions, PEAK target metadata, READMEs, and Thunderstore metadata. This is **not** a compile or gameplay check: the hosted runner doesn’t have PEAK’s game assemblies.
- Keep game DLLs, reference copies, build output, and machine-specific `.local.props` out of Git. Build and test against a local copy of the target PEAK version.

## Add another mod

Put it in `<mod-slug>/src/<Project>/<Project>.csproj`, with one plugin project and a `<mod-slug>/README.md`. Use a lowercase, hyphenated slug and the default assembly name (the project file stem). Put the `[BepInPlugin(..., "X.Y.Z")]` declaration in `Plugin.cs` next to the project and match its version to `<Version>` in the project. CI finds projects in this layout automatically. Add the mod to the table above.

Copy `catch-players/peak.json` to the new mod and set its target PEAK version and Steam build ID. Builds verify the Steam build ID against the installed game's app manifest. When changing the target, update the mod README and Thunderstore description as well.

## Build both ZIPs locally

From the repository root:

```sh
python3 scripts/mods.py package catch-players --both
```

This checks the installed Steam build, compiles the mod once, and writes both packages to `artifacts/`:

- `catch-players-v1.1.4-peak-3.1.0-steam-26542162-manual.zip`
- `catch-players-v1.1.4-peak-3.1.0-steam-26542162-thunderstore.zip`

For a custom Steam library, pass `--peak-dir` or set `PEAK_DIR`. For a custom loader path, pass `--bepinex-core-dir` or set `BEPINEX_CORE_DIR`. If you keep multiple PEAK versions, `PEAK_INSTALLS_DIR` lets the script select `<steam_build>/steamapps/common/PEAK` under that directory.

Packaging doesn't publish anything. GitHub Actions only runs validation; no self-hosted runner is needed.

## Prepare a GitHub Release

Each mod uses a tag of the form `<mod-slug>-vX.Y.Z`. Check the mod's redistribution rights before publishing its source or binaries. Catch Players credits the original author, but no upstream redistribution permission is recorded here.

Once the GitHub remote is configured, build from the clean commit you intend to tag. For Catch Players 1.1.4, run from the repository root:

```sh
python3 scripts/mods.py check
python3 scripts/mods.py package catch-players
```

The `-manual.zip` contains only the mod DLL under `BepInEx/plugins/` and the mod README. Smoke-test the packaged DLL in the target game before publishing.

To prepare a draft after testing, push the version tag and attach the ZIP with the [GitHub CLI](https://cli.github.com/manual/gh_release_create):

```sh
git tag -a catch-players-v1.1.4 -m "Catch Players 1.1.4"
git push origin refs/tags/catch-players-v1.1.4
gh release create catch-players-v1.1.4 artifacts/catch-players-v1.1.4-peak-3.1.0-steam-26542162-manual.zip \
  --verify-tag --draft --title "Catch Players v1.1.4" --notes-from-tag
```

Review compatibility and upgrade notes in the draft before publishing. Neither CI nor the packaging script publishes anything.

## Prepare a Thunderstore upload

```sh
python3 scripts/mods.py check
python3 scripts/mods.py package catch-players --thunderstore
```

Use `artifacts/catch-players-v1.1.4-peak-3.1.0-steam-26542162-thunderstore.zip`, not the manual-install ZIP. It contains `manifest.json`, `icon.png`, `README.md`, and `CHANGELOG.md` at the root and the DLL under `plugins/`. The manifest declares the PEAK BepInEx pack as a dependency; no game or loader DLLs are bundled.

1. Confirm redistribution rights and test the ZIP using **Import local mod** in a clean PEAK profile. Check that the plugin loads and test catching another player in a Steam lobby.
2. Sign in to the [Thunderstore upload page](https://thunderstore.io/package/create/). Select your own **Team**, **PEAK** as the community, **Quality Of Life** as the category, and **No** for NSFW. Attach the Thunderstore ZIP and review before submitting.
3. This is a separate `Catch_Players_Updated` listing, not an update to the original author's listing. Keep the same team and package name for future uploads; bump the version in the project, `Plugin.cs`, and `catch-players/thunderstore/manifest.json`, then update the changelog and rebuild.

For another mod, add `thunderstore/manifest.json` and `thunderstore/icon.png` (256 × 256) inside its folder; `thunderstore/CHANGELOG.md` is optional. Packaging uses the mod’s existing `README.md`.
