"""测试 config.py 模块。"""

import pytest
from src.config import ProjectConfig, extract_config_keys


def test_default_config():
    """默认配置应有合理的值。"""
    config = ProjectConfig()
    assert config.random_seed == 42
    assert config.significance_level == 0.05
    assert config.normality_threshold == 50
    assert config.decimal_places == 3


def test_extract_config_keys():
    """应能从 Python 文件中提取变量名。"""
    keys = extract_config_keys("src/config.py")
    # extract_config_keys 使用 AST 提取赋值变量和 dataclass 字段
    assert "data_dir" in keys
    assert "DEFAULT_CONFIG" in keys


def test_extract_config_keys_nonexistent():
    """不存在的文件应返回空列表。"""
    keys = extract_config_keys("nonexistent.py")
    assert keys == []


def test_custom_config():
    """自定义配置应覆盖默认值。"""
    config = ProjectConfig(significance_level=0.01, random_seed=123)
    assert config.significance_level == 0.01
    assert config.random_seed == 123
