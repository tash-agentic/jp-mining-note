"""
Config file used for both build.py and install.py
"""

CONFIG = {
    # you need dart-sass!
    "sass-path": "sass",

    # A custom options file specified by the user.
    # To use this, copy the existing `config/jpmn_opts.jsonc` into
    #  a different file, say, `config/user_jpmn_opts.jsonc`,
    #  and then set the value to "user_jpmn_opts.jsonc".
    # Rooted under (root)/config.
    "opts-path": "jpmn_opts.jsonc",

    # Rooted under (root)
    # Ignores folder if it doesn't exist.
    "templates-override-folder": "overrides",

    "compile-options": {
        # toggles whether keybinds can be used or not
        "keybinds-enabled": True,

        # toggles whether the runtime options should be read from a file or not.
        "hardcoded-runtime-options": True,

        # forces the behavior of the cards to act
        # as if the field is filled or not filled
        "always-filled-fields": [],
        "never-filled-fields": [],

        # Where the external links are placed
        # Available options: "Primary Definition", "Extra Info"
        #"external-links-position": "Primary Definition",
        "external-links-position": "Extra Info",

        # Adds an external links section to the "Extra Info" field.
        # Disabled to cut Extra Info external-link markup and unused _icon_* media.
        "external-links": {},


        # Option to have custom CSS.
        # The last takes priorty over the first,
        # i.e. the "extra" folder takes priority over base in
        #   `["base", "responsive", "dictionaries" "extra"]`
        # Don't remove "base" unless you know what you're doing.
        "css-folders": ["base", "responsive", "dictionaries", "extra"],


        # Allows modules that didn't come with the note to be used.
        # Additionally, allows custom re-ordering of modules.
        # WARNING: if you are using other people's modules,
        #  make sure you only run modules from people you trust!
        # WARNING: You now have the ability to reorder the module execution.
        #  Do not re-order the default modules, unless you know what you are doing!
        "allow-user-defined-modules": False,

        "enabled-modules": [
            # This is a debugging tool, so this is disabled by default.
            #"time-performance",
            "sent-utils",
            "kanji-hover",
            "auto-pitch-accent",

            # HIGHLY RECOMMENDED to have this enabled if you want a nice looking card
            # (unless you are not using images in your cards whatsoever.)
            # If you do not want to use `img-utils`, at least use `img-utils-minimal`.
            "img-utils",
            #"img-utils-minimal",

            "customize-open-fields",
            "word-indicators",
            "info-circle-utils",
            "fix-ruby-positioning",
        ],

    },
}
