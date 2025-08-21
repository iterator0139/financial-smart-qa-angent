# 离线Embedding模块 Makefile

# 可配置的路径变量
MANIFEST_PATH ?= /Users/hom/smart-qa-agent/bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl
OUTPUT_DIR ?= /Users/hom/smart-qa-agent/src/offline/embedding/data
CONFIG_DIR ?= .

# 默认参数
BATCH_SIZE ?= 10
MAX_CHUNKS ?= 10
LOG_LEVEL ?= INFO

# 帮助信息
.PHONY: help
help:
	@echo "离线Embedding模块 - 可用命令:"
	@echo ""
	@echo "环境配置:"
	@echo "  env-create    创建conda环境"
	@echo "  env-update    更新conda环境"
	@echo "  check-env     检查环境配置"
	@echo ""
	@echo "验证和测试:"
	@echo "  validate      验证配置和数据"
	@echo "  dry-run      试运行模式"
	@echo "  test         运行测试套件"
	@echo ""
	@echo "数据处理:"
	@echo "  process-test  处理少量数据（测试用）"
	@echo "  process-all   处理所有数据"
	@echo ""
	@echo "维护:"
	@echo "  clean         清理输出文件"
	@echo "  logs          查看日志"
	@echo ""
	@echo "可配置变量:"
	@echo "  MANIFEST_PATH=$(MANIFEST_PATH)"
	@echo "  OUTPUT_DIR=$(OUTPUT_DIR)"
	@echo "  CONFIG_DIR=$(CONFIG_DIR)"
	@echo "  BATCH_SIZE=$(BATCH_SIZE)"
	@echo "  MAX_CHUNKS=$(MAX_CHUNKS)"
	@echo ""
	@echo "使用示例:"
	@echo "  make validate MANIFEST_PATH=/path/to/manifest.jsonl"
	@echo "  make process-test MAX_CHUNKS=5 BATCH_SIZE=5"
	@echo "  make process-all OUTPUT_DIR=/custom/output"

# 环境管理
env-create:
	conda env create -f ../../../environment.yml

env-update:
	conda env update -f ../../../environment.yml

check-env:
	@echo "检查环境配置..."
	@echo "Python版本:"
	@python --version
	@echo ""
	@echo "Conda环境:"
	@echo "当前环境: $(CONDA_DEFAULT_ENV)"
	@echo ""
	@echo "环境变量:"
	@echo "QWEN_API_KEY: $(if $(QWEN_API_KEY),已设置,未设置)"
	@echo ""
	@echo "依赖检查:"
	@python -c "import dashscope; print('✓ dashscope')" 2>/dev/null || echo "✗ dashscope 未安装"
	@python -c "import numpy; print('✓ numpy')" 2>/dev/null || echo "✗ numpy 未安装"
	@python -c "import pandas; print('✓ pandas')" 2>/dev/null || echo "✗ pandas 未安装"
	@python -c "import yaml; print('✓ pyyaml')" 2>/dev/null || echo "✗ pyyaml 未安装"
	@echo ""
	@echo "文件路径:"
	@echo "Manifest文件: $(MANIFEST_PATH)"
	@echo "输出目录: $(OUTPUT_DIR)"
	@echo "配置目录: $(CONFIG_DIR)"
	@echo ""
	@if [ -f "$(MANIFEST_PATH)" ]; then echo "✓ Manifest文件存在"; else echo "✗ Manifest文件不存在: $(MANIFEST_PATH)"; fi
	@if [ -d "$(OUTPUT_DIR)" ]; then echo "✓ 输出目录存在"; else echo "✗ 输出目录不存在: $(OUTPUT_DIR)"; fi
	@if [ -f "$(CONFIG_DIR)/config.yaml" ]; then echo "✓ 配置文件存在"; else echo "✗ 配置文件不存在: $(CONFIG_DIR)/config.yaml"; fi

# 验证
validate:
	@echo "验证配置和数据..."
	@echo "使用配置:"
	@echo "  Manifest文件: $(MANIFEST_PATH)"
	@echo "  配置目录: $(CONFIG_DIR)"
	python run_embedding.py \
		--manifest "$(MANIFEST_PATH)" \
		--config-dir "$(CONFIG_DIR)" \
		--validate-only

dry-run:
	@echo "试运行模式..."
	@echo "使用配置:"
	@echo "  Manifest文件: $(MANIFEST_PATH)"
	@echo "  配置目录: $(CONFIG_DIR)"
	python run_embedding.py \
		--manifest "$(MANIFEST_PATH)" \
		--config-dir "$(CONFIG_DIR)" \
		--dry-run

# 处理数据
process-test:
	@echo "处理少量数据（测试用）..."
	@echo "使用配置:"
	@echo "  Manifest文件: $(MANIFEST_PATH)"
	@echo "  输出目录: $(OUTPUT_DIR)"
	@echo "  配置目录: $(CONFIG_DIR)"
	@echo "  最大chunk数: $(MAX_CHUNKS)"
	@echo "  批处理大小: $(BATCH_SIZE)"
	python run_embedding.py \
		--manifest "$(MANIFEST_PATH)" \
		--config-dir "$(CONFIG_DIR)" \
		--output "$(OUTPUT_DIR)" \
		--max-chunks $(MAX_CHUNKS) \
		--batch-size $(BATCH_SIZE) \
		--log-level $(LOG_LEVEL)

process-all:
	@echo "处理所有数据..."
	@echo "使用配置:"
	@echo "  Manifest文件: $(MANIFEST_PATH)"
	@echo "  输出目录: $(OUTPUT_DIR)"
	@echo "  配置目录: $(CONFIG_DIR)"
	@echo "  批处理大小: $(BATCH_SIZE)"
	python run_embedding.py \
		--manifest "$(MANIFEST_PATH)" \
		--config-dir "$(CONFIG_DIR)" \
		--output "$(OUTPUT_DIR)" \
		--batch-size $(BATCH_SIZE) \
		--log-level $(LOG_LEVEL)

# 测试
test:
	@echo "运行测试套件..."
	python test_embedding.py

# 维护
clean:
	@echo "清理输出文件..."
	@if [ -d "$(OUTPUT_DIR)" ]; then \
		echo "删除输出目录: $(OUTPUT_DIR)"; \
		rm -rf "$(OUTPUT_DIR)"/*; \
		echo "输出文件已清理"; \
	else \
		echo "输出目录不存在: $(OUTPUT_DIR)"; \
	fi

logs:
	@echo "查看日志文件..."
	@if [ -f "logs/embedding_production.log" ]; then \
		tail -f logs/embedding_production.log; \
	else \
		echo "日志文件不存在: logs/embedding_production.log"; \
	fi

# 创建必要的目录
setup:
	@echo "创建必要的目录..."
	@mkdir -p "$(OUTPUT_DIR)"
	@mkdir -p logs
	@mkdir -p .cache/aliyun_embeddings
	@echo "目录创建完成"

# 显示当前配置
show-config:
	@echo "当前配置:"
	@echo "  MANIFEST_PATH=$(MANIFEST_PATH)"
	@echo "  OUTPUT_DIR=$(OUTPUT_DIR)"
	@echo "  CONFIG_DIR=$(CONFIG_DIR)"
	@echo "  BATCH_SIZE=$(BATCH_SIZE)"
	@echo "  MAX_CHUNKS=$(MAX_CHUNKS)"
	@echo "  LOG_LEVEL=$(LOG_LEVEL)" 