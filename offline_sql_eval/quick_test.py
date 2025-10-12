"""
快速测试脚本 - Python版本
适用于Windows和Unix系统

功能：
1. 测试前10个问题的SQL生成
2. 生成Ground Truth
3. 评估准确性
4. 显示结果摘要
"""

import sys
import os
from pathlib import Path
import subprocess
import json

# 添加项目根目录到Python路径
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))


def run_command(cmd: list, description: str) -> bool:
    """运行命令并显示输出"""
    print("=" * 60)
    print(description)
    print("=" * 60)
    print(f"运行命令: {' '.join(cmd)}")
    print()
    
    try:
        result = subprocess.run(
            cmd,
            cwd=project_root,
            check=True,
            text=True,
            capture_output=False
        )
        print()
        print(f"✓ {description} 成功完成")
        return True
    except subprocess.CalledProcessError as e:
        print()
        print(f"✗ {description} 失败: {e}")
        return False


def display_summary(eval_file: Path, accuracy_file: Path):
    """显示结果摘要"""
    print()
    print("=" * 60)
    print("测试结果摘要")
    print("=" * 60)
    print()
    
    # 读取评估结果
    if eval_file.exists():
        with open(eval_file, 'r', encoding='utf-8') as f:
            eval_data = json.load(f)
        
        stats = eval_data.get('stats', {})
        print("评估统计:")
        print(f"  总问题数: {stats.get('total', 0)}")
        print(f"  SQL生成成功: {stats.get('sql_generation_success', 0)} ({stats.get('sql_generation_success_rate', 0)*100:.1f}%)")
        print(f"  SQL验证通过: {stats.get('sql_valid', 0)} ({stats.get('sql_valid_rate', 0)*100:.1f}%)")
        print(f"  平均耗时: {stats.get('avg_time_per_question', 0):.2f}s")
        print()
    
    # 读取准确性结果
    if accuracy_file.exists():
        with open(accuracy_file, 'r', encoding='utf-8') as f:
            accuracy_data = json.load(f)
        
        stats = accuracy_data.get('stats', {})
        print("准确性统计:")
        print(f"  总对比数: {stats.get('total', 0)}")
        print(f"  完全正确: {stats.get('correct', 0)}")
        print(f"  语义正确: {stats.get('semantically_correct', 0)}")
        print(f"  总体准确率: {stats.get('accuracy', 0)*100:.1f}%")
        print(f"  SQL完全匹配率: {stats.get('sql_exact_match_rate', 0)*100:.1f}%")
        print(f"  结果匹配率: {stats.get('result_match_rate', 0)*100:.1f}%")
        print(f"  平均SQL相似度: {stats.get('avg_sql_similarity', 0)*100:.1f}%")
        print()


def main():
    """主函数"""
    print()
    print("=" * 60)
    print("离线SQL评估模块 - 快速测试")
    print("=" * 60)
    print()
    
    # 创建输出目录
    results_dir = project_root / "offline_sql_eval" / "results"
    groundtruth_dir = project_root / "offline_sql_eval" / "groundtruth"
    results_dir.mkdir(parents=True, exist_ok=True)
    groundtruth_dir.mkdir(parents=True, exist_ok=True)
    
    # Step 1: 评估当前模型
    success = run_command(
        [
            sys.executable,
            "offline_sql_eval/sql_generation_eval.py",
            "--start", "0",
            "--end", "10",
            "--output", "quick_test_eval.json"
        ],
        "Step 1: 评估当前模型（测试前10个问题）"
    )
    
    if not success:
        print("\n评估失败，终止测试")
        return 1
    
    # Step 2: 生成Ground Truth
    success = run_command(
        [
            sys.executable,
            "offline_sql_eval/sql_groundtruth_generator.py",
            "--model", "deepseek-r1",
            "--start", "0",
            "--end", "10",
            "--output", "quick_test_groundtruth.json"
        ],
        "Step 2: 生成Ground Truth（使用DeepSeek R1）"
    )
    
    if not success:
        print("\nGround Truth生成失败，终止测试")
        return 1
    
    # Step 3: 评估准确性
    success = run_command(
        [
            sys.executable,
            "offline_sql_eval/sql_accuracy_evaluator.py",
            "--eval-result", "offline_sql_eval/results/quick_test_eval.json",
            "--groundtruth", "offline_sql_eval/groundtruth/quick_test_groundtruth.json",
            "--output", "quick_test_accuracy.json"
        ],
        "Step 3: 评估准确性"
    )
    
    if not success:
        print("\n准确性评估失败")
        return 1
    
    # 显示结果
    eval_file = results_dir / "quick_test_eval.json"
    accuracy_file = results_dir / "quick_test_accuracy.json"
    display_summary(eval_file, accuracy_file)
    
    # 显示文件位置
    print("=" * 60)
    print("输出文件")
    print("=" * 60)
    print()
    print("报告文件:")
    print(f"  评估报告: {results_dir / 'quick_test_eval.txt'}")
    print(f"  准确性报告: {results_dir / 'quick_test_accuracy.txt'}")
    print()
    print("详细数据:")
    print(f"  评估结果: {eval_file}")
    print(f"  Ground Truth: {groundtruth_dir / 'quick_test_groundtruth.json'}")
    print(f"  准确性数据: {accuracy_file}")
    print()
    
    print("=" * 60)
    print("测试完成！")
    print("=" * 60)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

