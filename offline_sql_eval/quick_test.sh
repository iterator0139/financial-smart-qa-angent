#!/bin/bash
# 快速测试脚本 - 测试前10个问题

echo "========================================="
echo "离线SQL评估模块 - 快速测试"
echo "========================================="
echo ""

# 切换到项目根目录
cd "$(dirname "$0")/.." || exit

# 创建输出目录
mkdir -p offline_sql_eval/results
mkdir -p offline_sql_eval/groundtruth

echo "Step 1: 评估当前模型（测试前10个问题）"
echo "========================================="
python offline_sql_eval/sql_generation_eval.py \
    --start 0 \
    --end 10 \
    --output quick_test_eval.json

if [ $? -ne 0 ]; then
    echo "Error: 评估失败"
    exit 1
fi

echo ""
echo "Step 2: 生成Ground Truth（使用DeepSeek R1）"
echo "========================================="
python offline_sql_eval/sql_groundtruth_generator.py \
    --model deepseek-r1 \
    --start 0 \
    --end 10 \
    --output quick_test_groundtruth.json

if [ $? -ne 0 ]; then
    echo "Error: Ground Truth生成失败"
    exit 1
fi

echo ""
echo "Step 3: 评估准确性"
echo "========================================="
python offline_sql_eval/sql_accuracy_evaluator.py \
    --eval-result offline_sql_eval/results/quick_test_eval.json \
    --groundtruth offline_sql_eval/groundtruth/quick_test_groundtruth.json \
    --output quick_test_accuracy.json

if [ $? -ne 0 ]; then
    echo "Error: 准确性评估失败"
    exit 1
fi

echo ""
echo "========================================="
echo "测试完成！"
echo "========================================="
echo ""
echo "查看结果："
echo "  评估报告: offline_sql_eval/results/quick_test_eval.txt"
echo "  准确性报告: offline_sql_eval/results/quick_test_accuracy.txt"
echo ""
echo "详细数据："
echo "  评估结果: offline_sql_eval/results/quick_test_eval.json"
echo "  Ground Truth: offline_sql_eval/groundtruth/quick_test_groundtruth.json"
echo "  准确性数据: offline_sql_eval/results/quick_test_accuracy.json"
echo ""

# 显示简要统计
echo "========================================="
echo "简要统计"
echo "========================================="
cat offline_sql_eval/results/quick_test_eval.txt | grep -A 10 "统计信息"
echo ""
cat offline_sql_eval/results/quick_test_accuracy.txt | grep -A 10 "统计信息"

