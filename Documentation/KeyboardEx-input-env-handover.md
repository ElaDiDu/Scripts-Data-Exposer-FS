# KeyboardEx Input Env Handover

- Goal: replace the current KeyboardEx.dll + SpEffect.csv + KeyboardEx.lua bridge with a direct HKS env in Scripts-Data-Exposer-FS.
- Current KeyboardEx revision before dependency cleanup: `1bf17889f5abf7e8589f58ec317ab4e1a3d04fc7`.
- Current Scripts-Data-Exposer-FS revision: `cb7fb4a4bd200d79df954a01315b4368086bec71`.
- KeyboardEx now reads keyboard with `GetAsyncKeyState`, gamepad with `XInputGetState(0, ...)`, then applies/removes SpEffects on `main_player`.
- Existing script surface uses `Param_hks/KeyboardEx.lua`: `IsKeyPressed(name)` and `IsComboPressed(combo)` query `env(GetSpEffectID, effectID)`.
- Exposer extension point: `game/HksState.h::newEnvFunc` handles custom env IDs, then `LuaHks_env` falls back to original `hksEnv`.
- Exposer hook point: `hksSetCGlobalsHookFunc` calls `hksSetCGlobals` and re-registers global `env` / `act` closures.
- Proposed env: `IsInputDown = 10005`, args `<device>, <code>`, returns `1.0` for down and `0.0` for up.
- Proposed devices: `INPUT_KEYBOARD = 0`, `INPUT_XINPUT_BUTTON = 1`, `INPUT_XINPUT_TRIGGER = 2`.
- Suggested implementation Module: `game/InputState.h`, keeping focus check, keyboard read, XInput read, and trigger threshold out of `newEnvFunc`.
- `act` is not needed for state checks; reserve it only for later edge-trigger cache reset or debug actions.
- Watchout: `LuaHks_env` currently returns `0` early when `getHksChrInsOwner` fails; `IsInputDown` can be made global by reading `envId` before requiring ChrIns.
- Suggested Lua call: `env(IsInputDown, INPUT_KEYBOARD, 0x48)` for `VK_H`.
- Suggested XInput call: `env(IsInputDown, INPUT_XINPUT_BUTTON, 0x1000)` for A button.
- Validation: add temporary HKS debug prints via `act(ExposeDebugPrint, ...)`, then test keyboard and controller in-game on ER WW `2.7.0.0`.
- Completion target: remove GoldenAge dependency on `dll/KeyboardEx/KeyboardEx.dll`, `Param_hks/KeyboardEx.lua`, and `Param_hks/SpEffect.csv` once direct env is proven.

## Implementation status — 2026-08-29

- Implemented `IsInputDown = 10005` in `game/HksState.h`.
- Implemented `InputDuration = 10006`, returning held milliseconds with native
  `ActionDuration`-style comparisons (`>= 435` means 0.435 seconds).
- Added `game/InputState.h` with process-focus filtering, `GetAsyncKeyState`,
  `XInputGetState(0, ...)`, standard button-mask validation, and the original
  strict `> 30` trigger threshold.
- `LuaHks_env` now dispatches `IsInputDown` before resolving ChrIns, so this env
  is global while existing env behavior remains character-bound.
- Added HKS constants/examples to `NewHksInfo.lua` and API documentation to
  `README.md`.
- Added `tools/input_state_harness.cpp` for deterministic code, button-mask, and
  trigger-threshold boundary tests.
- Added `Documentation/KeyboardEx-input-env-smoke-test.lua` for transition-only
  keyboard/controller logging during the human gameplay gate.
- Automated results: input harness PASS; Release x64 build PASS; ER 2.7.0 AOB
  compatibility PASS; XInput/User32 imports present; suspended-game DLL load PASS.
- Human gate still pending: verify keyboard, controller button, both triggers,
  and focus-loss behavior in live gameplay. Do not remove the three GoldenAge
  KeyboardEx bridge dependencies until that gate passes.
