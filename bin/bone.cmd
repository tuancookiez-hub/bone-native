@rem The command bone on Windows: put this folder on your PATH. The first Python is the one that tools/setup.ps1 puts beside Bone Native.
@setlocal
@set "BONE_OWN=%~dp0..\..\python-3.14.11\python.exe"
@if not exist "%BONE_OWN%" set "BONE_OWN=python"
@"%BONE_OWN%" "%~dp0..\tools\bone.py" %*
