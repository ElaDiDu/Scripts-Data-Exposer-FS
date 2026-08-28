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
