#!/bin/zsh -f
# No banner or installation traffic on the MCP stdio transport.
emulate -L zsh
set -eu
here="${0:A:h}"
runtime="${HOME}/Library/Application Support/DiceLab/mcp-1.30"
interpreter="${DICELAB_MCP_PYTHON:-$runtime/bin/python}"
[[ -x "$interpreter" ]] || { print -u2 '请先双击同目录里的「检查 AI 接入.command」完成环境检查。'; exit 2; }
if [[ "${1:-}" == --python ]]; then
    print -r -- "$interpreter"
    exit 0
fi
exec "$interpreter" -EsB "$here/mcp_service.py" "$@"

