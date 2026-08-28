-- Copy this file into a character HKS test context and call
-- KeyboardExInputEnvSmokeTest() once per update. The Exposer debug console logs
-- only state transitions, not every frame.

local INPUT_TEST_ENV = 10005
local INPUT_TEST_DURATION_ENV = 10006
local INPUT_TEST_DEBUG_PRINT = 10001
local INPUT_TEST_KEYBOARD = 0
local INPUT_TEST_XINPUT_BUTTON = 1
local INPUT_TEST_XINPUT_TRIGGER = 2
local INPUT_TEST_TRIGGER_LEFT = 0
local INPUT_TEST_TRIGGER_RIGHT = 1
local INPUT_TEST_VK_H = 0x48
local INPUT_TEST_XINPUT_A = 0x1000

local InputTestPrevious = {}
local InputTestHLongPress = false

local function ReportInputTransition(name, device, code)
    local down = env(INPUT_TEST_ENV, device, code) == 1
    if InputTestPrevious[name] == down then
        return
    end

    InputTestPrevious[name] = down
    act(INPUT_TEST_DEBUG_PRINT, "[IsInputDown] " .. name .. "=" .. (down and "down" or "up"))
end

function KeyboardExInputEnvSmokeTest()
    ReportInputTransition("H", INPUT_TEST_KEYBOARD, INPUT_TEST_VK_H)
    ReportInputTransition("Gamepad_A", INPUT_TEST_XINPUT_BUTTON, INPUT_TEST_XINPUT_A)
    ReportInputTransition("Gamepad_LT", INPUT_TEST_XINPUT_TRIGGER, INPUT_TEST_TRIGGER_LEFT)
    ReportInputTransition("Gamepad_RT", INPUT_TEST_XINPUT_TRIGGER, INPUT_TEST_TRIGGER_RIGHT)

    local hDuration = env(INPUT_TEST_DURATION_ENV, INPUT_TEST_KEYBOARD, INPUT_TEST_VK_H)
    local hLongPress = hDuration >= 435
    if InputTestHLongPress ~= hLongPress then
        InputTestHLongPress = hLongPress
        act(
            INPUT_TEST_DEBUG_PRINT,
            "[InputDuration] H=" .. tostring(hDuration) .. "ms long=" .. (hLongPress and "true" or "false"))
    end
end
