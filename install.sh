#!/usr/bin/env bash
# Install vmlab for the current user (or into --prefix / --destdir).
#
#   ./install.sh                    install into ~/.local (bin + share/vmlab)
#   ./install.sh --prefix DIR       install into DIR/bin and DIR/share/vmlab
#   ./install.sh --destdir DIR      stage under DIR (for packaging)
#   ./install.sh --skill [DIR]      also install skills/vm-test into DIR (default ~/.claude/skills)
#   ./install.sh --uninstall        remove installed files (keeps config, keys and VM disks)
#   ./install.sh --dry-run          print actions without changing anything
set -euo pipefail

src=$(cd "$(dirname "$0")" && pwd)
prefix="$HOME/.local"
destdir=""
install_skill=0
skill_root="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
uninstall=0
dry=0
prefix_explicit=0

usage() {
    sed -n '2,/^set -euo/{/^set -euo/d;s/^# \{0,1\}//;p}' "$0"
}

while [ $# -gt 0 ]; do
    case $1 in
        --prefix)
            [ $# -ge 2 ] || {
                echo "install.sh: --prefix needs a directory" >&2
                exit 2
            }
            prefix=$2
            prefix_explicit=1
            shift 2
            ;;
        --destdir)
            [ $# -ge 2 ] || {
                echo "install.sh: --destdir needs a directory" >&2
                exit 2
            }
            destdir=$2
            shift 2
            ;;
        --skill)
            install_skill=1
            if [ $# -ge 2 ] && [[ $2 != -* ]]; then
                skill_root=$2
                shift 2
            else
                shift
            fi
            ;;
        --uninstall)
            uninstall=1
            shift
            ;;
        --dry-run | -n)
            dry=1
            shift
            ;;
        -h | --help)
            usage
            exit 0
            ;;
        *)
            echo "install.sh: unknown option '$1' (try --help)" >&2
            exit 2
            ;;
    esac
done

bin_dir="$destdir$prefix/bin"
if [ "$prefix_explicit" -eq 0 ] && [ -n "${XDG_DATA_HOME:-}" ]; then
    data_dir="$destdir$XDG_DATA_HOME/vmlab"
else
    data_dir="$destdir$prefix/share/vmlab"
fi

run() {
    if [ "$dry" -eq 1 ]; then
        printf 'would run: %s\n' "$*"
    else
        "$@"
    fi
}

if [ "$uninstall" -eq 1 ]; then
    run rm -f "$bin_dir/vmlab"
    run rm -rf "$data_dir"
    if [ "$install_skill" -eq 1 ]; then
        run rm -rf "$destdir$skill_root/vm-test"
    fi
    echo "Removed vmlab from $bin_dir and $data_dir."
    exit 0
fi

run mkdir -p "$bin_dir" "$data_dir/drivers" "$data_dir/guest" "$data_dir/linux"
run install -m 755 "$src/vmlab" "$bin_dir/vmlab"
run install -m 644 "$src/VERSION" "$data_dir/VERSION"
for f in "$src"/drivers/*.py; do
    run install -m 644 "$f" "$data_dir/drivers/$(basename "$f")"
done
for f in "$src"/guest/*.py; do
    run install -m 644 "$f" "$data_dir/guest/$(basename "$f")"
done
for f in "$src"/linux/*.yaml; do
    run install -m 644 "$f" "$data_dir/linux/$(basename "$f")"
done

if [ "$install_skill" -eq 1 ]; then
    run mkdir -p "$destdir$skill_root/vm-test"
    run install -m 644 "$src/skills/vm-test/SKILL.md" "$destdir$skill_root/vm-test/SKILL.md"
    if [ -z "$destdir" ]; then
        accts_dir="${AGENT_ACCOUNTS_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/agent-accounts}/claude"
        if [ -d "$accts_dir" ]; then
            for acct_dir in "$accts_dir"/*/; do
                [ -d "$acct_dir" ] || continue
                run mkdir -p "${acct_dir%/}/skills/vm-test"
                run install -m 644 "$src/skills/vm-test/SKILL.md" "${acct_dir%/}/skills/vm-test/SKILL.md"
            done
        fi
    fi
fi

if [ "$dry" -eq 0 ] && [ -z "$destdir" ]; then
    case :$PATH: in
        *:"$prefix/bin":*) ;;
        *) echo "Note: $prefix/bin is not on PATH." ;;
    esac
fi

echo "Installed vmlab into $bin_dir and $data_dir."
