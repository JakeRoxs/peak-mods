# Catch Players for PEAK

Reach out to catch a falling teammate before they drop out of reach. Catch Players is a BepInEx mod that adds this to PEAK’s existing reach action, with no extra keybind.

This is an unofficial update of the original Catch Players mod by tony4twenty.

## How it works

Look toward a falling teammate and use **Reach**. The mod pulls them toward you if they’re within the configured distance and angle. It doesn’t catch Scoutmasters or interfere with PEAK’s normal climbing and stuck-player assists.

The falling player’s client applies the pull. Install the mod on everyone who wants to be catchable.

## Installation

**Target:** PEAK 3.1.0–3.2.0 on Steam ([3.1.0, build 26542162](https://steamdb.info/patchnotes/26542162/); [3.2.0, build 27441198](https://steamdb.info/patchnotes/27441198/)).

**Upgrading?** Disable or remove the original Catch Players package or DLL first. Both versions use the same plugin ID and config file; do not install both in one profile.

- **Mod manager:** Install **Catch Players Updated** in your PEAK profile. The manager installs the PEAK BepInEx pack as a dependency. Launch PEAK with the modded profile.
- **Manual:** Install the [BepInEx pack for PEAK](https://thunderstore.io/c/peak/p/BepInEx/BepInExPack_PEAK/), then copy `CatchPlayers.dll` from the ZIP into `BepInEx/plugins/` in your PEAK installation.

Use a Steam-only lobby. To confirm the plugin loaded, look for `Catch Players loaded.` in `BepInEx/LogOutput.log`.

## Configuration

Edit `BepInEx/config/tony4twentys.Catch_Players.cfg` after launching the game once. Upgrades keep the same config file.

| Setting | Default | Effect |
| --- | ---: | --- |
| `[General] PullStrength` | `100` | Strength of the catch pull. Set to `0` to disable the added pull. |
| `[General] CatchDistance` | `4` | Maximum catch distance in metres (0–100). |
| `[General] CatchAngle` | `60` | Maximum angle in degrees from where you’re looking (0–180). |

## Build from source

Requires the .NET 10 SDK, a Steam installation of PEAK, and the PEAK BepInEx pack. The project finds PEAK in the default Steam library on Linux or Windows and uses `BepInEx/core/` from that installation. If BepInEx lives elsewhere, either set `BepInExCoreDir` or place `BepInEx.dll` and `0Harmony.dll` in `catch-players/.references/bepinex/`.

From the `peak-mods` repository root:

```sh
dotnet build catch-players/src/CatchPlayers/CatchPlayers.csproj -c Release
```

Output: `catch-players/src/CatchPlayers/bin/Release/netstandard2.1/CatchPlayers.dll`.

For a custom Steam library or mod manager profile, pass `-p:PeakDir=...` or `-p:BepInExCoreDir=...` to `dotnet build`, or put those paths in `catch-players/CatchPlayers.local.props` so your editor can find them too. For the packaging script, use `--peak-dir` and `--bepinex-core-dir` to select custom paths.

```xml
<Project>
  <PropertyGroup>
    <PeakDir>/path/to/PEAK</PeakDir>
    <BepInExCoreDir>/path/to/BepInEx/core</BepInExCoreDir>
  </PropertyGroup>
</Project>
```

## Credits

Originally created by [tony4twenty](https://thunderstore.io/c/peak/p/tony4twenty/Catch_Players/).
