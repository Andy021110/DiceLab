#!/bin/zsh
cd -- "${0:A:h}" || exit 1
if ! command -v python3 >/dev/null; then
  print '未找到 Python 3。请先安装 macOS 的 Python 3.9 或更高版本，再重新打开。'
  read -r '?按回车关闭'
  exit 1
fi
if ! python3 -B league.py wizard "$@"; then
  read -r '?按回车关闭'
  exit 1
fi
