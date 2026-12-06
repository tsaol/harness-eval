#!/bin/bash
# Build one x86_64 toolchain in /opt/hl (host: tb2/toolchain), mounted read-only into every task container.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive; apt-get update -qq && apt-get install -y -qq curl ca-certificates xz-utils git python3 make g++ >/dev/null
cd /opt/hl
A=$(uname -m); case $A in x86_64) NA=x64;; aarch64) NA=arm64;; *) echo "unsupported arch $A"; exit 1;; esac
curl -sL https://nodejs.org/dist/v22.23.3/node-v22.23.3-linux-$NA.tar.xz | tar xJ && mv node-v22.23.3-linux-$NA node
export PATH=/opt/hl/node/bin:$PATH
npm install --silent --prefix /opt/hl/pi @earendil-works/pi-coding-agent@1.8.0
npm install --silent --prefix /opt/hl/dsh @deepseek-ai/dsh@0.2.2-rc.5
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/opt/hl/uvbin UV_NO_MODIFY_PATH=1 sh >/dev/null
export UV_PYTHON_INSTALL_DIR=/opt/hl/uvpy
/opt/hl/uvbin/uv venv -q --python 3.12 /opt/hl/da
/opt/hl/uvbin/uv pip install -q --python /opt/hl/da/bin/python deepagents==0.7.44 langchain-aws==1.10.0 boto3
/opt/hl/pi/node_modules/.bin/pi --version; /opt/hl/dsh/node_modules/.bin/dsh --version || true; /opt/hl/da/bin/python -c "import deepagents,langchain_aws;print('deepagents ok')"
echo BUILD_DONE
