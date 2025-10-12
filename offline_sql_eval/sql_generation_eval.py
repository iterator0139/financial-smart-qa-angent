"""
离线SQL生成评估模块 - 第一部分

功能：
1. 从question.json中抽取数据库查询相关的问题
2. 调用query2sql工具批量生成SQL
3. 对SQL进行数据库查询验证可用性
4. 生成评估报告

使用方法:
python offline_sql_eval/sql_generation_eval.py --start 0 --end 100 --output results/batch_0.json
"""

import sys
import os
from pathlib import Path
import json
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional
import traceback
from tqdm import tqdm

# 添加项目根目录到Python路径
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.config import ConfigManager
from src.utils.logger import get_logger
from src.tools.query2sql import query_to_sql
from src.tools.db_tool import query_db
from src.prompts import QUERY_TO_SQL_PROMPT
from src.models.general_model import GeneralModel
from langchain_core.prompts import ChatPromptTemplate


class SQLGenerationEvaluator:
    """SQL生成评估器"""
    
    def __init__(
        self,
        question_file: str = "bs_challenge_financial_14b_dataset/question.json",
        output_dir: str = "offline_sql_eval/results",
        config_dir: Optional[str] = None
    ):
        """
        初始化评估器
        
        Args:
            question_file: 问题文件路径
            output_dir: 输出目录
            config_dir: 配置文件目录
        """
        self.project_root = project_root
        self.question_file = self.project_root / question_file
        self.output_dir = self.project_root / output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化配置
        self.config = ConfigManager()
        if config_dir:
            self.config.init(Path(config_dir))
        else:
            self.config.init(self.project_root / "src" / "conf")
        
        # 初始化日志
        self.log = get_logger()
        self.log.info("=" * 80)
        self.log.info("SQL生成评估器初始化完成")
        self.log.info(f"问题文件: {self.question_file}")
        self.log.info(f"输出目录: {self.output_dir}")
        self.log.info("=" * 80)
        
        # 初始化GeneralModel用于问题分类
        state = {
            "config": self.config,
        }
        GeneralModel.reset_instance()
        self.classifier_model = GeneralModel.get_instance(state=state, node_name="question_classifier")
        self.log.info("问题分类器初始化完成")
    
    def load_questions(self) -> List[Dict[str, Any]]:
        """加载问题列表"""
        questions = []
        with open(self.question_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    questions.append(json.loads(line))
        
        self.log.info(f"加载了 {len(questions)} 个问题")
        return questions
    
    def is_db_query_question(self, question: str) -> bool:
        """
        使用LLM判断问题是否需要数据库查询
        
        Returns:
            True if需要数据库查询, False otherwise
        """
        # 构建分类提示（使用Jinja2模板语法）
        classification_prompt = """你是一个专业的问题分类专家。请判断给定的问题是否需要从结构化数据库中查询数据，还是需要从文档（如招股说明书、年报PDF等）中检索信息。

# 数据库查询问题的特征：
1. 包含明确的时间点（如20210105、2021年）
2. 包含股票代码、基金代码（6位数字或港股代码）
3. 查询股票/基金的数值指标：收盘价、开盘价、成交量、成交金额、涨跌幅、净值、份额等
4. 查询行业分类、统计数据、排名等
5. 查询基金持仓、重仓股等

# 文档检索问题的特征：
1. 询问公司背景、历史事件（如股权转让发生在哪一年）
2. 询问招股说明书、年报中的定性信息
3. 询问公司的经营范围、主营业务、技术优势等
4. 询问市场占有率、比例等（这类信息通常在PDF文档中）
5. 询问公司员工、组织架构、股东信息等

# 问题
{{question}}

# 输出格式
请只输出一个词：
- 如果需要数据库查询，输出：db
- 如果需要文档检索，输出：doc

# 示例
问题：查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。
输出：db

问题：云南沃森生物技术股份有限公司负责产品研发的是什么部门？
输出：doc

不要输出其他任何内容。"""

        # 准备模板变量
        template_variables = {
            "question": question
        }
        
        try:
            # 调用LLM分类
            result = self.classifier_model.call_llm(classification_prompt, template_variables)
            answer = result.get("final_output", "").strip()
            
            # 判断结果
            is_db_query = "数据库" in answer
            
            if is_db_query:
                self.log.debug(f"✓ 数据库查询: {question[:50]}...")
            else:
                self.log.debug(f"✗ 文档检索: {question[:50]}...")
            
            return is_db_query
            
        except Exception as e:
            self.log.error(f"LLM分类失败: {str(e)}, 问题: {question[:50]}...")
            # 出错时使用简单的启发式规则
            import re
            # 如果包含明确的日期格式或股票代码，认为是数据库查询
            if re.search(r'\b20\d{6}\b', question) or re.search(r'\b\d{6}\b', question):
                return True
            return False
    
    def filter_db_questions(self, questions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """筛选出需要数据库查询的问题"""
        db_questions = []
        self.log.info(f"开始使用LLM筛选问题，总共 {len(questions)} 个问题...")
        
        for idx, q in enumerate(tqdm(questions, desc="问题分类进度"), 1):
            if self.is_db_query_question(q['question']):
                db_questions.append(q)
            
            # 每100个问题输出一次进度
            if idx % 100 == 0:
                self.log.info(f"已处理 {idx}/{len(questions)} 个问题，筛选出 {len(db_questions)} 个数据库查询问题")
        
        self.log.info(f"筛选完成：{len(db_questions)} 个数据库查询问题 / {len(questions)} 个总问题 ({len(db_questions)/len(questions)*100:.1f}%)")
        return db_questions
    
    def generate_sql(self, question: str) -> Dict[str, Any]:
        """
        为单个问题生成SQL
        
        Returns:
            {
                'success': bool,
                'sql': str,
                'error': str,
                'time_cost': float
            }
        """
        start_time = datetime.now()
        
        try:
            sql = query_to_sql(question)
            time_cost = (datetime.now() - start_time).total_seconds()
            
            return {
                'success': True,
                'sql': sql,
                'error': None,
                'time_cost': time_cost
            }
        except Exception as e:
            time_cost = (datetime.now() - start_time).total_seconds()
            error_msg = f"{type(e).__name__}: {str(e)}"
            self.log.error(f"SQL生成失败: {error_msg}")
            
            return {
                'success': False,
                'sql': None,
                'error': error_msg,
                'time_cost': time_cost
            }
    
    def validate_sql(self, sql: str) -> Dict[str, Any]:
        """
        验证SQL的可执行性
        
        Returns:
            {
                'valid': bool,
                'result': Any,
                'error': str,
                'row_count': int,
                'time_cost': float
            }
        """
        start_time = datetime.now()
        
        try:
            result = query_db(sql)
            time_cost = (datetime.now() - start_time).total_seconds()
            
            # 计算结果行数
            row_count = 0
            if result:
                if isinstance(result, list):
                    row_count = len(result)
                elif isinstance(result, str):
                    # 尝试解析字符串结果
                    try:
                        parsed = json.loads(result)
                        if isinstance(parsed, list):
                            row_count = len(parsed)
                    except:
                        row_count = 1
            
            return {
                'valid': True,
                'result': result,
                'error': None,
                'row_count': row_count,
                'time_cost': time_cost
            }
        except Exception as e:
            time_cost = (datetime.now() - start_time).total_seconds()
            error_msg = f"{type(e).__name__}: {str(e)}"
            self.log.error(f"SQL验证失败: {error_msg}")
            
            return {
                'valid': False,
                'result': None,
                'error': error_msg,
                'row_count': 0,
                'time_cost': time_cost
            }
    
    def evaluate_batch(
        self,
        start_idx: int = 0,
        end_idx: Optional[int] = None,
        save_intermediate: bool = True
    ) -> Dict[str, Any]:
        """
        批量评估问题
        
        Args:
            start_idx: 起始索引
            end_idx: 结束索引 (None表示到最后)
            save_intermediate: 是否保存中间结果
            
        Returns:
            评估结果字典
        """
        # 加载并筛选问题
        all_questions = self.load_questions()
        db_questions = self.filter_db_questions(all_questions)
        
        # 确定批次范围
        if end_idx is None:
            end_idx = len(db_questions)
        
        batch_questions = db_questions[start_idx:end_idx]
        self.log.info(f"开始评估批次: [{start_idx}, {end_idx}), 共 {len(batch_questions)} 个问题")
        
        # 评估结果
        results = []
        stats = {
            'total': len(batch_questions),
            'sql_generation_success': 0,
            'sql_generation_failed': 0,
            'sql_valid': 0,
            'sql_invalid': 0,
            'total_time': 0
        }
        
        # 逐个评估
        for idx, q in enumerate(tqdm(batch_questions, desc="评估进度")):
            question_id = q['id']
            question_text = q['question']
            
            self.log.info("=" * 80)
            self.log.info(f"[{idx+1}/{len(batch_questions)}] 问题ID: {question_id}")
            self.log.info(f"问题: {question_text}")
            
            result = {
                'id': question_id,
                'question': question_text,
                'original_index': start_idx + idx,
                'timestamp': datetime.now().isoformat()
            }
            
            # 1. 生成SQL
            sql_result = self.generate_sql(question_text)
            result['sql_generation'] = sql_result
            
            if sql_result['success']:
                stats['sql_generation_success'] += 1
                self.log.info(f"✓ SQL生成成功 ({sql_result['time_cost']:.2f}s)")
                self.log.info(f"SQL: {sql_result['sql']}")
                
                # 2. 验证SQL
                validation = self.validate_sql(sql_result['sql'])
                result['sql_validation'] = validation
                
                if validation['valid']:
                    stats['sql_valid'] += 1
                    self.log.info(f"✓ SQL验证通过 ({validation['time_cost']:.2f}s, {validation['row_count']} 行)")
                else:
                    stats['sql_invalid'] += 1
                    self.log.error(f"✗ SQL验证失败: {validation['error']}")
            else:
                stats['sql_generation_failed'] += 1
                self.log.error(f"✗ SQL生成失败: {sql_result['error']}")
                result['sql_validation'] = None
            
            stats['total_time'] += sql_result['time_cost']
            if result.get('sql_validation'):
                stats['total_time'] += result['sql_validation']['time_cost']
            
            results.append(result)
            
            # 保存中间结果
            if save_intermediate and (idx + 1) % 10 == 0:
                self._save_intermediate_results(results, stats, start_idx, idx + 1)
        
        # 计算统计信息
        stats['avg_time_per_question'] = stats['total_time'] / stats['total'] if stats['total'] > 0 else 0
        stats['sql_generation_success_rate'] = stats['sql_generation_success'] / stats['total'] if stats['total'] > 0 else 0
        stats['sql_valid_rate'] = stats['sql_valid'] / stats['sql_generation_success'] if stats['sql_generation_success'] > 0 else 0
        
        self.log.info("=" * 80)
        self.log.info("评估完成")
        self.log.info(f"总问题数: {stats['total']}")
        self.log.info(f"SQL生成成功: {stats['sql_generation_success']} ({stats['sql_generation_success_rate']*100:.1f}%)")
        self.log.info(f"SQL验证通过: {stats['sql_valid']} ({stats['sql_valid_rate']*100:.1f}%)")
        self.log.info(f"平均耗时: {stats['avg_time_per_question']:.2f}s")
        self.log.info("=" * 80)
        
        return {
            'batch_info': {
                'start_idx': start_idx,
                'end_idx': end_idx,
                'timestamp': datetime.now().isoformat()
            },
            'stats': stats,
            'results': results
        }
    
    def _save_intermediate_results(
        self,
        results: List[Dict[str, Any]],
        stats: Dict[str, Any],
        start_idx: int,
        current_idx: int
    ):
        """保存中间结果"""
        filename = f"intermediate_batch_{start_idx}_{current_idx}.json"
        filepath = self.output_dir / filename
        
        intermediate_data = {
            'batch_info': {
                'start_idx': start_idx,
                'current_idx': current_idx,
                'timestamp': datetime.now().isoformat()
            },
            'stats': stats,
            'results': results
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(intermediate_data, f, ensure_ascii=False, indent=2)
        
        self.log.info(f"保存中间结果: {filepath}")
    
    def save_results(
        self,
        results: Dict[str, Any],
        output_file: Optional[str] = None
    ):
        """保存评估结果"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"eval_results_{timestamp}.json"
        
        output_path = self.output_dir / output_file
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        self.log.info(f"评估结果已保存: {output_path}")
        
        # 生成简化的统计报告
        self._generate_summary_report(results, output_path.with_suffix('.txt'))
    
    def filter_and_save_questions(self, output_file: Optional[str] = None):
        """
        只筛选问题并保存，不进行SQL生成
        
        Args:
            output_file: 输出文件名
        """
        # 加载所有问题
        all_questions = self.load_questions()
        
        # 筛选数据库查询问题
        db_questions = self.filter_db_questions(all_questions)
        
        # 准备输出
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"filtered_questions_{timestamp}.json"
        
        output_path = self.output_dir / output_file
        
        # 保存筛选后的问题
        filtered_data = {
            'filter_info': {
                'total_questions': len(all_questions),
                'filtered_questions': len(db_questions),
                'filter_rate': len(db_questions) / len(all_questions) if all_questions else 0,
                'timestamp': datetime.now().isoformat()
            },
            'questions': db_questions
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(filtered_data, f, ensure_ascii=False, indent=2)
        
        self.log.info("=" * 80)
        self.log.info("问题筛选完成")
        self.log.info(f"总问题数: {len(all_questions)}")
        self.log.info(f"数据库查询问题: {len(db_questions)} ({len(db_questions)/len(all_questions)*100:.1f}%)")
        self.log.info(f"结果已保存: {output_path}")
        self.log.info("=" * 80)
        
        # 显示示例
        self.log.info("\n前5个筛选出的问题:")
        for idx, q in enumerate(db_questions[:5], 1):
            self.log.info(f"  {idx}. [{q['id']}] {q['question'][:60]}...")
    
    def evaluate_from_filtered(
        self,
        filtered_file: str,
        start_idx: int = 0,
        end_idx: Optional[int] = None,
        save_intermediate: bool = True
    ) -> Dict[str, Any]:
        """
        从筛选后的问题文件加载并评估
        
        Args:
            filtered_file: 筛选后的问题文件路径
            start_idx: 起始索引
            end_idx: 结束索引
            save_intermediate: 是否保存中间结果
            
        Returns:
            评估结果字典
        """
        # 加载筛选后的问题
        filtered_path = Path(filtered_file)
        if not filtered_path.is_absolute():
            filtered_path = self.project_root / filtered_file
        
        self.log.info(f"从筛选文件加载问题: {filtered_path}")
        
        with open(filtered_path, 'r', encoding='utf-8') as f:
            filtered_data = json.load(f)
        
        db_questions = filtered_data['questions']
        self.log.info(f"加载了 {len(db_questions)} 个数据库查询问题")
        
        # 确定批次范围
        if end_idx is None:
            end_idx = len(db_questions)
        
        batch_questions = db_questions[start_idx:end_idx]
        self.log.info(f"开始评估批次: [{start_idx}, {end_idx}), 共 {len(batch_questions)} 个问题")
        
        # 评估结果
        results = []
        stats = {
            'total': len(batch_questions),
            'sql_generation_success': 0,
            'sql_generation_failed': 0,
            'sql_valid': 0,
            'sql_invalid': 0,
            'total_time': 0
        }
        
        # 逐个评估
        for idx, q in enumerate(tqdm(batch_questions, desc="评估进度")):
            question_id = q['id']
            question_text = q['question']
            
            self.log.info("=" * 80)
            self.log.info(f"[{idx+1}/{len(batch_questions)}] 问题ID: {question_id}")
            self.log.info(f"问题: {question_text}")
            
            result = {
                'id': question_id,
                'question': question_text,
                'original_index': start_idx + idx,
                'timestamp': datetime.now().isoformat()
            }
            
            # 1. 生成SQL
            sql_result = self.generate_sql(question_text)
            result['sql_generation'] = sql_result
            
            if sql_result['success']:
                stats['sql_generation_success'] += 1
                self.log.info(f"✓ SQL生成成功 ({sql_result['time_cost']:.2f}s)")
                self.log.info(f"SQL: {sql_result['sql']}")
                
                # 2. 验证SQL
                validation = self.validate_sql(sql_result['sql'])
                result['sql_validation'] = validation
                
                if validation['valid']:
                    stats['sql_valid'] += 1
                    self.log.info(f"✓ SQL验证通过 ({validation['time_cost']:.2f}s, {validation['row_count']} 行)")
                else:
                    stats['sql_invalid'] += 1
                    self.log.error(f"✗ SQL验证失败: {validation['error']}")
            else:
                stats['sql_generation_failed'] += 1
                self.log.error(f"✗ SQL生成失败: {sql_result['error']}")
                result['sql_validation'] = None
            
            stats['total_time'] += sql_result['time_cost']
            if result.get('sql_validation'):
                stats['total_time'] += result['sql_validation']['time_cost']
            
            results.append(result)
            
            # 保存中间结果
            if save_intermediate and (idx + 1) % 10 == 0:
                self._save_intermediate_results(results, stats, start_idx, idx + 1)
        
        # 计算统计信息
        stats['avg_time_per_question'] = stats['total_time'] / stats['total'] if stats['total'] > 0 else 0
        stats['sql_generation_success_rate'] = stats['sql_generation_success'] / stats['total'] if stats['total'] > 0 else 0
        stats['sql_valid_rate'] = stats['sql_valid'] / stats['sql_generation_success'] if stats['sql_generation_success'] > 0 else 0
        
        self.log.info("=" * 80)
        self.log.info("评估完成")
        self.log.info(f"总问题数: {stats['total']}")
        self.log.info(f"SQL生成成功: {stats['sql_generation_success']} ({stats['sql_generation_success_rate']*100:.1f}%)")
        self.log.info(f"SQL验证通过: {stats['sql_valid']} ({stats['sql_valid_rate']*100:.1f}%)")
        self.log.info(f"平均耗时: {stats['avg_time_per_question']:.2f}s")
        self.log.info("=" * 80)
        
        return {
            'batch_info': {
                'start_idx': start_idx,
                'end_idx': end_idx,
                'filtered_file': str(filtered_path),
                'timestamp': datetime.now().isoformat()
            },
            'stats': stats,
            'results': results
        }
    
    def _generate_summary_report(
        self,
        results: Dict[str, Any],
        output_path: Path
    ):
        """生成简化的统计报告"""
        stats = results['stats']
        
        report_lines = [
            "=" * 80,
            "SQL生成评估报告",
            "=" * 80,
            f"批次范围: [{results['batch_info']['start_idx']}, {results['batch_info']['end_idx']})",
            f"评估时间: {results['batch_info']['timestamp']}",
            "",
            "统计信息:",
            f"  总问题数: {stats['total']}",
            f"  SQL生成成功: {stats['sql_generation_success']} ({stats['sql_generation_success_rate']*100:.1f}%)",
            f"  SQL生成失败: {stats['sql_generation_failed']}",
            f"  SQL验证通过: {stats['sql_valid']} ({stats['sql_valid_rate']*100:.1f}%)",
            f"  SQL验证失败: {stats['sql_invalid']}",
            f"  总耗时: {stats['total_time']:.2f}s",
            f"  平均耗时: {stats['avg_time_per_question']:.2f}s/问题",
            "",
            "失败案例分析:",
            ""
        ]
        
        # 统计失败原因
        sql_gen_errors = {}
        sql_val_errors = {}
        
        for result in results['results']:
            if not result['sql_generation']['success']:
                error = result['sql_generation']['error']
                sql_gen_errors[error] = sql_gen_errors.get(error, 0) + 1
            elif result['sql_validation'] and not result['sql_validation']['valid']:
                error = result['sql_validation']['error']
                sql_val_errors[error] = sql_val_errors.get(error, 0) + 1
        
        if sql_gen_errors:
            report_lines.append("SQL生成失败原因:")
            for error, count in sorted(sql_gen_errors.items(), key=lambda x: x[1], reverse=True):
                report_lines.append(f"  [{count}次] {error}")
            report_lines.append("")
        
        if sql_val_errors:
            report_lines.append("SQL验证失败原因:")
            for error, count in sorted(sql_val_errors.items(), key=lambda x: x[1], reverse=True):
                report_lines.append(f"  [{count}次] {error}")
            report_lines.append("")
        
        report_lines.append("=" * 80)
        
        # 写入报告
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))
        
        self.log.info(f"统计报告已保存: {output_path}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='SQL生成离线评估工具')
    parser.add_argument('--mode', type=str, choices=['filter', 'eval', 'full'], default='full',
                       help='运行模式: filter=只筛选问题, eval=只生成SQL(需要filtered-questions), full=完整流程')
    parser.add_argument('--start', type=int, default=0, help='起始索引')
    parser.add_argument('--end', type=int, default=None, help='结束索引')
    parser.add_argument('--output', type=str, default=None, help='输出文件名')
    parser.add_argument('--config', type=str, default=None, help='配置文件目录')
    parser.add_argument('--question-file', type=str, 
                       default='bs_challenge_financial_14b_dataset/question.json',
                       help='问题文件路径')
    parser.add_argument('--filtered-questions', type=str, default=None,
                       help='筛选后的问题文件(用于eval模式)')
    parser.add_argument('--output-dir', type=str,
                       default='offline_sql_eval/results',
                       help='输出目录')
    
    args = parser.parse_args()
    
    # 创建评估器
    evaluator = SQLGenerationEvaluator(
        question_file=args.question_file,
        output_dir=args.output_dir,
        config_dir=args.config
    )
    
    if args.mode == 'filter':
        # 只筛选问题
        evaluator.filter_and_save_questions(args.output)
        
    elif args.mode == 'eval':
        # 只生成SQL和验证（基于已筛选的问题）
        if not args.filtered_questions:
            print("错误: eval模式需要指定 --filtered-questions 参数")
            return 1
        
        results = evaluator.evaluate_from_filtered(
            filtered_file=args.filtered_questions,
            start_idx=args.start,
            end_idx=args.end,
            save_intermediate=True
        )
        evaluator.save_results(results, args.output)
        
    else:  # full mode
        # 完整流程：筛选 + 生成 + 验证
        results = evaluator.evaluate_batch(
            start_idx=args.start,
            end_idx=args.end,
            save_intermediate=True
        )
        evaluator.save_results(results, args.output)

def eval_only(filtered_file: str, start_idx: int, end_idx: int, output: str):
    output_dir = "offline_sql_eval/results"
    evaluator = SQLGenerationEvaluator(
        question_file=filtered_file,
        output_dir=output_dir,
    )
    evaluator.evaluate_from_filtered(filtered_file, start_idx, end_idx, save_intermediate=True)


if __name__ == "__main__":
    main()

