#!/bin/zsh -f
# Finder entry. No user project is modified. Use --headless for automated checks.
emulate -L zsh
set -eu
umask 077
here="${0:A:h}"
cd "$here"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
runtime="$HOME/Library/Application Support/DiceLab/mcp-1.30"
interpreter="${DICELAB_MCP_PYTHON:-$runtime/bin/python}"
function dicelab_setup_stop {
    print -u2 -- "$1"
    print -u2 '你仍可打开主目录中的 DiceLab.html，直接在离线牌桌学习和试赛。'
    exit 1
}
[[ "$(uname -s)" == Darwin ]] || dicelab_setup_stop '外部策略需要这套 macOS 本机裁判。'
[[ -w "$here/projects" ]] || dicelab_setup_stop '请先完整解压 DiceLab 文件夹，放在你能写入的位置，再双击一次。'
[[ -r "../DiceLab-Challenge/models/full-17.npz" && -r "../DiceLab-Adaptive-v1/bridge.py" ]] ||
    dicelab_setup_stop '裁判或陪练缺失，请重新解压完整实验包，保持 research 中的文件夹并列。'
print 'DiceLab   ·   1 / 3   检查本机环境'
if ! [[ -x "$interpreter" ]] || ! "$interpreter" -EsB -c 'import mcp,numpy,importlib.metadata as m; assert m.version("mcp")=="1.30.0" and numpy.__version__=="2.5.5"' 2>/dev/null; then
    [[ -z "${DICELAB_MCP_PYTHON:-}" ]] || dicelab_setup_stop '指定的独立 Python 环境缺少所需的 mcp 或 numpy。'
    print '首次准备会下载 Python 依赖，单独保存在你的用户目录，无须密钥。'
    mkdir -p "$runtime:h"
    if (( $+commands[uv] )); then
        if ! [[ -x "$interpreter" ]]; then
            uv venv --python 3.12 "$runtime" || dicelab_setup_stop '无法创建 Python 3.12 环境，请检查网络或安装 Python 3.12 后再试。'
        fi
        uv pip install --python "$interpreter" --default-index https://pypi.org/simple -r mcp-requirements.txt ||
            dicelab_setup_stop '依赖下载未完成，请检查网络后重试；已完成的实验不会受影响。'
    elif (( $+commands[python3.12] )); then
        [[ -x "$interpreter" ]] || python3.12 -m venv "$runtime" || dicelab_setup_stop '无法创建独立环境，请检查用户目录权限。'
        "$interpreter" -EsB -m pip install --index-url https://pypi.org/simple -r mcp-requirements.txt ||
            dicelab_setup_stop '依赖下载未完成，请检查网络后重试。'
    else
        dicelab_setup_stop '请先通过 https://www.python.org/downloads/macos/ 安装 Python 3.12，然后重新双击。已安装 uv 也可自动准备。'
    fi
fi
print 'DiceLab   ·   2 / 3   连接八个工具，在临时项目试赛 100 局'
guide="${DICELAB_CHECK_PAGE:-$runtime:h/连接 AI.html}"
"$interpreter" -EsB check_mcp.py --guide "$guide" ||
    dicelab_setup_stop '自检未通过。请确认整包文件未移动、裁判可用、目录允许写入，并查看上方具体原因。'
print 'DiceLab   ·   3 / 3   可用。自检未消耗你的项目额度，也未调用外部模型。'
print -r -- "接入指南    $guide"
[[ "${1:-}" == --headless ]] || /usr/bin/open "$guide"

