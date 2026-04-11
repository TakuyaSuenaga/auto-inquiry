"""アプリケーション設定のローダー"""
from dataclasses import dataclass
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).parent.parent.parent / "config.yaml"

USE_CASES = ("customer_support", "helpdesk")


@dataclass
class AppConfig:
    shop_name: str = "サンプルショップ"
    use_case: str = "customer_support"

    def __post_init__(self) -> None:
        if self.use_case not in USE_CASES:
            raise ValueError(
                f"use_case は {USE_CASES} のいずれかを指定してください。得られた値: {self.use_case!r}"
            )


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    """config.yaml を読み込んで AppConfig を返す。ファイルが存在しない場合はデフォルト値を返す。"""
    if not path.exists():
        return AppConfig()
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return AppConfig(
        shop_name=data.get("shop_name", "サンプルショップ"),
        use_case=data.get("use_case", "customer_support"),
    )
