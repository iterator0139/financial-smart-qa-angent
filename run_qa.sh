#!/bin/bash

# 智能问答系统执行脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_message() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
}

# 显示帮助信息
show_help() {
    echo "智能问答系统执行脚本"
    echo ""
    echo "用法:"
    echo "  $0 test [--start_id N] [--count N]     # 快速测试指定数量的问题"
    echo "  $0 batch [--start_id N] [--end_id N]   # 批量处理问题"
    echo "  $0 resume [--resume_from N]            # 恢复处理"
    echo "  $0 all                                 # 处理所有问题"
    echo "  $0 help                                # 显示此帮助信息"
    echo ""
    echo "参数说明:"
    echo "  --start_id N     从第N个问题开始 (默认: 0)"
    echo "  --end_id N       处理到第N个问题 (不包含)"
    echo "  --count N        处理N个问题 (默认: 5)"
    echo "  --resume_from N  从第N个问题恢复处理"
    echo ""
    echo "示例:"
    echo "  $0 test                    # 测试前5个问题"
    echo "  $0 test --start_id 10 --count 3  # 从第10个问题开始测试3个"
    echo "  $0 batch --start_id 0 --end_id 50  # 处理前50个问题"
    echo "  $0 resume --resume_from 50  # 从第50个问题恢复处理"
    echo "  $0 all                     # 处理所有1000个问题"
}

# 激活conda环境并检查Python
setup_environment() {
    # 尝试激活smart-qa环境
    if [ -f "$HOME/miniforge3/bin/activate" ] || [ -f "$HOME/anaconda3/bin/activate" ] || [ -f "$HOME/miniconda3/bin/activate" ]; then
        # 查找conda安装路径
        CONDA_BASE=""
        for conda_path in "$HOME/miniforge3" "$HOME/anaconda3" "$HOME/miniconda3"; do
            if [ -f "$conda_path/bin/activate" ]; then
                CONDA_BASE="$conda_path"
                break
            fi
        done
        
        if [ -n "$CONDA_BASE" ]; then
            print_message $YELLOW "正在激活conda环境: smart-qa"
            # 激活conda环境
            source "$CONDA_BASE/bin/activate" smart-qa 2>/dev/null || {
                print_message $YELLOW "smart-qa环境不存在，使用base环境"
                source "$CONDA_BASE/bin/activate" base 2>/dev/null || {
                    print_message $YELLOW "无法激活conda环境，使用系统Python"
                }
            }
        fi
    fi
    
    # 检查Python命令
    if command -v python &> /dev/null; then
        PYTHON_CMD="python"
    elif command -v python3 &> /dev/null; then
        PYTHON_CMD="python3"
    else
        print_message $RED "错误: 未找到python或python3命令"
        exit 1
    fi
    
    print_message $GREEN "✓ 环境设置完成 (使用: $PYTHON_CMD)"
    
    # 显示当前Python路径
    PYTHON_PATH=$(which $PYTHON_CMD)
    print_message $GREEN "✓ Python路径: $PYTHON_PATH"
}

# 检查依赖文件
check_dependencies() {
    if [ ! -f "bs_challenge_financial_14b_dataset/question.json" ]; then
        print_message $RED "错误: 未找到问题文件 bs_challenge_financial_14b_dataset/question.json"
        exit 1
    fi
    
    if [ ! -f "run_qa_batch.py" ]; then
        print_message $RED "错误: 未找到批量处理脚本 run_qa_batch.py"
        exit 1
    fi
    
    if [ ! -f "quick_test.py" ]; then
        print_message $RED "错误: 未找到快速测试脚本 quick_test.py"
        exit 1
    fi
    
    print_message $GREEN "✓ 依赖文件检查通过"
}

# 快速测试
run_test() {
    local start_id=0
    local count=5
    
    # 解析参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            --start_id)
                start_id="$2"
                shift 2
                ;;
            --count)
                count="$2"
                shift 2
                ;;
            *)
                print_message $RED "未知参数: $1"
                exit 1
                ;;
        esac
    done
    
    print_message $BLUE "开始快速测试..."
    print_message $YELLOW "参数: start_id=$start_id, count=$count"
    
    $PYTHON_CMD quick_test.py --start_id $start_id --count $count
}

# 批量处理
run_batch() {
    local start_id=0
    local end_id=""
    local extra_args=""
    
    # 解析参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            --start_id)
                start_id="$2"
                extra_args="$extra_args --start_id $2"
                shift 2
                ;;
            --end_id)
                end_id="$2"
                extra_args="$extra_args --end_id $2"
                shift 2
                ;;
            *)
                print_message $RED "未知参数: $1"
                exit 1
                ;;
        esac
    done
    
    print_message $BLUE "开始批量处理..."
    print_message $YELLOW "参数: start_id=$start_id, end_id=${end_id:-'全部'}"
    
    $PYTHON_CMD run_qa_batch.py $extra_args
}

# 恢复处理
run_resume() {
    local resume_from=""
    local extra_args=""
    
    # 解析参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            --resume_from)
                resume_from="$2"
                extra_args="$extra_args --resume_from $2"
                shift 2
                ;;
            *)
                print_message $RED "未知参数: $1"
                exit 1
                ;;
        esac
    done
    
    if [ -z "$resume_from" ]; then
        print_message $RED "错误: 恢复模式需要指定 --resume_from 参数"
        exit 1
    fi
    
    print_message $BLUE "开始恢复处理..."
    print_message $YELLOW "从问题ID $resume_from 开始恢复"
    
    $PYTHON_CMD run_qa_batch.py $extra_args
}

# 处理所有问题
run_all() {
    print_message $BLUE "开始处理所有问题..."
    print_message $YELLOW "这可能需要较长时间，请耐心等待..."
    
    $PYTHON_CMD run_qa_batch.py
}

# 主函数
main() {
    print_message $GREEN "=" * 60
    print_message $GREEN "智能问答系统 - 批量执行脚本"
    print_message $GREEN "=" * 60
    
    # 设置环境
    setup_environment
    check_dependencies
    
    # 解析命令
    case ${1:-help} in
        test)
            shift
            run_test "$@"
            ;;
        batch)
            shift
            run_batch "$@"
            ;;
        resume)
            shift
            run_resume "$@"
            ;;
        all)
            run_all
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_message $RED "未知命令: $1"
            echo ""
            show_help
            exit 1
            ;;
    esac
    
    print_message $GREEN "=" * 60
    print_message $GREEN "执行完成!"
    print_message $GREEN "=" * 60
}

# 运行主函数
main "$@" 