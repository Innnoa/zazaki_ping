#!/usr/bin/env bash
set -euo pipefail

VENV_DIR="${HOME}/.local/venvs/zazaki_ping"
BIN_DIR="${HOME}/.local/bin"
COMMAND_NAME="zazaki_ping"

echo "==> checking system packages ..."
if ! python3 -c "import setuptools" 2>/dev/null; then
    echo "[!] setuptools not found, install it first:"
    echo "    sudo pacman -S python-setuptools"
    exit 1
fi

echo "==> creating virtual environment ..."
python3 -m venv "${VENV_DIR}" --system-site-packages

echo "==> installing zazaki_ping (editable) ..."
"${VENV_DIR}/bin/pip" install -e "$(dirname "$(realpath "$0")")" --no-build-isolation -q

echo "==> linking global command ..."
mkdir -p "${BIN_DIR}"
ln -sf "${VENV_DIR}/bin/${COMMAND_NAME}" "${BIN_DIR}/${COMMAND_NAME}"

if [[ ":$PATH:" != *":${BIN_DIR}:"* ]]; then
    echo "==> ${BIN_DIR} is not in your PATH."
    echo "    add this line to your shell profile (~/.bashrc or ~/.zshrc):"
    echo "    export PATH=\"${BIN_DIR}:\$PATH\""
fi

echo "==> done! try:"
echo "    ${COMMAND_NAME} --help"
echo "    ${COMMAND_NAME} https://example.com"
