#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
进度监控脚本 - 实时查看批量处理进度
"""

import json
import os
import time
from pathlib import Path
from datetime import datetime, timedelta
import argparse

def count_lines(file_path):
    """计算文件行数"""
    if not os.path.exists(file_path):
        return 0
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return sum(1 for _ in f)
    except:
        return 0

def get_latest_result_file():
    """获取最新的结果文件"""
    current_dir = Path('.')
    result_files = list(current_dir.glob('*result*.jsonl'))
    
    if not result_files:
        return None
    
    # 按修改时间排序，获取最新的
    latest_file = max(result_files, key=lambda f: f.stat().st_mtime)
    return latest_file

def parse_result_file(file_path):
    """解析结果文件，获取详细信息"""
    if not os.path.exists(file_path):
        return [], 0, 0
    
    results = []
    success_count = 0
    error_count = 0
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        result = json.loads(line.strip())
                        results.append(result)
                        
                        # 检查是否成功
                        answer = result.get('answer', '')
                        if answer and answer.strip() and answer != "无法获取答案":
                            success_count += 1
                        else:
                            error_count += 1
                    except json.JSONDecodeError:
                        error_count += 1
    except:
        pass
    
    return results, success_count, error_count

def estimate_remaining_time(processed, total, start_time):
    """估算剩余时间"""
    if processed == 0:
        return "未知"
    
    elapsed = time.time() - start_time
    avg_time_per_item = elapsed / processed
    remaining_items = total - processed
    remaining_seconds = remaining_items * avg_time_per_item
    
    return str(timedelta(seconds=int(remaining_seconds)))

def format_duration(seconds):
    """格式化持续时间"""
    return str(timedelta(seconds=int(seconds)))

def monitor_progress(refresh_interval=30, total_questions=1000):
    """监控处理进度"""
    print(f"🔍 开始监控批量处理进度...")
    print(f"📊 目标问题数: {total_questions}")
    print(f"🔄 刷新间隔: {refresh_interval}秒")
    print("=" * 60)
    
    start_time = time.time()
    last_count = 0
    
    try:
        while True:
            # 获取最新结果文件
            latest_file = get_latest_result_file()
            
            if latest_file:
                # 解析结果
                results, success_count, error_count = parse_result_file(latest_file)
                processed = len(results)
                
                # 计算进度
                progress_percent = (processed / total_questions) * 100
                
                # 计算处理速度
                elapsed = time.time() - start_time
                if elapsed > 0:
                    speed = processed / elapsed * 60  # 每分钟处理数量
                else:
                    speed = 0
                
                # 估算剩余时间
                remaining_time = estimate_remaining_time(processed, total_questions, start_time)
                
                # 显示进度
                print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')}")
                print(f"📁 结果文件: {latest_file.name}")
                print(f"📈 进度: {processed}/{total_questions} ({progress_percent:.1f}%)")
                print(f"✅ 成功: {success_count}")
                print(f"❌ 失败: {error_count}")
                print(f"📊 成功率: {(success_count/processed*100):.1f}%" if processed > 0 else "成功率: 0%")
                print(f"⚡ 处理速度: {speed:.1f} 问题/分钟")
                print(f"⏱️  已用时间: {format_duration(elapsed)}")
                print(f"🕐 预计剩余: {remaining_time}")
                
                # 显示进度条
                bar_length = 50
                filled_length = int(bar_length * processed / total_questions)
                bar = '█' * filled_length + '░' * (bar_length - filled_length)
                print(f"▶️  [{bar}] {progress_percent:.1f}%")
                
                # 检查是否完成
                if processed >= total_questions:
                    print("\n🎉 处理完成！")
                    print(f"📊 最终统计:")
                    print(f"   - 总问题数: {total_questions}")
                    print(f"   - 成功处理: {success_count}")
                    print(f"   - 处理失败: {error_count}")
                    print(f"   - 成功率: {(success_count/total_questions*100):.1f}%")
                    print(f"   - 总用时: {format_duration(elapsed)}")
                    break
                
                # 显示最近处理的问题
                if processed > last_count and results:
                    print(f"\n📝 最近处理的问题:")
                    recent_results = results[max(0, processed-3):processed]
                    for r in recent_results:
                        status = "✅" if r.get('answer') and r['answer'] != "无法获取答案" else "❌"
                        print(f"   {status} ID {r.get('id', '?')}: {r.get('question', '')[:50]}...")
                
                last_count = processed
                
            else:
                print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} - 等待结果文件生成...")
            
            print("=" * 60)
            time.sleep(refresh_interval)
            
    except KeyboardInterrupt:
        print("\n\n👋 监控已停止")
        if latest_file:
            results, success_count, error_count = parse_result_file(latest_file)
            processed = len(results)
            elapsed = time.time() - start_time
            print(f"\n📊 当前统计:")
            print(f"   - 已处理: {processed}/{total_questions}")
            print(f"   - 成功: {success_count}, 失败: {error_count}")
            print(f"   - 用时: {format_duration(elapsed)}")

def main():
    parser = argparse.ArgumentParser(description='监控批量处理进度')
    parser.add_argument('--interval', '-i', type=int, default=30, help='刷新间隔（秒）')
    parser.add_argument('--total', '-t', type=int, default=1000, help='总问题数')
    
    args = parser.parse_args()
    
    monitor_progress(args.interval, args.total)

if __name__ == "__main__":
    main() 