@echo off
REM webtests_runner.bat - Local page-speed tests via sitespeed.io + Lighthouse
REM MODE=run executes a labelled test run; MODE=compare diffs two result folders.
setlocal

REM ==============================================================================
REM CONFIGURATION
REM ==============================================================================

if not defined PYTHON_PATH set "PYTHON_PATH=python"
set "PROJECT_ROOT=%~dp0\..\.."
set "PYTHONPATH=%PROJECT_ROOT%;%PYTHONPATH%"

REM run | compare
set "MODE=run"

REM --- run mode ---
set "BASE_URL=http://devansible.wit:3000"
REM URL list: one entry per echo line below. Relative entries are appended
REM to BASE_URL, absolute http(s) URLs are used as-is, '#' starts a comment.
REM Escape '&' as '^&' inside echo lines. To use an existing file instead,
REM set URLS to its path and remove the echo lines.
set "URLS="
set "URLS_AUTO="
if not "%URLS%"=="" goto :urls_ready
set "URLS=%TEMP%\webtests_urls_%RANDOM%%RANDOM%.txt"
set "URLS_AUTO=1"
> "%URLS%" echo /
>> "%URLS%" echo /blog
>> "%URLS%" echo /blog/trurl/test-vhost-provisioning
>> "%URLS%" echo /faq
>> "%URLS%" echo /team/crew
>> "%URLS%" echo /team/manfred
>> "%URLS%" echo /team/workflows
>> "%URLS%" echo /karriere
>> "%URLS%" echo /karriere/dokumentations-agent-praktikum
>> "%URLS%" echo /contact
>> "%URLS%" echo /contact/privacy
>> "%URLS%" echo /admin
>> "%URLS%" echo /styleguide
:urls_ready
set "LABEL="
set "RUNS=5"
set "LIGHTHOUSE_RUNS="
set "PROFILE=cable"
set "ENGINE=throttle"
set "RESULTS_DIR=perf-results"
set "BROWSER=chrome"
set "CHROME_FLAGS=--headless=new"
set "SKIP_SITESPEED="
set "SKIP_LIGHTHOUSE="

REM --- compare mode ---
set "DIR_A="
set "DIR_B="

REM ==============================================================================
REM PROCESSING
REM ==============================================================================

pushd "%PROJECT_ROOT%"

REM labels instead of if/else blocks: %ARGS% must expand per line, not at
REM parse time of a parenthesized block
if /i "%MODE%"=="compare" goto :do_compare

if "%URLS%"=="" (
    echo Error: URL list is empty.
    popd
    exit /b 1
)
set "ARGS=--urls "%URLS%" --base-url "%BASE_URL%" --results-dir "%RESULTS_DIR%" --runs "%RUNS%" --profile "%PROFILE%" --engine "%ENGINE%" --browser "%BROWSER%" --chrome-flags="%CHROME_FLAGS%""
if not "%LABEL%"=="" set "ARGS=%ARGS% --label "%LABEL%""
if not "%LIGHTHOUSE_RUNS%"=="" set "ARGS=%ARGS% --lighthouse-runs "%LIGHTHOUSE_RUNS%""
if "%SKIP_SITESPEED%"=="1" set "ARGS=%ARGS% --skip-sitespeed"
if "%SKIP_LIGHTHOUSE%"=="1" set "ARGS=%ARGS% --skip-lighthouse"
%PYTHON_PATH% -m wit_pytools.webtests run %ARGS%
set "RC=%ERRORLEVEL%"
goto :finished

:do_compare
if "%DIR_A%"=="" (
    echo Error: set DIR_A in the configuration section.
    popd
    exit /b 1
)
if "%DIR_B%"=="" (
    echo Error: set DIR_B in the configuration section.
    popd
    exit /b 1
)
%PYTHON_PATH% -m wit_pytools.webtests compare "%DIR_A%" "%DIR_B%"
set "RC=%ERRORLEVEL%"

:finished
popd

if defined URLS_AUTO if exist "%URLS%" del "%URLS%"
if not "%RC%"=="0" echo webtests failed with exit code %RC%.
PAUSE
exit /b %RC%