"""Picking the light or dark sibling of a GTK theme."""


def variant(maderp, name, dark, installed):
    return maderp.theme_variant(name, dark, exists=lambda n: n in installed)


def test_mint_light_to_dark(maderp):
    installed = {"Mint-Y-Aqua", "Mint-Y-Dark-Aqua"}
    assert variant(maderp, "Mint-Y-Aqua", True, installed) == "Mint-Y-Dark-Aqua"


def test_mint_dark_to_light(maderp):
    installed = {"Mint-Y-Aqua", "Mint-Y-Dark-Aqua"}
    assert variant(maderp, "Mint-Y-Dark-Aqua", False, installed) == "Mint-Y-Aqua"


def test_plain_dash_dark_suffix(maderp):
    installed = {"Adwaita", "Adwaita-dark"}
    assert variant(maderp, "Adwaita", True, installed) == "Adwaita-dark"
    assert variant(maderp, "Adwaita-dark", False, installed) == "Adwaita"


def test_none_when_the_sibling_is_not_installed(maderp):
    assert variant(maderp, "Mint-Y-Aqua", True, {"Mint-Y-Aqua"}) is None
    assert variant(maderp, "Weird", True, {"Weird"}) is None
