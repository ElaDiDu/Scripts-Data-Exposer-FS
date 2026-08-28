#pragma once

#include <Windows.h>
#include <Xinput.h>

#pragma comment(lib, "Xinput.lib")

namespace InputState
{
enum class Device : int
{
    Keyboard = 0,
    XInputButton = 1,
    XInputTrigger = 2,
};

enum class Trigger : int
{
    Left = 0,
    Right = 1,
};

inline constexpr BYTE TRIGGER_THRESHOLD = 30;
inline constexpr int XINPUT_STANDARD_BUTTON_MASK =
    XINPUT_GAMEPAD_DPAD_UP
    | XINPUT_GAMEPAD_DPAD_DOWN
    | XINPUT_GAMEPAD_DPAD_LEFT
    | XINPUT_GAMEPAD_DPAD_RIGHT
    | XINPUT_GAMEPAD_START
    | XINPUT_GAMEPAD_BACK
    | XINPUT_GAMEPAD_LEFT_THUMB
    | XINPUT_GAMEPAD_RIGHT_THUMB
    | XINPUT_GAMEPAD_LEFT_SHOULDER
    | XINPUT_GAMEPAD_RIGHT_SHOULDER
    | XINPUT_GAMEPAD_A
    | XINPUT_GAMEPAD_B
    | XINPUT_GAMEPAD_X
    | XINPUT_GAMEPAD_Y;

inline bool isInputCodeValid(int device, int code)
{
    switch (static_cast<Device>(device))
    {
    case Device::Keyboard:
        return code >= 0x01 && code <= 0xFE;
    case Device::XInputButton:
        return code > 0
            && (code & ~XINPUT_STANDARD_BUTTON_MASK) == 0;
    case Device::XInputTrigger:
        return code == static_cast<int>(Trigger::Left)
            || code == static_cast<int>(Trigger::Right);
    }

    return false;
}

inline bool isGameFocused()
{
    const HWND foregroundWindow = GetForegroundWindow();
    if (foregroundWindow == nullptr)
        return false;

    DWORD foregroundProcessId = 0;
    GetWindowThreadProcessId(foregroundWindow, &foregroundProcessId);
    return foregroundProcessId == GetCurrentProcessId();
}

inline bool isXInputButtonDown(const XINPUT_GAMEPAD& gamepad, int code)
{
    if (!isInputCodeValid(static_cast<int>(Device::XInputButton), code))
        return false;

    const WORD buttonMask = static_cast<WORD>(code);
    return (gamepad.wButtons & buttonMask) == buttonMask;
}

inline bool isXInputTriggerDown(const XINPUT_GAMEPAD& gamepad, int code)
{
    if (code == static_cast<int>(Trigger::Left))
        return gamepad.bLeftTrigger > TRIGGER_THRESHOLD;
    if (code == static_cast<int>(Trigger::Right))
        return gamepad.bRightTrigger > TRIGGER_THRESHOLD;
    return false;
}

inline bool isInputDown(int device, int code)
{
    if (!isInputCodeValid(device, code) || !isGameFocused())
        return false;

    switch (static_cast<Device>(device))
    {
    case Device::Keyboard:
        return (GetAsyncKeyState(code) & 0x8000) != 0;
    case Device::XInputButton:
    case Device::XInputTrigger:
    {
        XINPUT_STATE state{};
        if (XInputGetState(0, &state) != ERROR_SUCCESS)
            return false;

        if (static_cast<Device>(device) == Device::XInputButton)
            return isXInputButtonDown(state.Gamepad, code);
        return isXInputTriggerDown(state.Gamepad, code);
    }
    }

    return false;
}
}
