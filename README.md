# Scripts-Data-Exposer-FS
Adds functions to HKS that let you access more data about the game to use in your scripts.

See examples/tutorials in NewHksInfo.lua

## Game compatibility

- Supports Elden Ring WW 2.7.0.0 (Steam build 23850278).
- `WORLD_CHR_MAN_BASE` resolves the `WorldChrMan` instance through an AOB scan,
  so HKS pointer chains no longer depend on a version-specific executable RVA.
- Existing scripts that start a `GAME_BASE` chain with the previously documented
  `WorldChrMan` RVA (`0x3D65F88`) are translated automatically.

## Installation

1. Copy `Scripts-Data-Exposer-FS.dll` into your mod directory.
2. Add the DLL path to your Mod Engine `external_dlls` list.
3. Use the constants and examples in `NewHksInfo.lua` when authoring or updating
   HKS scripts. Existing scripts using the legacy `WorldChrMan` RVA remain
   compatible through the DLL translation layer.

Run DLL mods offline with anti-cheat disabled.

## Compatibility checks

After building the x64 Release configuration, the current executable signatures
and DLL initialization can be checked without starting the game's main thread:

```powershell
python tools/check_compatibility.py --exe "C:\path\to\eldenring.exe"
python tools/probe_dll_load.py --exe "C:\path\to\eldenring.exe" --dll "x64\Release\Scripts-Data-Exposer-FS.dll"
```

The load probe creates the game process suspended, loads the DLL, reports the
`DLL_PROCESS_ATTACH` result, and then terminates the suspended process.
