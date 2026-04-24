@echo off
REM Run this to set all project-local env vars in Windows CMD:
REM   scripts\activate_env.bat

SET REPO_ROOT=%~dp0..

CALL "%REPO_ROOT%\.venv\Scripts\activate.bat"

SET TMPDIR=%REPO_ROOT%\tmp
SET TEMP=%REPO_ROOT%\tmp
SET TMP=%REPO_ROOT%\tmp

SET PIP_CACHE_DIR=%REPO_ROOT%\.pip_cache
SET MPLCONFIGDIR=%REPO_ROOT%\.mpl_config
SET RUFF_CACHE_DIR=%REPO_ROOT%\.ruff_cache
SET MYPY_CACHE_DIR=%REPO_ROOT%\.mypy_cache
SET PYTEST_CACHE_DIR=%REPO_ROOT%\.pytest_cache

mkdir "%REPO_ROOT%\tmp" 2>nul
mkdir "%REPO_ROOT%\.pip_cache" 2>nul
mkdir "%REPO_ROOT%\.mpl_config" 2>nul
mkdir "%REPO_ROOT%\.ruff_cache" 2>nul
mkdir "%REPO_ROOT%\.mypy_cache" 2>nul
mkdir "%REPO_ROOT%\.pytest_cache" 2>nul

echo Project env activated.
python --version
echo All caches/temp dirs rooted at: %REPO_ROOT%
