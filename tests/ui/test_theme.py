from srace.ui.theme import CONFIG_DIR, THEME_NAMES, Theme, load_json


def relative_luminance(color) -> float:
    channels = []
    for value in (color.r, color.g, color.b):
        value = value / 255
        if value <= 0.03928:
            channels.append(value / 12.92)
        else:
            channels.append(((value + 0.055) / 1.055) ** 2.4)

    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(first, second) -> float:
    lighter, darker = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def test_both_themes_share_token_keys():
    dark = load_json(CONFIG_DIR / "themes" / "dark.json")["colors"]
    light = load_json(CONFIG_DIR / "themes" / "light.json")["colors"]

    assert dark.keys() == light.keys()


def test_text_tokens_meet_contrast(ui_config):
    for name in THEME_NAMES:
        theme = Theme(name, ui_config)

        assert contrast(theme["text"], theme["bg.base"]) >= 4.5
        assert contrast(theme["text.muted"], theme["bg.base"]) >= 3.0
        assert contrast(theme["accent"], theme["bg.base"]) >= 3.0


def test_switch_reloads_and_clears_cache(ui_config, display):
    theme = Theme("dark", ui_config)
    first = theme.text("LAP", "display", 20)

    theme.switch(theme.toggled_name())

    assert theme.name == "light"
    assert theme.version == 1
    assert theme.text("LAP", "display", 20) is not first


def test_text_cache_reuses_surfaces(ui_config, display):
    theme = Theme("dark", ui_config)

    assert theme.text("P1", "display_bold", 40) is theme.text("P1", "display_bold", 40)


def test_missing_token_is_none_not_drawn(ui_config):
    theme = Theme("light", ui_config)

    assert not theme.is_drawn("bg.lamp")
    assert theme.is_drawn("bg.tree")
