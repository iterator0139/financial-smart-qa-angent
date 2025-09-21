#!/bin/bash
# 激活conda环境并启动pipeline
set -e  # 遇到错误时停止执行

# 记录启动时间
START_TIME=$(date)
echo "======================================"
echo "Pipeline 启动时间: $START_TIME"
echo "======================================"

# 激活conda环境
echo "激活conda环境..."
source ~/miniforge3/etc/profile.d/conda.sh
conda activate smart-qa

# 设置环境变量
export PATH="/Users/hom/miniforge3/envs/smart-qa/bin:$PATH"
export QWEN_API_KEY="sk-e68b5fd9481c49a1a81cf63684d4d48b"

# 切换到项目目录
cd /Users/hom/smart-qa-agent

# 验证环境
echo "Python路径: $(which python3)"
echo "当前目录: $(pwd)"
echo "API Key设置: ${QWEN_API_KEY:0:10}..."

# 执行pipeline
echo "开始执行pipeline..."
python3 scripts/smart_pdf_to_vector_pipeline.py --config scripts/pipeline_config.yaml

# 记录完成时间
END_TIME=$(date)
echo "======================================"
echo "Pipeline 完成时间: $END_TIME"
echo "启动时间: $START_TIME"
echo "完成时间: $END_TIME"
echo "======================================"

# 发送完成通知（可选）
echo "🎉 Pipeline 执行完成！请查看日志了解详细结果。"
