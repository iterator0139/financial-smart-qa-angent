#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
快速测试脚本 - 用于测试少量问题
"""

import json
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).resolve().parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.utils.logger import get_logger
from src.config.config_manager import ConfigManager
from src.planner.planner import create_default_custom_react_agent

def test_questions(start_id: int = 0, count: int = 5):
    """测试指定数量的问题"""
    
    # 初始化日志系统
    from src.utils.logger import logger as async_logger
    async_logger.init()
    
    logger = get_logger()
    logger.info("开始快速测试...")
    
    # 初始化配置
    config = ConfigManager()
    config_dir = project_root / "src" / "conf"
    config.init(config_dir)
    
    # 创建智能问答代理
    logger.info("初始化智能问答代理...")
    agent = create_default_custom_react_agent(
        model_name="qwen-plus-2025-09-11",
        config=config,
        max_steps=8
    )
    
    # 读取问题
    question_file = "bs_challenge_financial_14b_dataset/question.json"
    questions = []
    
    with open(question_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                questions.append(json.loads(line.strip()))
    
    # 处理指定范围的问题
    results = []
    for i, question_data in enumerate(questions[start_id:start_id + count]):
        actual_id = start_id + i
        question_id = question_data['id']
        question_text = question_data['question']
        
        print(f"\n{'='*60}")
        print(f"测试问题 {actual_id} (ID: {question_id})")
        print(f"问题: {question_text}")
        print(f"{'='*60}")
        
        try:
            answer = agent.single_query(question_text)
            result = {
                "id": question_id,
                "question": question_text,
                "answer": answer if answer else "无法获取答案"
            }
            results.append(result)
            
            print(f"\n✅ 答案: {answer}")
            
        except Exception as e:
            logger.error(f"处理问题 {question_id} 失败: {e}")
            result = {
                "id": question_id,
                "question": question_text,
                "answer": f"处理失败: {str(e)}"
            }
            results.append(result)
            print(f"\n❌ 处理失败: {e}")
    
    # 保存测试结果
    output_file = f"test_result_{start_id}_{count}.jsonl"
    with open(output_file, 'w', encoding='utf-8') as f:
        for result in results:
            f.write(json.dumps(result, ensure_ascii=False) + '\n')
    
    print(f"\n{'='*60}")
    print(f"测试完成! 结果保存到: {output_file}")
    print(f"处理了 {len(results)} 个问题")
    print(f"{'='*60}")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='快速测试脚本')
    parser.add_argument('--start_id', type=int, default=0, help='开始的问题ID')
    parser.add_argument('--count', type=int, default=5, help='测试问题数量')
    
    args = parser.parse_args()
    
    test_questions(args.start_id, args.count) 