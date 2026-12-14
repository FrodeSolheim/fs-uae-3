/*
 * Checks the translation of SDL game controller mappings to the universal
 * gamepad (libfsemu/src/emu/sdlmapping.h), prints what failed and exits with
 * 0 when everything passed. Built and run by make check. FS-UAE Launcher
 * tests the same cases (tests/input/test_sdl_mapping.py).
 */

#include <stdio.h>
#include <string.h>
#include <glib.h>

#include "sdlmapping.h"

#define GUID "030000005e0400008e02000010010000"
#define HEADER "[default]\ninclude = universal_gamepad\n"

static int g_failures = 0;

static void check(const char *mapping, const char *expected)
{
    char *result = fs_emu_sdl_mapping_to_config(mapping);
    const char *text = result ? result : "(null)";
    if (strcmp(text, expected) != 0) {
        printf("FAIL: %s\n--- got:\n%s\n--- expected:\n%s\n", mapping, text,
               expected);
        g_failures++;
    }
    g_free(result);
}

int main(int argc, char *argv[])
{
    /* Buttons, hats, whole axes and triggers on axes. */
    check(GUID ",Xbox 360 Controller,a:b0,b:b1,back:b6,dpdown:h0.4,"
          "dpleft:h0.8,dpright:h0.2,dpup:h0.1,guide:b8,leftshoulder:b4,"
          "leftstick:b9,lefttrigger:a2,leftx:a0,lefty:a1,rightshoulder:b5,"
          "rightstick:b10,righttrigger:a5,rightx:a3,righty:a4,start:b7,x:b2,"
          "y:b3,platform:Linux,",
          HEADER
          "button_0 = south_button\n"
          "button_1 = east_button\n"
          "button_6 = select_button\n"
          "hat_0_down = dpad_down\n"
          "hat_0_left = dpad_left\n"
          "hat_0_right = dpad_right\n"
          "hat_0_up = dpad_up\n"
          "button_8 = menu_button\n"
          "button_4 = left_shoulder\n"
          "button_9 = lstick_button\n"
          "axis_2_pos = left_trigger\n"
          "axis_0_neg = lstick_left\n"
          "axis_0_pos = lstick_right\n"
          "axis_1_neg = lstick_up\n"
          "axis_1_pos = lstick_down\n"
          "button_5 = right_shoulder\n"
          "button_10 = rstick_button\n"
          "axis_5_pos = right_trigger\n"
          "axis_3_neg = rstick_left\n"
          "axis_3_pos = rstick_right\n"
          "axis_4_neg = rstick_up\n"
          "axis_4_pos = rstick_down\n"
          "button_7 = start_button\n"
          "button_2 = west_button\n"
          "button_3 = north_button\n");
    /* Half axes as inputs: a d-pad on an axis, triggers on half an axis. */
    check(GUID ",Pad,dpleft:-a6,dpright:+a6,dpup:-a7,dpdown:+a7,"
          "lefttrigger:+a2,righttrigger:-a5",
          HEADER
          "axis_6_neg = dpad_left\n"
          "axis_6_pos = dpad_right\n"
          "axis_7_neg = dpad_up\n"
          "axis_7_pos = dpad_down\n"
          "axis_2_pos = left_trigger\n"
          "axis_5_neg = right_trigger\n");
    /* Inverted axes: a stick's ends swap, a trigger is pressed at neg. */
    check(GUID ",Pad,lefty:a1~,righttrigger:a5~",
          HEADER
          "axis_1_neg = lstick_down\n"
          "axis_1_pos = lstick_up\n"
          "axis_5_neg = right_trigger\n");
    /* Halves of a stick axis as outputs, from buttons, hats and axes. */
    check(GUID ",Pad,-leftx:b14,+leftx:b15,-lefty:h0.1,+lefty:h0.4,"
          "-rightx:-a3,+rightx:+a3,+righty:a4",
          HEADER
          "button_14 = lstick_left\n"
          "button_15 = lstick_right\n"
          "hat_0_up = lstick_up\n"
          "hat_0_down = lstick_down\n"
          "axis_3_neg = rstick_left\n"
          "axis_3_pos = rstick_right\n"
          "axis_4_pos = rstick_down\n");
    /* A whole stick axis from a button, a button from an axis. */
    check(GUID ",Pad,leftx:b3,a:a2,x:-a1",
          HEADER
          "button_3 = lstick_right\n"
          "axis_2_pos = south_button\n"
          "axis_1_neg = west_button\n");
    /* What the universal gamepad does not have, and what is not a binding,
     * is left out. */
    check(GUID ",Pad,a:b0,misc1:b11,paddle1:b12,touchpad:b13,crc:1234,"
          "hint:!SDL_GAMECONTROLLER_USE_BUTTON_LABELS:=1,sdk>=:29,"
          "platform:Windows",
          HEADER "button_0 = south_button\n");
    /* A half trigger as an output, and inputs that do not parse. */
    check(GUID ",Pad,+lefttrigger:b6,b:,x:bb,y:h0.3,back:h0,start:b4~,"
          "guide:q1,a:b0",
          HEADER "button_0 = south_button\n");
    /* No binding at all. */
    check(GUID ",Pad,platform:Linux,", "(null)");
    check(GUID ",Pad", "(null)");
    check(GUID, "(null)");
    check("", "(null)");

    if (g_failures) {
        printf("%d failed\n", g_failures);
        return 1;
    }
    return 0;
}
