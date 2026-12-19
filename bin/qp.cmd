@echo off
rem qp launcher (source checkout) - runs bin\qp.pyz when built, else python -m qp.
setlocal
set "QP_LAUNCHER=%~f0"
set "HERE=%~dp0"
if exist "%HERE%qp.pyz" goto :pyz
set "PYTHONPATH=%HERE%..;%PYTHONPATH%"
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 goto :mod_py3
python -m qp %*
exit /b %errorlevel%
:mod_py3
py -3 -m qp %*
exit /b %errorlevel%
:pyz
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 goto :pyz_py3
python "%HERE%qp.pyz" %*
exit /b %errorlevel%
:pyz_py3
py -3 "%HERE%qp.pyz" %*
exit /b %errorlevel%
