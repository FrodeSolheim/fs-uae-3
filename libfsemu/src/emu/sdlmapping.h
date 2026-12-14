/*
 * SDL game controller mappings ("<guid>,<name>,a:b0,leftx:a0,dpup:h0.1,...")
 * translated to the universal gamepad, as a .fs-uae-controller file maps a
 * joystick, for joysticks that no controller file maps. FS-UAE Launcher has
 * the same translation (fsgs/input/sdlmapping.py).
 *
 * GLib only, so that the test driver needs nothing else.
 */

#ifndef FS_EMU_SDLMAPPING_H
#define FS_EMU_SDLMAPPING_H

/* The [default] section of a controller file for the mapping:
 * "include = universal_gamepad" and an item per binding ("button_0 =
 * south_button", "axis_1_neg = lstick_up", "hat_0_left = dpad_left").
 * Bindings that the universal gamepad does not have (misc1, paddle1,
 * touchpad...) and fields that are not bindings (platform, crc...) are left
 * out. Returns a string to g_free, or NULL when no binding was translated. */
char *fs_emu_sdl_mapping_to_config(const char *mapping);

#endif /* FS_EMU_SDLMAPPING_H */
