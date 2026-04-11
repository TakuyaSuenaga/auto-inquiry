"""AppConfig と load_config() のテスト"""
import pytest
import yaml

from src.auto_inquiry.config import AppConfig, load_config


class TestAppConfigDefaults:
    def test_default_shop_name(self):
        config = AppConfig()
        assert config.shop_name == "サンプルショップ"

    def test_default_use_case(self):
        config = AppConfig()
        assert config.use_case == "customer_support"

    def test_invalid_use_case_raises(self):
        with pytest.raises(ValueError, match="use_case"):
            AppConfig(use_case="unknown_case")


class TestLoadConfigFileNotFound:
    def test_returns_defaults_when_file_missing(self, tmp_path):
        result = load_config(path=tmp_path / "nonexistent.yaml")
        assert result.shop_name == "サンプルショップ"
        assert result.use_case == "customer_support"


class TestLoadConfigCustomerSupport:
    def test_reads_shop_name(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("shop_name: テストショップ\nuse_case: customer_support\n")
        result = load_config(path=config_file)
        assert result.shop_name == "テストショップ"

    def test_reads_use_case_customer_support(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("use_case: customer_support\n")
        result = load_config(path=config_file)
        assert result.use_case == "customer_support"


class TestLoadConfigHelpdesk:
    def test_reads_use_case_helpdesk(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("use_case: helpdesk\n")
        result = load_config(path=config_file)
        assert result.use_case == "helpdesk"

    def test_helpdesk_with_shop_name(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("shop_name: 株式会社サンプル\nuse_case: helpdesk\n")
        result = load_config(path=config_file)
        assert result.shop_name == "株式会社サンプル"
        assert result.use_case == "helpdesk"


class TestLoadConfigInvalid:
    def test_invalid_use_case_raises(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("use_case: invalid_case\n")
        with pytest.raises(ValueError, match="use_case"):
            load_config(path=config_file)

    def test_empty_yaml_returns_defaults(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("")
        result = load_config(path=config_file)
        assert result.shop_name == "サンプルショップ"
        assert result.use_case == "customer_support"
