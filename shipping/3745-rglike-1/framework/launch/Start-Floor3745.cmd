@echo off
setlocal
for %%N in (node.exe) do set "dnd3745Node=%%~$PATH:N"
if not exist "%dnd3745Node%" exit /b 1
if /I "%~1"=="--run" goto play
if /I "%~1"=="--restore" goto repair
"%dnd3745Node%" "%~dp0Start-Floor3745.cjs" %*
exit /b %errorlevel%
:play
pushd "%~dp0" || exit /b 1
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $child=Start-Process -FilePath $env:dnd3745Node -Verb RunAs -WorkingDirectory (Get-Location).Path -ArgumentList 'Start-Floor3745.cjs --run' -Wait -PassThru; exit $child.ExitCode"
set "dnd3745Result=%ERRORLEVEL%"
popd
if not "%dnd3745Result%"=="0" pause
exit /b %dnd3745Result%
:repair
pushd "%~dp0" || exit /b 1
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $child=Start-Process -FilePath $env:dnd3745Node -Verb RunAs -WorkingDirectory (Get-Location).Path -ArgumentList 'Start-Floor3745.cjs --restore' -Wait -PassThru; exit $child.ExitCode"
set "dnd3745Result=%ERRORLEVEL%"
popd
if not "%dnd3745Result%"=="0" pause
exit /b %dnd3745Result%
