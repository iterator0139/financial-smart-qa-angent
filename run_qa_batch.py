#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
批量问答执行脚本
读取所有问题，使用智能问答系统生成答案，并按提交要求组织结果
"""

import json
import os
import sys
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import traceback

# 添加项目根目录到路径
project_root = Path(__file__).resolve().parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

# 导入相关模块
from src.utils.logger import get_logger
from src.config.config_manager import ConfigManager
from src.planner.planner import create_default_custom_react_agent

class QABatchProcessor:
    """批量问答处理器"""
    
    def __init__(self, model_name: str = "qwen-plus-2025-09-11", max_steps: int = 8):
        """
        初始化批量处理器
        
        Args:
            model_name: 模型名称
            max_steps: 最大推理步骤数
        """
        self.logger = get_logger()
        self.model_name = model_name
        self.max_steps = max_steps
        
        # 初始化配置
        self.config = ConfigManager()
        config_dir = project_root / "src" / "conf"
        self.config.init(config_dir)
        
        # 初始化智能问答代理
        self.logger.info(f"初始化智能问答代理，模型: {model_name}")
        self.agent = create_default_custom_react_agent(
            model_name=model_name,
            config=self.config,
            max_steps=max_steps
        )
        
        self.logger.info("批量问答处理器初始化完成")
    
    def load_questions(self, question_file: str) -> List[Dict[str, Any]]:
        """
        加载问题文件
        
        Args:
            question_file: 问题文件路径
            
        Returns:
            问题列表
        """
        questions = []
        
        try:
            with open(question_file, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        question_data = json.loads(line)
                        questions.append(question_data)
                    except json.JSONDecodeError as e:
                        self.logger.error(f"第{line_num}行JSON解析失败: {e}")
                        continue
            
            self.logger.info(f"成功加载 {len(questions)} 个问题")
            return questions
            
        except Exception as e:
            self.logger.error(f"加载问题文件失败: {e}")
            raise
    
    def process_single_question(self, question_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理单个问题
        
        Args:
            question_data: 问题数据
            
        Returns:
            结果数据
        """
        question_id = question_data.get('id')
        question_text = question_data.get('question')
        
        self.logger.info(f"开始处理问题 {question_id}: {question_text[:50]}...")
        
        try:
            # 使用智能问答代理获取答案
            answer = self.agent.single_query(question_text)
            
            # 构建结果
            result = {
                "id": question_id,
                "question": question_text,
                "answer": answer if answer else "抱歉，无法获取该问题的答案。"
            }
            
            self.logger.info(f"问题 {question_id} 处理完成")
            return result
            
        except Exception as e:
            self.logger.error(f"处理问题 {question_id} 时发生错误: {e}")
            self.logger.error(f"错误详情: {traceback.format_exc()}")
            
            # 返回错误结果
            result = {
                "id": question_id,
                "question": question_text,
                "answer": f"处理该问题时发生错误: {str(e)}"
            }
            return result
    
    def save_results(self, results: List[Dict[str, Any]], output_file: str):
        """
        保存结果到文件
        
        Args:
            results: 结果列表
            output_file: 输出文件路径
        """
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                for result in results:
                    json_line = json.dumps(result, ensure_ascii=False)
                    f.write(json_line + '\n')
            
            self.logger.info(f"结果已保存到: {output_file}")
            
        except Exception as e:
            self.logger.error(f"保存结果失败: {e}")
            raise
    
    def process_batch(self, question_file: str, output_file: str, 
                     start_id: int = 0, end_id: int = None, 
                     resume_from: int = None):
        """
        批量处理问题
        
        Args:
            question_file: 问题文件路径
            output_file: 输出文件路径
            start_id: 开始处理的问题ID
            end_id: 结束处理的问题ID (不包含)
            resume_from: 从指定ID恢复处理
        """
        self.logger.info("开始批量处理问题")
        self.logger.info(f"问题文件: {question_file}")
        self.logger.info(f"输出文件: {output_file}")
        self.logger.info(f"处理范围: {start_id} - {end_id if end_id else '全部'}")
        
        # 加载问题
        questions = self.load_questions(question_file)
        
        # 确定处理范围
        if end_id is None:
            end_id = len(questions)
        
        # 如果是恢复模式，检查已有结果
        processed_ids = set()
        results = []
        
        if resume_from is not None:
            if os.path.exists(output_file):
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        for line in f:
                            if line.strip():
                                result = json.loads(line.strip())
                                results.append(result)
                                processed_ids.add(result['id'])
                    self.logger.info(f"恢复模式: 已处理 {len(processed_ids)} 个问题")
                except Exception as e:
                    self.logger.warning(f"读取已有结果文件失败: {e}")
        
        # 处理问题
        total_questions = 0
        success_count = 0
        error_count = 0
        
        for question_data in questions:
            question_id = question_data['id']
            
            # 检查处理范围
            if question_id < start_id or question_id >= end_id:
                continue
            
            # 如果是恢复模式且已处理，跳过
            if resume_from is not None and question_id in processed_ids:
                continue
            
            total_questions += 1
            
            try:
                result = self.process_single_question(question_data)
                results.append(result)
                success_count += 1
                
                # 每处理10个问题保存一次（防止数据丢失）
                if total_questions % 10 == 0:
                    self.save_results(results, output_file)
                    self.logger.info(f"已处理 {total_questions} 个问题，成功 {success_count} 个")
                
            except Exception as e:
                error_count += 1
                self.logger.error(f"处理问题 {question_id} 失败: {e}")
        
        # 最终保存结果
        self.save_results(results, output_file)
        
        # 统计信息
        self.logger.info("=" * 60)
        self.logger.info("批量处理完成!")
        self.logger.info(f"总处理问题数: {total_questions}")
        self.logger.info(f"成功处理: {success_count}")
        self.logger.info(f"处理失败: {error_count}")
        self.logger.info(f"结果文件: {output_file}")
        self.logger.info("=" * 60)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='批量问答处理脚本')
    parser.add_argument('--question_file', type=str, 
                       default='bs_challenge_financial_14b_dataset/question.json',
                       help='问题文件路径')
    parser.add_argument('--output_file', type=str, 
                       default='submit_result.jsonl',
                       help='输出文件路径')
    parser.add_argument('--model', type=str, 
                       default='qwen-plus-2025-09-11',
                       help='使用的模型名称')
    parser.add_argument('--max_steps', type=int, default=8,
                       help='最大推理步骤数')
    parser.add_argument('--start_id', type=int, default=0,
                       help='开始处理的问题ID')
    parser.add_argument('--end_id', type=int, default=None,
                       help='结束处理的问题ID')
    parser.add_argument('--resume_from', type=int, default=None,
                       help='从指定ID恢复处理')
    
    args = parser.parse_args()
    
    # 初始化日志系统
    from src.utils.logger import logger as async_logger
    async_logger.init()
    
    # 创建处理器并执行
    processor = QABatchProcessor(
        model_name=args.model,
        max_steps=args.max_steps
    )
    
    processor.process_batch(
        question_file=args.question_file,
        output_file=args.output_file,
        start_id=args.start_id,
        end_id=args.end_id,
        resume_from=args.resume_from
    )


if __name__ == "__main__":
    main() 