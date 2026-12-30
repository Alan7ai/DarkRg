@echo off
setlocal
for %%N in (node.exe) do set "dnd3744Node=%%~$PATH:N"
if not exist "%dnd3744Node%" set "dnd3744Node=node"
if "%~1"=="" goto play
if /I "%~1"=="--run" goto play
"%dnd3744Node%" "%~dp0..\framework\launch\Start-Floor3744.cjs" %*
exit /b %errorlevel%
:play
pushd "%~dp0" || exit /b 1
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $child=Start-Process -FilePath $env:dnd3744Node -Verb RunAs -WorkingDirectory (Get-Location).Path -ArgumentList '..\framework\launch\Start-Floor3744.cjs --run' -Wait -PassThru; exit $child.ExitCode"
set "dndCandidateResult=%ERRORLEVEL%"
popd
if not "%dndCandidateResult%"=="0" pause
exit /b %dndCandidateResult%

