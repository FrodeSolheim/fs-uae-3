#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include "sdlmapping.h"

#include <glib.h>
#include <stdlib.h>
#include <string.h>

/* An SDL binding's universal gamepad names: neg and pos for the ends of a
 * stick axis, pos alone for a button or a trigger. */
typedef struct sdl_output {
    const char *name;
    const char *neg;
    const char *pos;
} sdl_output;

static const sdl_output g_outputs[] = {
    {"a", NULL, "south_button"},
    {"b", NULL, "east_button"},
    {"x", NULL, "west_button"},
    {"y", NULL, "north_button"},
    {"back", NULL, "select_button"},
    {"guide", NULL, "menu_button"},
    {"start", NULL, "start_button"},
    {"leftstick", NULL, "lstick_button"},
    {"rightstick", NULL, "rstick_button"},
    {"leftshoulder", NULL, "left_shoulder"},
    {"rightshoulder", NULL, "right_shoulder"},
    {"dpup", NULL, "dpad_up"},
    {"dpdown", NULL, "dpad_down"},
    {"dpleft", NULL, "dpad_left"},
    {"dpright", NULL, "dpad_right"},
    {"leftx", "lstick_left", "lstick_right"},
    {"lefty", "lstick_up", "lstick_down"},
    {"rightx", "rstick_left", "rstick_right"},
    {"righty", "rstick_up", "rstick_down"},
    {"lefttrigger", NULL, "left_trigger"},
    {"righttrigger", NULL, "right_trigger"},
    {NULL, NULL, NULL},
};

static const sdl_output *find_output(const char *name)
{
    for (const sdl_output *output = g_outputs; output->name; output++) {
        if (strcmp(output->name, name) == 0) {
            return output;
        }
    }
    return NULL;
}

static const char *hat_direction(long mask)
{
    switch (mask) {
    case 1:
        return "up";
    case 2:
        return "right";
    case 4:
        return "down";
    case 8:
        return "left";
    }
    return NULL;
}

/* Parses a non-negative number at text; end is set past it. */
static int parse_index(const char *text, const char **end, long *out)
{
    if (*text < '0' || *text > '9') {
        return 0;
    }
    char *e;
    *out = strtol(text, &e, 10);
    *end = e;
    return 1;
}

/* Appends the items for one binding ("leftx:a0", "+rightx:b3", "dpup:h0.1",
 * "lefttrigger:+a2", "righty:a3~"). An input with one pressed end (a button,
 * a hat direction, half an axis) takes the output's pos name, or its neg name
 * for an output half ("-leftx"); a whole axis gives a stick axis both names,
 * swapped when inverted, and anything else its pos name at the end that
 * presses it. Returns whether the binding was translated. */
static int translate_binding(GString *out, const char *binding)
{
    const char *colon = strchr(binding, ':');
    if (colon == NULL) {
        return 0;
    }
    char *name = g_strndup(binding, colon - binding);
    const char *n = name;
    char output_half = 0;
    if (*n == '+' || *n == '-') {
        output_half = *n++;
    }
    const sdl_output *output = find_output(n);
    g_free(name);
    if (output == NULL || (output_half && output->neg == NULL)) {
        return 0;
    }
    const char *single = output_half == '-' ? output->neg : output->pos;
    int both_ends = output->neg != NULL && !output_half;

    const char *input = colon + 1;
    char input_half = 0;
    if (*input == '+' || *input == '-') {
        input_half = *input++;
    }
    char type = *input++;
    const char *end;
    long index;
    if (!parse_index(input, &end, &index)) {
        return 0;
    }
    if (type == 'b' && !input_half && *end == '\0') {
        g_string_append_printf(out, "button_%ld = %s\n", index, single);
        return 1;
    }
    if (type == 'h' && !input_half && *end == '.') {
        long mask;
        const char *direction = NULL;
        if (parse_index(end + 1, &end, &mask) && *end == '\0') {
            direction = hat_direction(mask);
        }
        if (direction == NULL) {
            return 0;
        }
        g_string_append_printf(
            out, "hat_%ld_%s = %s\n", index, direction, single);
        return 1;
    }
    if (type == 'a') {
        int inverted = *end == '~';
        if (inverted) {
            end++;
        }
        if (*end != '\0') {
            return 0;
        }
        if (input_half) {
            g_string_append_printf(out, "axis_%ld_%s = %s\n", index,
                                   input_half == '+' ? "pos" : "neg", single);
        } else if (both_ends) {
            g_string_append_printf(out, "axis_%ld_neg = %s\n", index,
                                   inverted ? output->pos : output->neg);
            g_string_append_printf(out, "axis_%ld_pos = %s\n", index,
                                   inverted ? output->neg : output->pos);
        } else {
            g_string_append_printf(out, "axis_%ld_%s = %s\n", index,
                                   inverted ? "neg" : "pos", single);
        }
        return 1;
    }
    return 0;
}

char *fs_emu_sdl_mapping_to_config(const char *mapping)
{
    if (mapping == NULL) {
        return NULL;
    }
    GString *out = g_string_new("[default]\ninclude = universal_gamepad\n");
    int translated = 0;
    char **fields = g_strsplit(mapping, ",", -1);
    /* The GUID and the name come first. */
    if (fields[0] != NULL && fields[1] != NULL) {
        for (char **field = fields + 2; *field; field++) {
            translated += translate_binding(out, g_strstrip(*field));
        }
    }
    g_strfreev(fields);
    return g_string_free(out, translated == 0);
}
