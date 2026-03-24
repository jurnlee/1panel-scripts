#!/bin/bash

# Docker镜像拉取、重新标记并推送脚本
# 功能：拉取镜像，移除指定前缀，打上新标签并推送
#
# 环境变量配置（可通过 .env 文件设置）：
#   TARGET_REGISTRY - 目标镜像仓库地址
#   DOCKER_PREFIXES_TO_REMOVE - 要移除的前缀列表（冒号分隔）

# 从环境变量获取目标仓库（支持 .env 文件配置）
TARGET_REGISTRY="${TARGET_REGISTRY:-registry.cn-hangzhou.aliyuncs.com/your-mirrors/}"

# 从环境变量解析要移除的前缀列表
# 支持冒号分隔的字符串，如: "prefix1/:prefix2/:prefix3/"
if [ -n "$DOCKER_PREFIXES_TO_REMOVE" ]; then
    # 将冒号分隔的字符串转换为数组
    IFS=':' read -ra PREFIXES_TO_REMOVE <<< "$DOCKER_PREFIXES_TO_REMOVE"
else
    # 默认前缀列表
    PREFIXES_TO_REMOVE=(
        "docker.xuyan.run/"
        "dockerhub.azk8s.cn/"
        "registry.docker-cn.com/"
        "docker.mirrors.ustc.edu.cn/"
    )
fi

# 获取镜像名称
get_image_name() {
    if [ -n "$1" ]; then
        IMAGE="$1"
    else
        echo "=========================================="
        echo "Docker镜像拉取与推送工具"
        echo "=========================================="
        read -p "请输入镜像名称: " IMAGE
        if [ -z "$IMAGE" ]; then
            echo "错误：镜像名称不能为空"
            exit 1
        fi
    fi
}

# 移除镜像名称中的指定前缀
# 返回处理后的名称，REMOVED_PREFIX变量存储被移除的前缀信息
REMOVED_PREFIX=""
remove_prefix() {
    local image="$1"
    local result="$image"
    REMOVED_PREFIX=""
    
    for prefix in "${PREFIXES_TO_REMOVE[@]}"; do
        # 检查镜像名称是否以该前缀开头
        if [[ "$result" == "$prefix"* ]]; then
            result="${result#$prefix}"
            REMOVED_PREFIX="$prefix"
            break
        fi
    done
    
    echo "$result"
}

# 解析镜像名称，提取仓库/镜像名和标签
parse_image() {
    local image="$1"
    local name="$image"
    local tag="latest"
    
    # 检查是否包含标签（以:分隔，但注意区分端口）
    if [[ "$image" == *"/"*":"* ]] || [[ "$image" != *"/"* && "$image" == *":"* ]]; then
        # 提取标签部分（最后一个:之后的内容）
        tag="${image##*:}"
        name="${image%:*}"
    elif [[ "$image" != *":"* ]]; then
        # 没有标签，使用默认latest
        tag="latest"
        name="$image"
    fi
    
    # 移除可能的前缀
    name=$(remove_prefix "$name")
    
    # 将中间的 / 替换为 -
    name="${name//\//-}"
    
    echo "$name:$tag"
}

# 主流程
main() {
    get_image_name "$1"
    
    echo ""
    echo "=========================================="
    echo "步骤1: 拉取镜像"
    echo "=========================================="
    echo "原始镜像: $IMAGE"
    echo ""
    
    # 拉取镜像
    if docker pull "$IMAGE"; then
        echo ""
        echo "✓ 镜像拉取成功"
    else
        echo ""
        echo "✗ 镜像拉取失败，请检查镜像名称是否正确"
        exit 1
    fi
    
    echo ""
    echo "=========================================="
    echo "步骤2: 解析镜像名称"
    echo "=========================================="
    
    # 解析并处理镜像名称
    PARSED_IMAGE=$(parse_image "$IMAGE")
    
    # 显示移除的前缀（如果有）
    if [ -n "$REMOVED_PREFIX" ]; then
        echo "已移除前缀: $REMOVED_PREFIX"
    fi
    
    # 构建新标签
    NEW_TAG="${TARGET_REGISTRY}}${PARSED_IMAGE}"
  
    
    # 让用户确认
    echo "=========================================="
    echo "步骤3: 确认操作"
    echo "=========================================="
    echo "即将执行以下操作："
    echo "  docker tag $IMAGE $NEW_TAG"
    echo "  docker push $NEW_TAG"
    echo ""
    read -p "确认继续？(y/n): " CONFIRM
    
    if [[ "$CONFIRM" != "y" && "$CONFIRM" != "Y" ]]; then
        echo "操作已取消"
        exit 0
    fi
    
    echo ""
    echo "=========================================="
    echo "步骤4: 打标签"
    echo "=========================================="
    
    if docker tag "$IMAGE" "$NEW_TAG"; then
        echo "✓ 标签创建成功"
    else
        echo "✗ 标签创建失败"
        exit 1
    fi
    
    echo ""
    echo "=========================================="
    echo "步骤5: 推送镜像"
    echo "=========================================="
    
    if docker push "$NEW_TAG"; then
        echo ""
        echo "=========================================="
        echo "✓ 操作完成！"
        echo "=========================================="
        echo "原镜像: $IMAGE"
        echo "新镜像: $NEW_TAG"
        echo ""
    else
        echo ""
        echo "✗ 推送失败，请检查网络连接和登录状态"
        echo "提示：可能需要先执行 docker login"
        exit 1
    fi
}

# 执行主函数
main "$@"
