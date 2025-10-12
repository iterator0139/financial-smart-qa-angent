#!/bin/bash
# 演示分步模式的优势

echo "========================================="
echo "离线SQL评估 - 分步模式演示"
echo "========================================="
echo ""

cd "$(dirname "$0")/.." || exit

echo "Step 1: 筛选数据库查询问题（只需运行一次）"
echo "========================================="
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output demo_filtered.json

if [ $? -ne 0 ]; then
    echo "Error: 筛选失败"
    exit 1
fi

echo ""
echo "Step 2: 生成SQL - 第1次迭代（使用当前配置）"
echo "========================================="
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/demo_filtered.json \
    --start 0 \
    --end 10 \
    --output demo_iteration_1.json

if [ $? -ne 0 ]; then
    echo "Error: SQL生成失败"
    exit 1
fi

echo ""
echo "========================================="
echo "现在你可以:"
echo "  1. 查看结果: cat offline_sql_eval/results/demo_iteration_1.txt"
echo "  2. 修改配置: vim src/conf/config.yaml"
echo "  3. 修改Prompt: vim src/prompts/query_to_sql_prompt.py"
echo "  4. 重新运行Step 2（无需重新筛选！）:"
echo ""
echo "     python offline_sql_eval/sql_generation_eval.py \\"
echo "         --mode eval \\"
echo "         --filtered-questions offline_sql_eval/results/demo_filtered.json \\"
echo "         --start 0 \\"
echo "         --end 10 \\"
echo "         --output demo_iteration_2.json"
echo ""
echo "  5. 对比结果:"
echo "     diff offline_sql_eval/results/demo_iteration_1.txt \\"
echo "          offline_sql_eval/results/demo_iteration_2.txt"
echo "========================================="

