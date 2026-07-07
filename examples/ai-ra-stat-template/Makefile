.PHONY: install test lint clean help

PYTHON ?= python
PIP ?= pip

help:  ## 显示帮助
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## 安装依赖
	$(PIP) install -r requirements.txt

install-dev:  ## 安装开发依赖
	$(PIP) install -e ".[dev]"

test:  ## 运行测试
	$(PYTHON) -m pytest tests/ -v --tb=short

test-cov:  ## 运行测试（含覆盖率）
	$(PYTHON) -m pytest tests/ -v --tb=short --cov=src --cov-report=term-missing

lint:  ## 代码检查
	$(PYTHON) -m ruff check src/ tests/

clean:  ## 清理临时文件（跨平台，Windows/Linux 通用）
	$(PYTHON) -c "import shutil; [shutil.rmtree(d, ignore_errors=True) for d in ['__pycache__', 'src/__pycache__', 'tests/__pycache__', '.pytest_cache', '.coverage', 'htmlcov']]"
	$(PYTHON) -c "import os; os.makedirs('output', exist_ok=True); [os.remove(os.path.join('output', f)) for f in os.listdir('output') if f.endswith(('.csv', '.png', '.jsonl'))]"
