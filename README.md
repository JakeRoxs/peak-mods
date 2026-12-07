# PEAK Mods

One repository for independently versioned BepInEx mods for PEAK.

| Mod | Description |
| --- | --- |
| [Catch Players](catch-players/README.md) | Reach to catch a falling teammate. |

## Development and CI

- Use the .NET 10 SDK and install PEAK and the [BepInEx pack for PEAK](https://thunderstore.io/c/peak/p/BepInEx/BepInExPack_PEAK/) locally. See each mod’s README for its target game version and build setup.
- On pull requests and pushes to `main`, GitHub Actions lints workflows with `actionlint` and runs `python3 scripts/mods.py check` to validate mod versions and READMEs. This is **not** a compile or gameplay check: the hosted runner doesn’t have PEAK’s game assemblies.
- Keep game DLLs, reference copies, build output, and machine-specific `.local.props` out of Git. Build and test against a local copy of the target PEAK version.

## Add another mod

Put it in `<mod-slug>/src/<Project>/<Project>.csproj`, with one plugin project and a `<mod-slug>/README.md`. Use a lowercase, hyphenated slug and the default assembly name (the project file stem). Put the `[BepInPlugin(..., "X.Y.Z")]` declaration in `Plugin.cs` next to the project and match its version to `<Version>` in the project. CI finds projects in this layout automatically. Add the mod to the table above.

## Prepare a GitHub Release

Each mod uses a tag of the form `<mod-slug>-vX.Y.Z`. Check the mod's redistribution rights before publishing its source or binaries. Catch Players credits the original author, but no upstream redistribution permission is recorded here.

Once the GitHub remote is configured, build from the clean commit you intend to tag. For Catch Players 1.1.4, run from the repository root:

```sh
python3 scripts/mods.py check
python3 scripts/mods.py package catch-players
```

The ZIP at `artifacts/catch-players-v1.1.4.zip` contains only the mod DLL under `BepInEx/plugins/` and the mod README. It's a manual-install ZIP, not a Thunderstore package. Smoke-test the packaged DLL in the target game before publishing.

To prepare a draft after testing, push the version tag and attach the ZIP with the [GitHub CLI](https://cli.github.com/manual/gh_release_create):

```sh
git tag -a catch-players-v1.1.4 -m "Catch Players 1.1.4"
git push origin refs/tags/catch-players-v1.1.4
gh release create catch-players-v1.1.4 artifacts/catch-players-v1.1.4.zip \
  --verify-tag --draft --title "Catch Players v1.1.4" --notes-from-tag
```

Review compatibility and upgrade notes in the draft before publishing. Neither CI nor the packaging script publishes anything.
