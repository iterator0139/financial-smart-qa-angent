"""
离线SQL评估模块使用示例

展示如何在代码中使用评估模块
"""

import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from offline_sql_eval import (
    SQLGenerationEvaluator,
    SQLGroundTruthGenerator,
    SQLAccuracyEvaluator
)


def example_1_single_question_eval():
    """示例1：评估单个问题"""
    print("=" * 60)
    print("示例1：评估单个问题")
    print("=" * 60)
    
    # 创建评估器
    evaluator = SQLGenerationEvaluator()
    
    # 单个问题评估
    question = "请帮我计算，在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码是？"
    
    print(f"\n问题: {question}\n")
    
    # 生成SQL
    result = evaluator.generate_sql(question)
    
    if result['success']:
        print(f"✓ SQL生成成功:")
        print(f"  SQL: {result['sql']}")
        print(f"  耗时: {result['time_cost']:.2f}s")
        
        # 验证SQL
        validation = evaluator.validate_sql(result['sql'])
        
        if validation['valid']:
            print(f"\n✓ SQL验证通过:")
            print(f"  返回行数: {validation['row_count']}")
            print(f"  耗时: {validation['time_cost']:.2f}s")
        else:
            print(f"\n✗ SQL验证失败:")
            print(f"  错误: {validation['error']}")
    else:
        print(f"✗ SQL生成失败: {result['error']}")


def example_2_batch_evaluation():
    """示例2：批量评估"""
    print("\n" + "=" * 60)
    print("示例2：批量评估（前5个问题）")
    print("=" * 60)
    
    # 创建评估器
    evaluator = SQLGenerationEvaluator()
    
    # 批量评估
    results = evaluator.evaluate_batch(
        start_idx=0,
        end_idx=5,
        save_intermediate=False
    )
    
    # 显示统计
    stats = results['stats']
    print(f"\n统计信息:")
    print(f"  总问题数: {stats['total']}")
    print(f"  SQL生成成功: {stats['sql_generation_success']}")
    print(f"  SQL验证通过: {stats['sql_valid']}")
    print(f"  平均耗时: {stats['avg_time_per_question']:.2f}s")
    
    # 保存结果
    evaluator.save_results(results, "example_batch_eval.json")
    print(f"\n结果已保存到: offline_sql_eval/results/example_batch_eval.json")


def example_3_groundtruth_generation():
    """示例3：生成Ground Truth"""
    print("\n" + "=" * 60)
    print("示例3：生成Ground Truth（前3个问题）")
    print("=" * 60)
    
    # 创建生成器
    generator = SQLGroundTruthGenerator(model_name="deepseek-r1")
    
    # 生成Ground Truth
    groundtruth = generator.generate_groundtruth_batch(
        start_idx=0,
        end_idx=3,
        save_intermediate=False
    )
    
    # 显示统计
    stats = groundtruth['stats']
    print(f"\n统计信息:")
    print(f"  总问题数: {stats['total']}")
    print(f"  SQL生成成功: {stats['sql_generation_success']}")
    print(f"  SQL验证通过: {stats['sql_valid']}")
    
    # 显示第一个结果
    if groundtruth['groundtruth']:
        first = groundtruth['groundtruth'][0]
        print(f"\n第一个结果示例:")
        print(f"  问题: {first['question'][:50]}...")
        if first['sql_generation']['success']:
            print(f"  SQL: {first['sql_generation']['sql'][:80]}...")
            print(f"  推理过程: {first['sql_generation']['reasoning'][:100]}...")
    
    # 保存结果
    generator.save_groundtruth(groundtruth, "example_groundtruth.json")
    print(f"\n结果已保存到: offline_sql_eval/groundtruth/example_groundtruth.json")


