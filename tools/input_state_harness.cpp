#include "../game/InputState.h"

#include <chrono>
#include <cmath>
#include <iostream>

namespace
{
int fail(const char* message)
{
    std::cerr << "FAIL: " << message << '\n';
    return 1;
}
}

int main()
{
    using InputState::Device;
    using InputState::Trigger;

    if (!InputState::isInputCodeValid(static_cast<int>(Device::Keyboard), 0x48))
        return fail("VK_H was rejected");
    if (InputState::isInputCodeValid(static_cast<int>(Device::Keyboard), 0))
        return fail("invalid keyboard code was accepted");
    if (!InputState::isInputCodeValid(
            static_cast<int>(Device::XInputButton),
            XINPUT_GAMEPAD_A | XINPUT_GAMEPAD_B))
        return fail("valid combined XInput mask was rejected");
    if (InputState::isInputCodeValid(static_cast<int>(Device::XInputButton), 0x0400))
        return fail("reserved XInput button bit was accepted");
    if (InputState::isInputCodeValid(static_cast<int>(Device::XInputTrigger), 2))
        return fail("invalid trigger code was accepted");
    if (InputState::isInputCodeValid(99, 1))
        return fail("invalid input device was accepted");

    XINPUT_GAMEPAD gamepad{};
    gamepad.wButtons = XINPUT_GAMEPAD_A;
    if (!InputState::isXInputButtonDown(gamepad, XINPUT_GAMEPAD_A))
        return fail("pressed A button was not detected");
    if (InputState::isXInputButtonDown(
            gamepad,
            XINPUT_GAMEPAD_A | XINPUT_GAMEPAD_B))
        return fail("partial combined button mask was accepted");

    gamepad.wButtons |= XINPUT_GAMEPAD_B;
    if (!InputState::isXInputButtonDown(
            gamepad,
            XINPUT_GAMEPAD_A | XINPUT_GAMEPAD_B))
        return fail("complete combined button mask was not detected");

    gamepad.bLeftTrigger = InputState::TRIGGER_THRESHOLD;
    if (InputState::isXInputTriggerDown(
            gamepad,
            static_cast<int>(Trigger::Left)))
        return fail("trigger threshold should be strictly greater than 30");

    gamepad.bLeftTrigger = InputState::TRIGGER_THRESHOLD + 1;
    if (!InputState::isXInputTriggerDown(
            gamepad,
            static_cast<int>(Trigger::Left)))
        return fail("left trigger above threshold was not detected");
    if (InputState::isXInputTriggerDown(gamepad, 2))
        return fail("invalid trigger code reported as down");

    InputState::HoldTracker holdTracker;
    const InputState::Clock::time_point start{};
    if (holdTracker.update(false, start) != 0.0f)
        return fail("released duration did not start at zero");
    if (holdTracker.update(true, start) != 1.0f)
        return fail("first down observation was not immediately positive");

    const float duration = holdTracker.update(
        true,
        start + std::chrono::milliseconds(435));
    if (std::fabs(duration - 435.0f) > 0.01f)
        return fail("held duration was not reported in milliseconds");
    if (holdTracker.update(false, start + std::chrono::milliseconds(436)) != 0.0f)
        return fail("held duration did not reset on release");
    if (holdTracker.update(true, start + std::chrono::milliseconds(500)) != 1.0f)
        return fail("held duration did not restart after release");

    std::cout << "PASS: input codes, masks, trigger threshold, and held milliseconds\n";
    return 0;
}
