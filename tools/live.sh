#!/bin/bash
# Shows changes of an app at once while it runs: tools/live.sh ../my-app. On Windows call the same program: python tools/live.py ..\my-app
exec python3 "$(dirname "$0")/live.py" "$@"
