#!/bin/sh
# Optional local launcher. It never registers a global MCP server.
set -eu
umask 077
CDPATH=
base=$(cd "$(dirname "$0")" && pwd -P)
PATH="${PATH}:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.npm-global/bin"
export PATH
kit="$base/agent-room.pyz"
room="$base/work.json"
py=
for binary in python3 python3.14 python3.13 python3.12 python3.11; do
    if command -v "$binary" >/dev/null 2>&1 && "$binary" -I -B -c 'import sys; sys.exit(sys.version_info < (3,11))' 2>/dev/null; then
        py=$(command -v "$binary")
        break
    fi
done
if [ -z "$py" ] || [ ! -f "$kit" ]; then
    echo '需要 Python 3.11 或更高版本，并把 agent-room.pyz 与本文件放在一起。'
    exit 1
fi
while :; do
    printf '\n%s\n' 'Agent Room · 本机试用'
    printf '%s\n' '1  离线演示双人交接，不用账号，不保留演示数据' \
       '2  以 lin 进入 Codex' '3  以 qiao 进入 Claude Code' \
       '4  以 qiao 进入 Codex' '5  以 lin 进入 Claude Code' \
       '6  查看这份工作间的进度' '0  退出'
    printf '%s\n' '进入客户端会用它原有的账号、权限与计费方式，本脚本不自动发送提示。'
    printf '请选择一个数字 > '
    IFS= read -r choice || exit 0
    case "$choice" in
        0) exit 0 ;;
        1) "$py" -I -B "$kit" demo; continue ;;
        2) actor=lin; client=codex ;;
        3) actor=qiao; client=claude ;;
        4) actor=qiao; client=codex ;;
        5) actor=lin; client=claude ;;
        6) if [ -f "$room" ]; then "$py" -I -B "$kit" status "$room"
           else echo '尚未建立。首次进入客户端时创建合成示例。'; fi
           continue ;;
        *) echo '请输入 0 到 6。'; continue ;;
    esac
    if ! command -v "$client" >/dev/null 2>&1; then
        echo "没有在当前终端找到 $client。可换另一个客户端。"
        continue
    fi
    if [ ! -f "$room" ]; then "$py" -I -B "$kit" new "$room" >/dev/null; fi
    echo "本次身份 $actor。只连接此目录的 work.json。"
    echo '进入后可以说 “用 room_status 看我能接哪件事，读出这件的材料，先把你的判断告诉我。”'
    mkdir -p "$base/desk-$actor"
    cd "$base/desk-$actor"
    "$py" -I -B "$kit" enter "$room" "$client" --as "$actor" || echo '客户端已退出，请核对本机登录和项目设置。'
    cd "$base"
done