def example_4_accuracy_evaluation():
    """示例4：准确性评估"""
    print("\n" + "=" * 60)
    print("示例4：准确性评估")
    print("=" * 60)
    
    # 首先需要有评估结果和Ground Truth
    # 这里假设已经运行了example_2和example_3
    
    eval_file = "offline_sql_eval/results/example_batch_eval.json"
    gt_file = "offline_sql_eval/groundtruth/example_groundtruth.json"
    
    # 检查文件是否存在
    from pathlib import Path
    if not Path(eval_file).exists() or not Path(gt_file).exists():
        print("\n注意: 需要先运行示例2和示例3生成数据")
        return
    
    # 创建评估器
    evaluator = SQLAccuracyEvaluator()
    
    # 加载数据
    eval_results = evaluator.load_eval_results(eval_file)
    groundtruth = evaluator.load_groundtruth(gt_file)
    
    # 评估准确性
    accuracy = evaluator.evaluate_accuracy(eval_results, groundtruth)
    
    # 显示统计
    stats = accuracy['stats']
    print(f"\n统计信息:")
    print(f"  总对比数: {stats['total']}")
    print(f"  完全正确: {stats['correct']}")
    print(f"  总体准确率: {stats['accuracy']*100:.1f}%")
    print(f"  SQL完全匹配率: {stats['sql_exact_match_rate']*100:.1f}%")
    
    # 保存结果
    evaluator.save_results(accuracy, "example_accuracy.json")
    print(f"\n结果已保存到: offline_sql_eval/results/example_accuracy.json")


def example_5_custom_filtering():
    """示例5：自定义问题筛选"""
    print("\n" + "=" * 60)
    print("示例5：自定义问题筛选")
    print("=" * 60)
    
    evaluator = SQLGenerationEvaluator()
    
    # 加载所有问题
    all_questions = evaluator.load_questions()
    
    # 使用内置筛选
    db_questions = evaluator.filter_db_questions(all_questions)
    
    print(f"\n筛选结果:")
    print(f"  总问题数: {len(all_questions)}")
    print(f"  数据库查询问题: {len(db_questions)}")
    
    # 展示前3个筛选出的问题
    print(f"\n前3个数据库查询问题:")
    for idx, q in enumerate(db_questions[:3], 1):
        print(f"  {idx}. [{q['id']}] {q['question'][:60]}...")


def main():
    """运行所有示例"""
    print("\n" + "=" * 80)
    print("离线SQL评估模块 - 使用示例")
    print("=" * 80)
    
    try:
        # 运行示例
        example_1_single_question_eval()
        example_2_batch_evaluation()
        example_3_groundtruth_generation()
        example_4_accuracy_evaluation()
        example_5_custom_filtering()
        
        print("\n" + "=" * 80)
        print("所有示例运行完成！")
        print("=" * 80)
        print("\n查看生成的文件:")
        print("  - offline_sql_eval/results/")
        print("  - offline_sql_eval/groundtruth/")
        
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # 提示：建议单独运行各个示例
    import sys
    
    if len(sys.argv) > 1:
        example_name = sys.argv[1]
        if example_name == "1":
            example_1_single_question_eval()
        elif example_name == "2":
            example_2_batch_evaluation()
        elif example_name == "3":
            example_3_groundtruth_generation()
        elif example_name == "4":
            example_4_accuracy_evaluation()
        elif example_name == "5":
            example_5_custom_filtering()
        else:
            print(f"未知示例: {example_name}")
            print("可用示例: 1, 2, 3, 4, 5")
    else:
        print("使用方法:")
        print("  python offline_sql_eval/example_usage.py [示例编号]")
        print("\n可用示例:")
        print("  1 - 评估单个问题")
        print("  2 - 批量评估")
        print("  3 - 生成Ground Truth")
        print("  4 - 准确性评估")
        print("  5 - 自定义问题筛选")
        print("\n或运行所有示例:")
        print("  python offline_sql_eval/example_usage.py all")
        
        if len(sys.argv) == 1:
            response = input("\n是否运行所有示例? (y/n): ")
            if response.lower() == 'y':
                main()

