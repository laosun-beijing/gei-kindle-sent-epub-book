#!/bin/bash
# Kindle Send — EPUB to Kindle
# 双击启动，浏览器自动打开

cd "$(dirname "$0")" || exit 1

echo ""
echo "  📚 Kindle Send 启动中..."
echo ""

python3 kindle_send.py

# 如果 Python 异常退出，按任意键关闭窗口
if [ $? -ne 0 ]; then
    echo ""
    echo "  ❌ 启动失败，按回车关闭"
    read
fi
