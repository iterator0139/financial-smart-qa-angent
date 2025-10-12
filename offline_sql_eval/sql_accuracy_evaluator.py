"""
SQL准确性评估器 - 第三部分

功能：
1. 比较评估结果和Ground Truth
2. 计算准确性指标
3. 生成详细的对比报告

使用方法:
python offline_sql_eval/sql_accuracy_evaluator.py \
    --eval-result results/eval_batch_0.json \
    --groundtruth groundtruth/groundtruth_batch_0.json \
    --output accuracy_report_0.json
"""

import sys
import os
from pathlib import Path
import json
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import difflib
from collections import defaultdict

# 添加项目根目录到Python路径
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.utils.logger import get_logger


class SQLAccuracyEvaluator:
    """SQL准确性评估器"""
    
    def __init__(
        self,
        output_dir: str = "offline_sql_eval/results"
    ):
        """
        初始化评估器
        
        Args:
            output_dir: 输出目录
        """
        self.project_root = project_root
        self.output_dir = self.project_root / output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.log = get_logger()
        self.log.info("=" * 80)
        self.log.info("SQL准确性评估器初始化完成")
        self.log.info(f"输出目录: {self.output_dir}")
        self.log.info("=" * 80)
    
    def load_eval_results(self, filepath: str) -> Dict[str, Any]:
        """加载评估结果"""
        filepath = Path(filepath)
        if not filepath.is_absolute():
            filepath = self.project_root / filepath
        
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.log.info(f"加载评估结果: {filepath}")
        self.log.info(f"  问题数: {len(data.get('results', []))}")
        return data
    
    def load_groundtruth(self, filepath: str) -> Dict[str, Any]:
        """加载Ground Truth"""
        filepath = Path(filepath)
        if not filepath.is_absolute():
            filepath = self.project_root / filepath
        
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.log.info(f"加载Ground Truth: {filepath}")
        self.log.info(f"  问题数: {len(data.get('groundtruth', []))}")
        return data
    
    def normalize_sql(self, sql: str) -> str:
        """
        规范化SQL语句，便于比较
        
        处理：
        - 统一空白字符
        - 统一大小写
        - 移除注释
        - 移除末尾分号
        """
        import re
        
        # 移除注释
        sql = re.sub(r'--.*$', '', sql, flags=re.MULTILINE)
        sql = re.sub(r'/\*.*?\*/', '', sql, flags=re.DOTALL)
        
        # 统一空白
        sql = re.sub(r'\s+', ' ', sql)
        sql = sql.strip()
        
        # 移除末尾分号
        sql = sql.rstrip(';')
        
        # 转小写（可选，根据需要）
        # sql = sql.lower()
        
        return sql
    
    def calculate_sql_similarity(self, sql1: str, sql2: str) -> float:
        """
        计算两个SQL语句的相似度
        
        使用序列匹配算法（difflib）
        
        Returns:
            相似度 [0, 1]
        """
        if not sql1 or not sql2:
            return 0.0
        
        # 规范化
        sql1_norm = self.normalize_sql(sql1)
        sql2_norm = self.normalize_sql(sql2)
        
        # 计算相似度
        similarity = difflib.SequenceMatcher(None, sql1_norm, sql2_norm).ratio()
        
        return similarity
    
    def compare_query_results(
        self,
        result1: Any,
        result2: Any
    ) -> Tuple[bool, str]:
        """
        比较两个查询结果是否一致
        
        Returns:
            (is_equal, difference_description)
        """
        # 处理None情况
        if result1 is None and result2 is None:
            return True, "Both results are None"
        
        if result1 is None or result2 is None:
            return False, f"One result is None: result1={result1 is None}, result2={result2 is None}"
        
        # 尝试解析字符串为JSON
        def parse_result(result):
            if isinstance(result, str):
                try:
                    return json.loads(result)
                except:
                    return result
            return result
        
        result1_parsed = parse_result(result1)
        result2_parsed = parse_result(result2)
        
        # 比较解析后的结果
        if result1_parsed == result2_parsed:
            return True, "Results are identical"
        
        # 如果都是列表，比较内容
        if isinstance(result1_parsed, list) and isinstance(result2_parsed, list):
            if len(result1_parsed) != len(result2_parsed):
                return False, f"Different number of rows: {len(result1_parsed)} vs {len(result2_parsed)}"
            
            # 逐行比较
            for i, (row1, row2) in enumerate(zip(result1_parsed, result2_parsed)):
                if row1 != row2:
                    return False, f"Row {i} differs: {row1} vs {row2}"
            
            return True, "Results are identical"
        
        # 其他类型的比较
        return False, f"Results differ: {type(result1_parsed)} vs {type(result2_parsed)}"
    
    def evaluate_single_pair(
        self,
        eval_item: Dict[str, Any],
        gt_item: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        评估单对SQL
        
        Returns:
            评估结果字典
        """
        result = {
            'id': eval_item['id'],
            'question': eval_item['question']
        }
        
        # 检查SQL生成是否成功
        eval_success = eval_item.get('sql_generation', {}).get('success', False)
        gt_success = gt_item.get('sql_generation', {}).get('success', False)
        
        if not eval_success:
            result['status'] = 'eval_generation_failed'
            result['eval_error'] = eval_item.get('sql_generation', {}).get('error')
            return result
        
        if not gt_success:
            result['status'] = 'groundtruth_generation_failed'
            result['gt_error'] = gt_item.get('sql_generation', {}).get('error')
            return result
        
        # 提取SQL
        eval_sql = eval_item['sql_generation']['sql']
        gt_sql = gt_item['sql_generation']['sql']
        
        result['eval_sql'] = eval_sql
        result['groundtruth_sql'] = gt_sql
        
        # 计算SQL相似度
        similarity = self.calculate_sql_similarity(eval_sql, gt_sql)
        result['sql_similarity'] = similarity
        
        # 判断SQL是否完全一致
        result['sql_exact_match'] = (self.normalize_sql(eval_sql) == self.normalize_sql(gt_sql))
        
        # 比较查询结果
        eval_validation = eval_item.get('sql_validation', {})
        gt_validation = gt_item.get('sql_validation', {})
        
        if eval_validation and gt_validation:
            if eval_validation.get('valid') and gt_validation.get('valid'):
                eval_result = eval_validation.get('result')
                gt_result = gt_validation.get('result')
                
                is_equal, diff_desc = self.compare_query_results(eval_result, gt_result)
                result['result_match'] = is_equal
                result['result_difference'] = diff_desc
                
                # 结果一致且SQL相似度高，认为是正确的
                if is_equal and similarity >= 0.8:
                    result['status'] = 'correct'
                elif is_equal:
                    result['status'] = 'semantically_correct'  # 语义正确但SQL不同
                else:
                    result['status'] = 'incorrect'
            else:
                result['status'] = 'validation_failed'
                result['eval_validation_error'] = eval_validation.get('error')
                result['gt_validation_error'] = gt_validation.get('error')
        else:
            result['status'] = 'no_validation'
        
        return result
    
    def evaluate_accuracy(
        self,
        eval_results: Dict[str, Any],
        groundtruth: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        评估准确性
        
        Args:
            eval_results: 评估结果
            groundtruth: Ground Truth
            
        Returns:
            准确性评估结果
        """
        # 构建ID到项目的映射
        eval_map = {item['id']: item for item in eval_results.get('results', [])}
        gt_map = {item['id']: item for item in groundtruth.get('groundtruth', [])}
        
        # 找出共同的ID
        common_ids = set(eval_map.keys()) & set(gt_map.keys())
        self.log.info(f"共同问题数: {len(common_ids)}")
        
        # 逐个对比
        comparison_results = []
        stats = {
            'total': len(common_ids),
            'correct': 0,
            'semantically_correct': 0,
            'incorrect': 0,
            'eval_generation_failed': 0,
            'groundtruth_generation_failed': 0,
            'validation_failed': 0,
            'no_validation': 0,
            'sql_exact_match_count': 0,
            'result_match_count': 0,
            'avg_sql_similarity': 0.0
        }
        
        similarities = []
        
        for qid in sorted(common_ids):
            eval_item = eval_map[qid]
            gt_item = gt_map[qid]
            
            comparison = self.evaluate_single_pair(eval_item, gt_item)
            comparison_results.append(comparison)
            
            # 更新统计
            status = comparison.get('status', 'unknown')
            if status in stats:
                stats[status] += 1
            
            if comparison.get('sql_exact_match'):
                stats['sql_exact_match_count'] += 1
            
            if comparison.get('result_match'):
                stats['result_match_count'] += 1
            
            if 'sql_similarity' in comparison:
                similarities.append(comparison['sql_similarity'])
        
        # 计算平均相似度
        if similarities:
            stats['avg_sql_similarity'] = sum(similarities) / len(similarities)
        
        # 计算准确率
        valid_comparisons = stats['correct'] + stats['semantically_correct'] + stats['incorrect']
        if valid_comparisons > 0:
            stats['accuracy'] = (stats['correct'] + stats['semantically_correct']) / valid_comparisons
            stats['exact_accuracy'] = stats['correct'] / valid_comparisons
        else:
            stats['accuracy'] = 0.0
            stats['exact_accuracy'] = 0.0
        
        # 计算SQL匹配率
        if stats['total'] > 0:
            stats['sql_exact_match_rate'] = stats['sql_exact_match_count'] / stats['total']
            stats['result_match_rate'] = stats['result_match_count'] / stats['total']
        
        self.log.info("=" * 80)
        self.log.info("准确性评估完成")
        self.log.info(f"总问题数: {stats['total']}")
        self.log.info(f"正确: {stats['correct']} ({stats['exact_accuracy']*100:.1f}%)")
        self.log.info(f"语义正确: {stats['semantically_correct']}")
        self.log.info(f"总体准确率: {stats['accuracy']*100:.1f}%")
        self.log.info(f"SQL完全匹配率: {stats['sql_exact_match_rate']*100:.1f}%")
        self.log.info(f"结果匹配率: {stats['result_match_rate']*100:.1f}%")
        self.log.info(f"平均SQL相似度: {stats['avg_sql_similarity']*100:.1f}%")
        self.log.info("=" * 80)
        
        return {
            'eval_info': {
                'eval_batch': eval_results.get('batch_info', {}),
                'groundtruth_batch': groundtruth.get('batch_info', {}),
                'timestamp': datetime.now().isoformat()
            },
            'stats': stats,
            'comparisons': comparison_results
        }
    
    def save_results(
        self,
        accuracy_results: Dict[str, Any],
        output_file: Optional[str] = None
    ):
        """保存准确性评估结果"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"accuracy_report_{timestamp}.json"
        
        output_path = self.output_dir / output_file
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(accuracy_results, f, ensure_ascii=False, indent=2)
        
        self.log.info(f"准确性评估结果已保存: {output_path}")
        
        # 生成文本报告
        self._generate_text_report(accuracy_results, output_path.with_suffix('.txt'))
    
    def _generate_text_report(
        self,
        accuracy_results: Dict[str, Any],
        output_path: Path
    ):
        """生成文本格式的报告"""
        stats = accuracy_results['stats']
        
        report_lines = [
            "=" * 80,
            "SQL准确性评估报告",
            "=" * 80,
            f"评估时间: {accuracy_results['eval_info']['timestamp']}",
            "",
            "统计信息:",
            f"  总问题数: {stats['total']}",
            f"  正确: {stats['correct']} ({stats['exact_accuracy']*100:.1f}%)",
            f"  语义正确: {stats['semantically_correct']}",
            f"  错误: {stats['incorrect']}",
            f"  评估失败: {stats['eval_generation_failed']}",
            f"  Ground Truth失败: {stats['groundtruth_generation_failed']}",
            f"  验证失败: {stats['validation_failed']}",
            "",
            f"  总体准确率: {stats['accuracy']*100:.1f}%",
            f"  SQL完全匹配率: {stats['sql_exact_match_rate']*100:.1f}%",
            f"  结果匹配率: {stats['result_match_rate']*100:.1f}%",
            f"  平均SQL相似度: {stats['avg_sql_similarity']*100:.1f}%",
            "",
            "=" * 80,
            "错误案例分析",
            "=" * 80,
            ""
        ]
        
        # 统计错误类型
        error_examples = defaultdict(list)
        
        for comp in accuracy_results['comparisons']:
            if comp.get('status') == 'incorrect':
                error_examples['incorrect'].append(comp)
            elif comp.get('status') == 'eval_generation_failed':
                error_examples['eval_generation_failed'].append(comp)
        
        # 显示部分错误案例
        if error_examples['incorrect']:
            report_lines.append("结果不匹配的案例（前5个）:")
            for idx, comp in enumerate(error_examples['incorrect'][:5], 1):
                report_lines.append(f"\n[{idx}] 问题ID: {comp['id']}")
                report_lines.append(f"问题: {comp['question']}")
                report_lines.append(f"评估SQL: {comp.get('eval_sql', 'N/A')}")
                report_lines.append(f"标准SQL: {comp.get('groundtruth_sql', 'N/A')}")
                report_lines.append(f"SQL相似度: {comp.get('sql_similarity', 0)*100:.1f}%")
                report_lines.append(f"结果差异: {comp.get('result_difference', 'N/A')}")
                report_lines.append("-" * 40)
        
        if error_examples['eval_generation_failed']:
            report_lines.append(f"\n\n评估失败的案例数: {len(error_examples['eval_generation_failed'])}")
        
        report_lines.append("")
        report_lines.append("=" * 80)
        
        # 写入报告
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))
        
        self.log.info(f"文本报告已保存: {output_path}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='SQL准确性评估工具')
    parser.add_argument('--eval-result', required=True, help='评估结果文件路径')
    parser.add_argument('--groundtruth', required=True, help='Ground Truth文件路径')
    parser.add_argument('--output', type=str, default=None, help='输出文件名')
    parser.add_argument('--output-dir', type=str,
                       default='offline_sql_eval/results',
                       help='输出目录')
    
    args = parser.parse_args()
    
    # 创建评估器
    evaluator = SQLAccuracyEvaluator(output_dir=args.output_dir)
    
    # 加载数据
    eval_results = evaluator.load_eval_results(args.eval_result)
    groundtruth = evaluator.load_groundtruth(args.groundtruth)
    
    # 评估准确性
    accuracy_results = evaluator.evaluate_accuracy(eval_results, groundtruth)
    
    # 保存结果
    evaluator.save_results(accuracy_results, args.output)


if __name__ == "__main__":
    main()

