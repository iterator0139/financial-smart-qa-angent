#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
结果验证脚本 - 验证生成的结果文件格式是否符合提交要求
"""

import json
import sys
import argparse
from pathlib import Path
from typing import List, Dict, Any, Set

def validate_result_file(file_path: str) -> Dict[str, Any]:
    """
    验证结果文件
    
    Args:
        file_path: 结果文件路径
        
    Returns:
        验证结果
    """
    validation_result = {
        "valid": True,
        "errors": [],
        "warnings": [],
        "statistics": {
            "total_entries": 0,
            "valid_entries": 0,
            "invalid_entries": 0,
            "missing_fields": 0,
            "duplicate_ids": 0
        }
    }
    
    if not Path(file_path).exists():
        validation_result["valid"] = False
        validation_result["errors"].append(f"文件不存在: {file_path}")
        return validation_result
    
    # 检查文件编码
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except UnicodeDecodeError:
        validation_result["valid"] = False
        validation_result["errors"].append("文件不是UTF-8编码")
        return validation_result
    
    # 逐行验证JSON格式
    seen_ids: Set[int] = set()
    line_number = 0
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line_number += 1
                line = line.strip()
                
                if not line:
                    continue
                
                validation_result["statistics"]["total_entries"] += 1
                
                try:
                    # 解析JSON
                    entry = json.loads(line)
                    
                    # 检查必需字段
                    required_fields = ["id", "question", "answer"]
                    missing_fields = []
                    
                    for field in required_fields:
                        if field not in entry:
                            missing_fields.append(field)
                    
                    if missing_fields:
                        validation_result["errors"].append(
                            f"第{line_number}行缺少字段: {missing_fields}"
                        )
                        validation_result["statistics"]["missing_fields"] += 1
                        validation_result["statistics"]["invalid_entries"] += 1
                        continue
                    
                    # 检查字段类型
                    if not isinstance(entry["id"], int):
                        validation_result["errors"].append(
                            f"第{line_number}行 id 字段类型错误，应为整数"
                        )
                        validation_result["statistics"]["invalid_entries"] += 1
                        continue
                    
                    if not isinstance(entry["question"], str):
                        validation_result["errors"].append(
                            f"第{line_number}行 question 字段类型错误，应为字符串"
                        )
                        validation_result["statistics"]["invalid_entries"] += 1
                        continue
                    
                    if not isinstance(entry["answer"], str):
                        validation_result["errors"].append(
                            f"第{line_number}行 answer 字段类型错误，应为字符串"
                        )
                        validation_result["statistics"]["invalid_entries"] += 1
                        continue
                    
                    # 检查重复ID
                    entry_id = entry["id"]
                    if entry_id in seen_ids:
                        validation_result["errors"].append(
                            f"第{line_number}行 发现重复ID: {entry_id}"
                        )
                        validation_result["statistics"]["duplicate_ids"] += 1
                        validation_result["statistics"]["invalid_entries"] += 1
                        continue
                    
                    seen_ids.add(entry_id)
                    
                    # 检查字段内容
                    if not entry["question"].strip():
                        validation_result["warnings"].append(
                            f"第{line_number}行 question 字段为空"
                        )
                    
                    if not entry["answer"].strip():
                        validation_result["warnings"].append(
                            f"第{line_number}行 answer 字段为空"
                        )
                    
                    # 检查额外字段
                    extra_fields = set(entry.keys()) - set(required_fields)
                    if extra_fields:
                        validation_result["warnings"].append(
                            f"第{line_number}行 包含额外字段: {list(extra_fields)}"
                        )
                    
                    validation_result["statistics"]["valid_entries"] += 1
                    
                except json.JSONDecodeError as e:
                    validation_result["errors"].append(
                        f"第{line_number}行 JSON格式错误: {e}"
                    )
                    validation_result["statistics"]["invalid_entries"] += 1
                    
    except Exception as e:
        validation_result["valid"] = False
        validation_result["errors"].append(f"文件读取错误: {e}")
        return validation_result
    
    # 最终验证结果
    if validation_result["statistics"]["invalid_entries"] > 0:
        validation_result["valid"] = False
    
    return validation_result

def compare_with_questions(result_file: str, question_file: str) -> Dict[str, Any]:
    """
    对比结果文件与问题文件，检查完整性
    
    Args:
        result_file: 结果文件路径
        question_file: 问题文件路径
        
    Returns:
        对比结果
    """
    comparison_result = {
        "complete": True,
        "errors": [],
        "statistics": {
            "total_questions": 0,
            "answered_questions": 0,
            "missing_questions": [],
            "extra_questions": []
        }
    }
    
    # 读取问题文件
    try:
        question_ids = set()
        with open(question_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    question_data = json.loads(line.strip())
                    question_ids.add(question_data["id"])
        
        comparison_result["statistics"]["total_questions"] = len(question_ids)
        
    except Exception as e:
        comparison_result["complete"] = False
        comparison_result["errors"].append(f"读取问题文件失败: {e}")
        return comparison_result
    
    # 读取结果文件
    try:
        result_ids = set()
        with open(result_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    result_data = json.loads(line.strip())
                    result_ids.add(result_data["id"])
        
        comparison_result["statistics"]["answered_questions"] = len(result_ids)
        
    except Exception as e:
        comparison_result["complete"] = False
        comparison_result["errors"].append(f"读取结果文件失败: {e}")
        return comparison_result
    
    # 找出缺失和多余的问题
    missing_questions = question_ids - result_ids
    extra_questions = result_ids - question_ids
    
    comparison_result["statistics"]["missing_questions"] = sorted(list(missing_questions))
    comparison_result["statistics"]["extra_questions"] = sorted(list(extra_questions))
    
    if missing_questions:
        comparison_result["complete"] = False
        comparison_result["errors"].append(
            f"缺失 {len(missing_questions)} 个问题的答案"
        )
    
    if extra_questions:
        comparison_result["errors"].append(
            f"包含 {len(extra_questions)} 个额外的问题"
        )
    
    return comparison_result

def print_validation_report(validation_result: Dict[str, Any], 
                          comparison_result: Dict[str, Any] = None):
    """打印验证报告"""
    
    print("=" * 60)
    print("结果文件验证报告")
    print("=" * 60)
    
    # 格式验证结果
    print(f"\n📄 格式验证: {'✅ 通过' if validation_result['valid'] else '❌ 失败'}")
    
    stats = validation_result["statistics"]
    print(f"  - 总条目数: {stats['total_entries']}")
    print(f"  - 有效条目: {stats['valid_entries']}")
    print(f"  - 无效条目: {stats['invalid_entries']}")
    
    if validation_result["errors"]:
        print(f"\n❌ 错误 ({len(validation_result['errors'])} 个):")
        for error in validation_result["errors"][:10]:  # 只显示前10个错误
            print(f"  - {error}")
        if len(validation_result["errors"]) > 10:
            print(f"  ... 还有 {len(validation_result['errors']) - 10} 个错误")
    
    if validation_result["warnings"]:
        print(f"\n⚠️  警告 ({len(validation_result['warnings'])} 个):")
        for warning in validation_result["warnings"][:5]:  # 只显示前5个警告
            print(f"  - {warning}")
        if len(validation_result["warnings"]) > 5:
            print(f"  ... 还有 {len(validation_result['warnings']) - 5} 个警告")
    
    # 完整性验证结果
    if comparison_result:
        print(f"\n📊 完整性验证: {'✅ 完整' if comparison_result['complete'] else '❌ 不完整'}")
        
        comp_stats = comparison_result["statistics"]
        print(f"  - 总问题数: {comp_stats['total_questions']}")
        print(f"  - 已回答问题: {comp_stats['answered_questions']}")
        
        if comp_stats['missing_questions']:
            missing_count = len(comp_stats['missing_questions'])
            print(f"  - 缺失问题: {missing_count} 个")
            if missing_count <= 10:
                print(f"    缺失的ID: {comp_stats['missing_questions']}")
            else:
                print(f"    缺失的ID: {comp_stats['missing_questions'][:10]} ...")
        
        if comp_stats['extra_questions']:
            extra_count = len(comp_stats['extra_questions'])
            print(f"  - 额外问题: {extra_count} 个")
            if extra_count <= 10:
                print(f"    额外的ID: {comp_stats['extra_questions']}")
            else:
                print(f"    额外的ID: {comp_stats['extra_questions'][:10]} ...")
        
        if comparison_result["errors"]:
            print(f"\n❌ 完整性错误:")
            for error in comparison_result["errors"]:
                print(f"  - {error}")
    
    # 总结
    print(f"\n📋 总结:")
    overall_valid = validation_result["valid"] and (not comparison_result or comparison_result["complete"])
    print(f"  - 整体状态: {'✅ 可以提交' if overall_valid else '❌ 需要修复'}")
    
    if not overall_valid:
        print(f"  - 建议: 修复上述错误后重新验证")
    
    print("=" * 60)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='验证结果文件格式')
    parser.add_argument('result_file', help='结果文件路径')
    parser.add_argument('--question_file', 
                       default='bs_challenge_financial_14b_dataset/question.json',
                       help='问题文件路径')
    parser.add_argument('--no_comparison', action='store_true',
                       help='跳过完整性对比')
    
    args = parser.parse_args()
    
    # 格式验证
    validation_result = validate_result_file(args.result_file)
    
    # 完整性对比
    comparison_result = None
    if not args.no_comparison and Path(args.question_file).exists():
        comparison_result = compare_with_questions(args.result_file, args.question_file)
    
    # 打印报告
    print_validation_report(validation_result, comparison_result)
    
    # 设置退出码
    overall_valid = validation_result["valid"] and (not comparison_result or comparison_result["complete"])
    sys.exit(0 if overall_valid else 1)

if __name__ == "__main__":
    main() 