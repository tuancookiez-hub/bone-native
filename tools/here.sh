# What tools/android.sh and tools/libs.sh need to know about this computer. They read it with `.` when they are in the framework's folder.
# On Windows they run in Git's own bash, without WSL. Google's programs, Java and Blood are Windows programs there, which read C:/folder and not /c/folder.
here() { pwd -W 2>/dev/null || pwd; }
end=   # what the names of programs end in
if [[ "$(uname -s)" == MINGW* || "$(uname -s)" == MSYS* ]]; then
  end=.exe
  # Otherwise bash rewrites whatever looks like a path, also within `--pg-conf` and the like.
  export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'
  for one in ANDROID_HOME ANDROID_NDK_HOME JAVA_HOME BONE_STORE BLOOD_CC; do
    if [ -n "${!one:-}" ]; then export "$one=$(cygpath -m "${!one}")"; fi
  done
fi
# Windows has a python3 that only opens its shop, so ask whether it works. tools/bone.py says which one it runs with.
if [ -z "${BONE_PYTHON:-}" ]; then
  for one in python3 python; do
    if "$one" -c "import sys; sys.exit(sys.version_info < (3, 9))" 2>/dev/null; then BONE_PYTHON=$one; break; fi
  done
fi
if [ -z "${BONE_PYTHON:-}" ]; then echo "This needs Python 3.9 or later" >&2; exit 1; fi
export BONE_PYTHON
if [ -n "$end" ]; then
  # Python ends its lines there with one sign more, which would stick to the last word. `command`, or a python3 would call this function again.
  python3() { command "$BONE_PYTHON" "$@" | tr -d '\r'; }
else
  python3() { command "$BONE_PYTHON" "$@"; }
fi
# The newest of a kind of folder, or a sentence about what is missing. $1 where, $2 the beginning of its name, $3 what it is.
newest() {
  local found
  # With a number, as in tools/doctor.py: one that is not out yet has a word there, and `sort` would put it last.
  found=$(ls -d "$1/$2"[0-9]* 2>/dev/null | sort -V | tail -1 || true)
  if [ -z "$found" ]; then echo "The Android SDK in $1 has no $3. \`bone doctor\` says how to get it." >&2; return 1; fi
  echo "$found"
}
if [ ! -d "${ANDROID_HOME:-}" ]; then echo "ANDROID_HOME does not name the folder of the Android SDK. \`bone build android\` looks for it by itself, and \`bone doctor\` says what is missing." >&2; exit 1; fi
tools=$(newest "$ANDROID_HOME/build-tools" "" "build tools")
platform=$(newest "$ANDROID_HOME/platforms" android- "platform")
java=java; if [ -n "${JAVA_HOME:-}" ]; then java="$JAVA_HOME/bin/java"; fi
