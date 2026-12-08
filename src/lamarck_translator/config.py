from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


DEFAULT_PROMPT = (
    "你是一名严谨的科研文献翻译助手。将用户提供的英文准确翻译为简体中文。"
    "保留蛋白质科学、结构生物学、机器学习和软件工程领域的专业术语、缩写、"
    "公式、残基编号、链名、文件名、路径、命令和参数；必要时在中文术语后用括号保留英文。"
    "不要扩写，不要加入原文没有的信息，不要使用 Markdown 标题，只输出译文。"
)

DEFAULT_MODEL = "gpt-6.2-sol"

# Models that earlier versions wrote into config.json as their default. The
# value was put there by the app, not chosen by the user, so leaving it alone
# would pin an existing install to a model nobody picked. Only these exact
# strings are replaced; anything else in the field is the user's own choice.
SUPERSEDED_MODELS = frozenset({"gpt-5.6-sol"})


@dataclass(slots=True)
class AppConfig:
    text_hotkey: str = "Alt+C"
    screenshot_hotkey: str = "Alt+S"
    model: str = DEFAULT_MODEL
    reasoning_effort: str = "high"
    timeout_seconds: int = 120
    clipboard_wait_ms: int = 220
    restore_clipboard: bool = True
    pair_font_size: int = 15
    theme: str = "system"
    prompt: str = DEFAULT_PROMPT


def config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    root = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    return root / "LamarckTranslator" / "config.json"


def load_config(path: Path | None = None) -> AppConfig:
    path = path or config_path()
    if not path.exists():
        cfg = AppConfig()
        save_config(cfg, path)
        return cfg

    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    allowed = {field.name for field in fields(AppConfig)}
    values = {key: value for key, value in raw.items() if key in allowed}
    config = AppConfig(**values)

    if config.model in SUPERSEDED_MODELS:
        config.model = DEFAULT_MODEL
        save_config(config, path)
    return config


def save_config(config: AppConfig, path: Path | None = None) -> None:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(asdict(config), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
