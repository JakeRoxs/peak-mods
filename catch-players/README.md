# Catch Players for PEAK

Reach out to catch a falling teammate before they drop out of reach. Catch Players is a BepInEx mod that adds this to PEAK’s existing reach action, with no extra keybind.

## How it works

Look toward a falling teammate and use **Reach**. The mod pulls them toward you if they’re within 4 metres and within 60° of where you’re looking. It doesn’t catch Scoutmasters or interfere with PEAK’s normal climbing and stuck-player assists.

The falling player’s client applies the pull. Install the mod on everyone who wants to be catchable.

## Installation

**Target:** PEAK 3.1.0 on Steam ([build 26542162](https://steamdb.info/patchnotes/26542162/)).

1. Install the [BepInEx pack for PEAK](https://thunderstore.io/c/peak/p/BepInEx/BepInExPack_PEAK/).
2. If upgrading, disable or remove the old Catch Players DLL. Both versions use the same plugin ID.
3. Extract the release ZIP into your game folder or mod manager profile so that `CatchPlayers.dll` lands in `BepInEx/plugins/`. If you built the DLL yourself, copy it there directly.
4. Launch PEAK with BepInEx and use a Steam-only lobby. To confirm the plugin loaded, look for `Catch Players loaded.` in `BepInEx/LogOutput.log`.

## Configuration

Edit `BepInEx/config/tony4twentys.Catch_Players.cfg` after launching the game once. Upgrades keep the same config file.

| Setting | Default | Effect |
| --- | ---: | --- |
| `[General] PullStrength` | `100` | Strength of the catch pull. Set to `0` to disable the added pull. |

## Build from source

Requires the .NET 10 SDK, a Steam installation of PEAK, and the PEAK BepInEx pack. The project finds PEAK in the default Steam library on Linux or Windows and uses `BepInEx/core/` from that installation. If BepInEx lives elsewhere, either set `BepInExCoreDir` or place `BepInEx.dll` and `0Harmony.dll` in `catch-players/.references/bepinex/`.

From the `peak-mods` repository root:

```sh
dotnet build catch-players/src/CatchPlayers/CatchPlayers.csproj -c Release
```

Output: `catch-players/src/CatchPlayers/bin/Release/netstandard2.1/CatchPlayers.dll`.

For a custom Steam library or mod manager profile, pass `-p:PeakDir=...` or `-p:BepInExCoreDir=...` to `dotnet build`, or put your paths in `catch-players/CatchPlayers.local.props` so your editor and the release packaging script can find them too:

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
