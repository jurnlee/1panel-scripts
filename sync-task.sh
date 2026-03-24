#!/bin/bash
#
# 1Panel Hub 同步定时任务脚本
# 用法: ./sync-task.sh [--config /path/to/config.json]
#
# Crontab 示例:
#   # 每小时执行一次
#   0 * * * * /opt/scripts/sync-task.sh >> /var/log/panel-hub-sync.log 2>&1
#   # 每天凌晨 3 点执行
#   0 3 * * * /opt/scripts/sync-task.sh >> /var/log/panel-hub-sync.log 2>&1
#

set -e

# ============== 配置区域 ==============

# 脚本所在目录（自动获取）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 环境变量文件
ENV_FILE="${SCRIPT_DIR}/.env"

# Python 解释器
PYTHON="${PYTHON:-python3}"

# 默认配置文件
DEFAULT_CONFIG="${SCRIPT_DIR}/sync-config.json"

# 日志目录
LOG_DIR="${SCRIPT_DIR}/logs"

# ============== 函数定义 ==============

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [ERROR] $1" >&2
}

load_env() {
    if [ -f "$ENV_FILE" ]; then
        log "加载环境变量: $ENV_FILE"
        
        # 读取 .env 文件并导出环境变量
        while IFS= read -r line || [ -n "$line" ]; do
            # 跳过空行和注释
            [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
            
            # 解析 KEY=VALUE 格式
            if [[ "$line" =~ ^[A-Za-z_][A-Za-z0-9_]*= ]]; then
                # 移除行尾注释
                value="${line#*=}"
                value="${value%%#*}"
                
                # 导出环境变量（去除前后空格）
                key="${line%%=*}"
                export "$key=$(echo "$value" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')"
            fi
        done < "$ENV_FILE"
        
        log "环境变量加载完成"
    else
        log "未找到 .env 文件，使用默认环境变量"
    fi
}

# 从 JSON 配置文件获取 db_base_path
get_db_base_path() {
    local config_file="$1"
    local default_path="/opt/1panel/db"
    
    if [ -f "$config_file" ]; then
        # 使用 Python 解析 JSON（更可靠）
        local db_path=$("$PYTHON" -c "
import json
import sys
try:
    with open('$config_file', 'r', encoding='utf-8') as f:
        config = json.load(f)
    print(config.get('db_base_path', '$default_path'))
except:
    print('$default_path')
" 2>/dev/null)
        
        if [ -n "$db_path" ]; then
            echo "$db_path"
            return
        fi
    fi
    
    echo "$default_path"
}

check_python() {
    if ! command -v "$PYTHON" &> /dev/null; then
        error "Python 未找到: $PYTHON"
        exit 1
    fi
}

check_git() {
    if ! command -v git &> /dev/null; then
        error "Git 未安装，请先安装 Git"
        exit 1
    fi
    log "Git 检查通过: $(git --version)"
}

check_1panel() {
    local db_path="$1"
    
    if [ ! -d "$db_path" ]; then
        error "数据库目录不存在: $db_path"
        error "请检查配置文件中的 db_base_path 设置"
        exit 1
    fi
    
    # 检查是否存在 .db 文件
    if ! ls "$db_path"/*.db 1> /dev/null 2>&1; then
        error "数据库目录中未找到 .db 文件: $db_path"
        exit 1
    fi
    
    local db_count=$(ls "$db_path"/*.db 2>/dev/null | wc -l)
    log "数据库目录检查通过: $db_path (发现 $db_count 个数据库文件)"
}

update_self() {
    log "检查脚本更新..."
    
    cd "$SCRIPT_DIR"
    
    # 检查是否为 git 仓库
    if [ -d ".git" ]; then
        # 获取当前分支
        BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "main")
        
        # 拉取更新
        if git fetch origin "$BRANCH" 2>/dev/null; then
            LOCAL=$(git rev-parse HEAD)
            REMOTE=$(git rev-parse "origin/$BRANCH")
            
            if [ "$LOCAL" != "$REMOTE" ]; then
                log "发现新版本，正在更新..."
                git reset --hard "origin/$BRANCH" 2>/dev/null
                log "脚本已更新到最新版本"
            else
                log "脚本已是最新版本"
            fi
        fi
    fi
}

run_sync() {
    local config_file="$1"
    shift
    local args=()
    
    # 添加配置文件参数
    if [ -n "$config_file" ] && [ -f "$config_file" ]; then
        args+=("--config" "$config_file")
    fi
    
    # 处理命令行参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            -c|--config)
                args+=("--config" "$2")
                shift 2
                ;;
            --db-base)
                args+=("--db-base" "$2")
                shift 2
                ;;
            --repo)
                args+=("--repo" "$2")
                shift 2
                ;;
            -v|--verbose)
                args+=("--verbose")
                shift
                ;;
            *)
                args+=("$1")
                shift
                ;;
        esac
    done
    
    log "开始执行同步..."
    
    cd "$SCRIPT_DIR"
    "$PYTHON" -m panel_hub "${args[@]}"
    
    local exit_code=$?
    if [ $exit_code -eq 0 ]; then
        log "同步完成"
    else
        error "同步失败，退出码: $exit_code"
        exit $exit_code
    fi
}

# ============== 主程序 ==============

main() {
    log "========== 1Panel Hub 同步任务开始 =========="
    
    # 确定配置文件路径
    local config_file="$DEFAULT_CONFIG"
    
    # 解析命令行参数获取配置文件
    while [[ $# -gt 0 ]]; do
        case $1 in
            -c|--config)
                config_file="$2"
                shift 2
                ;;
            *)
                shift
                ;;
        esac
    done
    
    # 加载环境变量
    load_env
    
    # 从配置文件获取数据库路径
    local db_base_path=$(get_db_base_path "$config_file")
    log "数据库路径: $db_base_path (来自配置文件：$config_file)"
    
    # 导出环境变量供 Python 使用
    export DB_BASE_PATH="$db_base_path"
    
    # 确保日志目录存在
    mkdir -p "$LOG_DIR"
    
    # 环境检查
    check_python
    check_git
    check_1panel "$db_base_path"
    
    # 更新脚本自身
    update_self
    
    # 执行同步
    run_sync "$config_file" "$@"
    
    log "========== 1Panel Hub 同步任务结束 =========="
}

# 执行主程序
main "$@"
