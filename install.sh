#!/usr/bin/env bash
# Installs hints for your user account: a private Python environment in this folder, and a
# `hints` command in ~/.local/bin that runs the code in this folder. Rerun it after moving the folder.
#
#   ./install.sh          then open a new terminal and run:  hints
set -euo pipefail

cd "$(dirname "$0")"
PROJECT="$(pwd)"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python is not installed. Get Python 3.12 or newer from https://www.python.org/downloads/ and run this again."
    exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
    echo "hints needs Python 3.12 or newer. You have $(python3 -V). Get a newer one from https://www.python.org/downloads/."
    exit 1
fi

echo "Creating the environment in $PROJECT/.venv ..."
python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/hints" <<LAUNCHER
#!/usr/bin/env bash
exec "$PROJECT/.venv/bin/python" "$PROJECT/hints.py" "\$@"
LAUNCHER
chmod +x "$HOME/.local/bin/hints"

echo
echo "hints is installed. Open a NEW terminal and run:  hints"
echo "The first time, it asks for your music folder and your free Last.fm key."
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "If 'hints' is not found, add this line to ~/.bashrc (or ~/.zshrc) and open a new terminal:"
       echo '  export PATH="$HOME/.local/bin:$PATH"' ;;
esac
