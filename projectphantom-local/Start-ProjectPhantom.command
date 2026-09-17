#!/bin/zsh
cd -- "${0:A:h}"
export PHANTOM_OPEN_BROWSER=1
runtime="python3"
if ! "$runtime" -c 'import pypdf, reportlab, PIL' 2>/dev/null; then
  bundled="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
  if [ -x "$bundled" ]; then runtime="$bundled"; fi
fi
"$runtime" server.py
if [ $? -ne 0 ]; then
  echo 'Could not start. Install dependencies with python3 -m pip install -r requirements.txt and check that port 3000 is free.'
  echo 'Press Enter to close.'
  read
fi
