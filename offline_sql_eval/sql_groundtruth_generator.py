"""
离线SQL评测集生成器 - 第二部分

功能：
1. 使用DeepSeek R1生成高质量的SQL作为ground truth
2. 人工审核和修正
3. 构建SQL评测数据集

使用方法:
python offline_sql_eval/sql_groundtruth_generator.py --start 0 --end 100 --output groundtruth/batch_0.json
"""

import sys
import os
from pathlib import Path
import json
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional
from tqdm import tqdm

# 添加项目根目录到Python路径
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.config import ConfigManager
from src.utils.logger import get_logger
from src.models.streaming_adapter import StreamingLLMAdapter, STREAMING_MODELS
from src.tools.db_tool import query_db
from src.prompts import QUERY_TO_SQL_PROMPT


class SQLGroundTruthGenerator:
    """SQL Ground Truth生成器"""
    
    def __init__(
        self,
        question_file: str = "bs_challenge_financial_14b_dataset/question.json",
        output_dir: str = "offline_sql_eval/groundtruth",
        config_dir: Optional[str] = None,
        model_name: str = "deepseek-r1"
    ):
        """
        初始化生成器
        
        Args:
            question_file: 问题文件路径
            output_dir: 输出目录
            config_dir: 配置文件目录
            model_name: 使用的模型名称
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
        
        # 初始化模型
        self.model_name = model_name
        self.llm = StreamingLLMAdapter(
            model=model_name,
            api_key=self.config.get("api.qwen.api_key"),
            base_url=self.config.get("api.qwen.base_url"),
            streaming_models=self.config.get("api.qwen.streaming_models", STREAMING_MODELS),
            stream_enabled=False,  # 不使用流式输出
            **self.config.get("api.qwen.default_params", {})
        )
        
        # 加载数据库schema
        self.db_schema = self._load_db_schema()
        
        self.log.info("=" * 80)
        self.log.info("SQL Ground Truth生成器初始化完成")
        self.log.info(f"使用模型: {model_name}")
        self.log.info(f"问题文件: {self.question_file}")
        self.log.info(f"输出目录: {self.output_dir}")
        self.log.info("=" * 80)
    
    def _load_db_schema(self) -> str:
        """加载数据库schema"""
        schema_file = self.project_root / "data" / "db_schema.txt"
        if schema_file.exists():
            with open(schema_file, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            self.log.warning(f"Schema文件不存在: {schema_file}")
            return ""
    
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
        判断问题是否需要数据库查询
        （与sql_generation_eval.py中的方法相同）
        """
        exclude_keywords = [
            "招股", "意向书", "报告期内", "根据", "截至", 
            "公司", "主要", "什么", "如何", "哪些",
            "是否", "为什么", "有无", "控股股东", "实际控制人",
            "发起人", "法定代表人", "董事", "监事",
            "经营范围", "主营业务", "核心技术", "竞争优势",
            "风险", "原因", "措施", "目标", "规划",
            "注册资本", "总资产", "净资产", "收入", "利润"
        ]
        
        include_keywords = [
            "日", "年", "季度", "期",
            "多少", "数量", "合计", "总共", "平均", "最高", "最低", "最大", "最小",
            "股票代码", "基金代码", "涨跌幅", "收盘价", "开盘价", "成交", "持仓",
            "一级行业", "二级行业", "行业分类",
            "查询", "计算", "帮我查", "请问", "统计"
        ]
        
        import re
        if re.search(r'\b(20\d{6}|20\d{2})\b', question):
            return True
        
        if re.search(r'\b(\d{6}|00\d{4})\b', question):
            return True
        
        question_lower = question.lower()
        if any(keyword in question_lower for keyword in exclude_keywords):
            if not any(keyword in question_lower for keyword in ["涨停", "收盘价", "成交", "持仓", "份额", "净值"]):
                return False
        
        if any(keyword in question for keyword in include_keywords):
            return True
        
        return False
    
    def filter_db_questions(self, questions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """筛选出需要数据库查询的问题"""
        db_questions = []
        for q in questions:
            if self.is_db_query_question(q['question']):
                db_questions.append(q)
        
        self.log.info(f"筛选出 {len(db_questions)} 个数据库查询问题")
        return db_questions
    
    def generate_sql_with_reasoning(self, question: str) -> Dict[str, Any]:
        """
        使用DeepSeek R1生成SQL（包含推理过程）
        
        Returns:
            {
                'success': bool,
                'sql': str,
                'reasoning': str,  # 推理过程
                'error': str,
                'time_cost': float
            }
        """
        start_time = datetime.now()
        
        # 构建增强的prompt
        prompt = f"""你是一个专业的SQL专家。请根据用户问题和数据库schema，生成准确的SQL查询语句。

# 数据库Schema
{self.db_schema}

# 用户问题
{question}

# 要求
1. 仔细分析问题的语义和数据需求
2. 选择正确的表和字段
3. 处理好日期格式、数据类型等细节
4. 考虑边界条件和特殊情况
5. 生成高效、准确的SQL语句

# 输出格式
请按以下格式输出：

## 问题分析
[详细分析问题的需求]

## SQL设计思路
[说明SQL的设计逻辑]

## FINAL SQL
[生成的SQL语句，不要包含其他文字]

注意：FINAL SQL后面只能有一条完整的SQL语句，不要有任何解释说明。
"""
        
        try:
            # 调用模型
            response = self.llm.invoke(prompt)
            time_cost = (datetime.now() - start_time).total_seconds()
            
            # 解析响应
            content = response.content if hasattr(response, 'content') else str(response)
            
            # 提取推理过程和SQL
            reasoning = self._extract_reasoning(content)
            sql = self._extract_sql(content)
            
            if not sql:
                raise ValueError("无法从响应中提取SQL语句")
            
            return {
                'success': True,
                'sql': sql,
                'reasoning': reasoning,
                'error': None,
                'time_cost': time_cost,
                'full_response': content
            }
            
        except Exception as e:
            time_cost = (datetime.now() - start_time).total_seconds()
            error_msg = f"{type(e).__name__}: {str(e)}"
            self.log.error(f"SQL生成失败: {error_msg}")
            
            return {
                'success': False,
                'sql': None,
                'reasoning': None,
                'error': error_msg,
                'time_cost': time_cost,
                'full_response': None
            }
    
    def _extract_reasoning(self, content: str) -> str:
        """提取推理过程"""
        import re
        
        # 查找"问题分析"到"FINAL SQL"之间的内容
        pattern = r'##\s*问题分析(.*?)##\s*FINAL SQL'
        match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
        
        if match:
            return match.group(1).strip()
        
        # 如果没找到，尝试提取"问题分析"之后的所有内容
        pattern2 = r'##\s*问题分析(.*)'
        match2 = re.search(pattern2, content, re.DOTALL | re.IGNORECASE)
        
        if match2:
            reasoning = match2.group(1).strip()
            # 移除FINAL SQL部分
            reasoning = re.sub(r'##\s*FINAL SQL.*', '', reasoning, flags=re.DOTALL | re.IGNORECASE)
            return reasoning.strip()
        
        return ""
    
    def _extract_sql(self, content: str) -> Optional[str]:
        """提取SQL语句"""
        import re
        
        # 查找FINAL SQL标识符
        patterns = [
            r'##\s*FINAL SQL[:\s]*\n\s*```sql\n(.*?)\n```',  # Markdown格式
            r'##\s*FINAL SQL[:\s]*\n\s*```\n(.*?)\n```',     # Markdown格式（无语言标识）
            r'##\s*FINAL SQL[:\s]*\n(.*?)(?:\n\n|\n##|$)',   # 纯文本格式
            r'FINAL SQL[:\s]*\n\s*```sql\n(.*?)\n```',       # 无##前缀
            r'FINAL SQL[:\s]*\n\s*```\n(.*?)\n```',
            r'FINAL SQL[:\s]*\n(.*?)(?:\n\n|\n##|$)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if match:
                sql = match.group(1).strip()
                # 清理SQL
                sql = self._clean_sql(sql)
                if sql:
                    return sql
        
        return None
    
    def _clean_sql(self, sql: str) -> str:
        """清理SQL语句"""
        import re
        
        # 移除多余的空白
        sql = re.sub(r'\n+', ' ', sql)
        sql = re.sub(r'\s+', ' ', sql)
        sql = sql.strip()
        
        # 移除可能的注释
        sql = re.sub(r'--.*$', '', sql, flags=re.MULTILINE)
        
        # 确保分号结尾
        if not sql.endswith(';'):
            sql += ';'
        
        return sql
    
    def validate_sql(self, sql: str) -> Dict[str, Any]:
        """
        验证SQL的可执行性并获取结果
        
        Returns:
            {
                'valid': bool,
                'result': Any,
                'result_summary': str,  # 结果摘要（用于展示）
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
            result_summary = ""
            
            if result:
                if isinstance(result, list):
                    row_count = len(result)
                    # 生成结果摘要
                    if row_count <= 3:
                        result_summary = json.dumps(result, ensure_ascii=False, indent=2)
                    else:
                        result_summary = f"返回 {row_count} 行，前3行:\n"
                        result_summary += json.dumps(result[:3], ensure_ascii=False, indent=2)
                        result_summary += "\n..."
                elif isinstance(result, str):
                    try:
                        parsed = json.loads(result)
                        if isinstance(parsed, list):
                            row_count = len(parsed)
                            result_summary = f"返回 {row_count} 行"
                        else:
                            result_summary = str(result)[:200]
                    except:
                        result_summary = str(result)[:200]
                else:
                    result_summary = str(result)[:200]
            
            return {
                'valid': True,
                'result': result,
                'result_summary': result_summary,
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
                'result_summary': None,
                'error': error_msg,
                'row_count': 0,
                'time_cost': time_cost
            }
    
    def generate_groundtruth_batch(
        self,
        start_idx: int = 0,
        end_idx: Optional[int] = None,
        save_intermediate: bool = True
    ) -> Dict[str, Any]:
        """
        批量生成ground truth
        
        Args:
            start_idx: 起始索引
            end_idx: 结束索引
            save_intermediate: 是否保存中间结果
            
        Returns:
            生成结果字典
        """
        # 加载并筛选问题
        all_questions = self.load_questions()
        db_questions = self.filter_db_questions(all_questions)
        
        # 确定批次范围
        if end_idx is None:
            end_idx = len(db_questions)
        
        batch_questions = db_questions[start_idx:end_idx]
        self.log.info(f"开始生成Ground Truth: [{start_idx}, {end_idx}), 共 {len(batch_questions)} 个问题")
        
        # 生成结果
        groundtruth_list = []
        stats = {
            'total': len(batch_questions),
            'sql_generation_success': 0,
            'sql_generation_failed': 0,
            'sql_valid': 0,
            'sql_invalid': 0,
            'total_time': 0
        }
        
        # 逐个生成
        for idx, q in enumerate(tqdm(batch_questions, desc="生成进度")):
            question_id = q['id']
            question_text = q['question']
            
            self.log.info("=" * 80)
            self.log.info(f"[{idx+1}/{len(batch_questions)}] 问题ID: {question_id}")
            self.log.info(f"问题: {question_text}")
            
            groundtruth_item = {
                'id': question_id,
                'question': question_text,
                'original_index': start_idx + idx,
                'timestamp': datetime.now().isoformat(),
                'model': self.model_name
            }
            
            # 生成SQL（包含推理）
            sql_result = self.generate_sql_with_reasoning(question_text)
            groundtruth_item['sql_generation'] = sql_result
            
            if sql_result['success']:
                stats['sql_generation_success'] += 1
                self.log.info(f"✓ SQL生成成功 ({sql_result['time_cost']:.2f}s)")
                self.log.info(f"SQL: {sql_result['sql']}")
                
                # 验证SQL
                validation = self.validate_sql(sql_result['sql'])
                groundtruth_item['sql_validation'] = validation
                
                if validation['valid']:
                    stats['sql_valid'] += 1
                    self.log.info(f"✓ SQL验证通过 ({validation['time_cost']:.2f}s)")
                    self.log.info(f"结果: {validation['result_summary']}")
                    
                    # 标记为可用的ground truth
                    groundtruth_item['is_valid_groundtruth'] = True
                    groundtruth_item['needs_manual_review'] = False
                else:
                    stats['sql_invalid'] += 1
                    self.log.error(f"✗ SQL验证失败: {validation['error']}")
                    
                    # 标记需要人工审核
                    groundtruth_item['is_valid_groundtruth'] = False
                    groundtruth_item['needs_manual_review'] = True
            else:
                stats['sql_generation_failed'] += 1
                self.log.error(f"✗ SQL生成失败: {sql_result['error']}")
                
                groundtruth_item['sql_validation'] = None
                groundtruth_item['is_valid_groundtruth'] = False
                groundtruth_item['needs_manual_review'] = True
            
            stats['total_time'] += sql_result['time_cost']
            if groundtruth_item.get('sql_validation'):
                stats['total_time'] += groundtruth_item['sql_validation']['time_cost']
            
            groundtruth_list.append(groundtruth_item)
            
            # 保存中间结果
            if save_intermediate and (idx + 1) % 5 == 0:
                self._save_intermediate_results(groundtruth_list, stats, start_idx, idx + 1)
        
        # 计算统计信息
        stats['avg_time_per_question'] = stats['total_time'] / stats['total'] if stats['total'] > 0 else 0
        stats['sql_generation_success_rate'] = stats['sql_generation_success'] / stats['total'] if stats['total'] > 0 else 0
        stats['sql_valid_rate'] = stats['sql_valid'] / stats['sql_generation_success'] if stats['sql_generation_success'] > 0 else 0
        
        self.log.info("=" * 80)
        self.log.info("Ground Truth生成完成")
        self.log.info(f"总问题数: {stats['total']}")
        self.log.info(f"SQL生成成功: {stats['sql_generation_success']} ({stats['sql_generation_success_rate']*100:.1f}%)")
        self.log.info(f"SQL验证通过: {stats['sql_valid']} ({stats['sql_valid_rate']*100:.1f}%)")
        self.log.info("=" * 80)
        
        return {
            'batch_info': {
                'start_idx': start_idx,
                'end_idx': end_idx,
                'model': self.model_name,
                'timestamp': datetime.now().isoformat()
            },
            'stats': stats,
            'groundtruth': groundtruth_list
        }
    
    def _save_intermediate_results(
        self,
        groundtruth_list: List[Dict[str, Any]],
        stats: Dict[str, Any],
        start_idx: int,
        current_idx: int
    ):
        """保存中间结果"""
        filename = f"intermediate_groundtruth_{start_idx}_{current_idx}.json"
        filepath = self.output_dir / filename
        
        intermediate_data = {
            'batch_info': {
                'start_idx': start_idx,
                'current_idx': current_idx,
                'model': self.model_name,
                'timestamp': datetime.now().isoformat()
            },
            'stats': stats,
            'groundtruth': groundtruth_list
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(intermediate_data, f, ensure_ascii=False, indent=2)
        
        self.log.info(f"保存中间结果: {filepath}")
    
    def save_groundtruth(
        self,
        groundtruth_data: Dict[str, Any],
        output_file: Optional[str] = None
    ):
        """保存ground truth数据"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"groundtruth_{timestamp}.json"
        
        output_path = self.output_dir / output_file
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(groundtruth_data, f, ensure_ascii=False, indent=2)
        
        self.log.info(f"Ground Truth已保存: {output_path}")
        
        # 生成人工审核清单
        self._generate_review_list(groundtruth_data, output_path.with_suffix('.review.txt'))
    
    def _generate_review_list(
        self,
        groundtruth_data: Dict[str, Any],
        output_path: Path
    ):
        """生成需要人工审核的清单"""
        review_items = []
        
        for item in groundtruth_data['groundtruth']:
            if item.get('needs_manual_review', False):
                review_items.append(item)
        
        if not review_items:
            self.log.info("没有需要人工审核的项目")
            return
        
        review_lines = [
            "=" * 80,
            f"需要人工审核的项目清单 (共 {len(review_items)} 项)",
            "=" * 80,
            ""
        ]
        
        for idx, item in enumerate(review_items, 1):
            review_lines.append(f"[{idx}] 问题ID: {item['id']}")
            review_lines.append(f"问题: {item['question']}")
            
            if item['sql_generation']['success']:
                review_lines.append(f"生成的SQL: {item['sql_generation']['sql']}")
                if item['sql_validation']:
                    review_lines.append(f"验证错误: {item['sql_validation']['error']}")
            else:
                review_lines.append(f"生成错误: {item['sql_generation']['error']}")
            
            review_lines.append("")
            review_lines.append("-" * 80)
            review_lines.append("")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(review_lines))
        
        self.log.info(f"人工审核清单已保存: {output_path}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='SQL Ground Truth生成工具')
    parser.add_argument('--start', type=int, default=0, help='起始索引')
    parser.add_argument('--end', type=int, default=None, help='结束索引')
    parser.add_argument('--output', type=str, default=None, help='输出文件名')
    parser.add_argument('--config', type=str, default=None, help='配置文件目录')
    parser.add_argument('--model', type=str, default='deepseek-r1', help='使用的模型名称')
    parser.add_argument('--question-file', type=str,
                       default='bs_challenge_financial_14b_dataset/question.json',
                       help='问题文件路径')
    parser.add_argument('--output-dir', type=str,
                       default='offline_sql_eval/groundtruth',
                       help='输出目录')
    
    args = parser.parse_args()
    
    # 创建生成器
    generator = SQLGroundTruthGenerator(
        question_file=args.question_file,
        output_dir=args.output_dir,
        config_dir=args.config,
        model_name=args.model
    )
    
    # 生成ground truth
    groundtruth_data = generator.generate_groundtruth_batch(
        start_idx=args.start,
        end_idx=args.end,
        save_intermediate=True
    )
    
    # 保存结果
    generator.save_groundtruth(groundtruth_data, args.output)


if __name__ == "__main__":
    main()

