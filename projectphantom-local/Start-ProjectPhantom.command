#!/bin/zsh
cd -- "${0:A:h}" || exit 1

site_url="http://127.0.0.1:${PORT:-3000}/"

open_running_homepage() {
  local homepage
  homepage="$(curl --noproxy '*' --fail --silent --max-time 3 "$site_url")" || return 1
  [[ "$homepage" == *'class="home-hero"'* && "$homepage" == *'Phantom Transfer'* ]] || return 1
  open "$site_url"
}

if open_running_homepage; then
  exit 0
fi

export PHANTOM_OPEN_BROWSER=1
runtime="python3"
for candidate in "../.venv/bin/python" python3 "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"; do
  if "$candidate" -c 'import pypdf, reportlab, PIL' 2>/dev/null; then
    runtime="$candidate"
    break
  fi
done

if ! "$runtime" server.py && ! open_running_homepage; then
  echo "Could not start ProjectPhantom. Check that port ${PORT:-3000} is free and install dependencies with python3 -m pip install -r requirements.txt."
  echo 'Press Enter to close.'
  read -r
fi
