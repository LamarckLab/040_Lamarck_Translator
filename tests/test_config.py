import json
from pathlib import Path

from lamarck_translator.config import (
    DEFAULT_MODEL,
    SUPERSEDED_MODELS,
    AppConfig,
    load_config,
    save_config,
)


def test_config_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    expected = AppConfig(model="test-model", clipboard_wait_ms=350)
    save_config(expected, path)
    assert load_config(path) == expected


def test_unknown_config_keys_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text('{"model": "demo", "future_key": true}', encoding="utf-8")
    assert load_config(path).model == "demo"


def test_a_superseded_default_model_is_replaced_and_written_back(tmp_path: Path) -> None:
    # The old default was put in config.json by the app, not chosen by anyone,
    # so an existing install must not stay pinned to it after an upgrade.
    path = tmp_path / "config.json"
    save_config(AppConfig(model="gpt-5.6-sol", pair_font_size=17), path)

    loaded = load_config(path)

    assert loaded.model == DEFAULT_MODEL
    assert loaded.pair_font_size == 17, "everything else is left alone"
    # Written back, so the next launch does not have to migrate it again.
    assert json.loads(path.read_text(encoding="utf-8"))["model"] == DEFAULT_MODEL


def test_a_model_the_user_chose_is_never_replaced(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    for chosen in ("gpt-6-astra", "gpt-6.2-terra", ""):
        save_config(AppConfig(model=chosen), path)
        assert load_config(path).model == chosen


def test_the_default_model_is_not_in_the_superseded_list() -> None:
    # Otherwise loading a fresh config would rewrite it on every launch.
    assert DEFAULT_MODEL not in SUPERSEDED_MODELS
