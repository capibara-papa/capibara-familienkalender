#!/bin/sh
i=0
while [ "$i" -lt 60 ]; do
  /home/BENUTZER/familie/venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/login', timeout=2)" && exit 0
  i=$((i+1))
  sleep 2
done
exit 0
