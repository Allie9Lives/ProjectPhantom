#!/bin/zsh
cd -- "${0:A:h}"
export PHANTOM_OPEN_BROWSER=1
python3 server.py
if [ $? -ne 0 ]; then
  echo 'Could not start. Check that Python 3 is installed and port 3000 is free.'
  echo 'Press Enter to close.'
  read
fi
