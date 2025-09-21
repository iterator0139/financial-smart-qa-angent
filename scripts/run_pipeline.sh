#!/bin/bash

# PDF到向量数据库流程启动脚本

set -e

# 检查环境变量
if [ -z "$QWEN_API_KEY" ]; then
    echo "错误: 请设置环境变量 QWEN_API_KEY"
    echo "export QWEN_API_KEY='your_api_key_here'"
    exit 1
fi

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到python3命令"
    exit 1
fi

# 检查配置文件
CONFIG_FILE="scripts/pipeline_config.yaml"
if [ ! -f "$CONFIG_FILE" ]; then
    echo "警告: 配置文件不存在: $CONFIG_FILE"
    echo "将使用默认配置"
fi

echo "开始PDF到向量数据库流程..."
echo "使用配置文件: $CONFIG_FILE"
echo "环境变量检查: ✅"

# 运行pipeline
if [ -f "$CONFIG_FILE" ]; then
    python3 scripts/smart_pdf_to_vector_pipeline.py --config "$CONFIG_FILE"
else
    python3 scripts/smart_pdf_to_vector_pipeline.py --base_dir "bs_challenge_financial_14b_dataset"
fi

echo "流程完成!" 