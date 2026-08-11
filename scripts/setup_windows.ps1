$ErrorActionPreference = "Stop"

Write-Host "Setting up AI Investment Agents..."

function Test-PythonLauncher {
    param(
        [string]$Command,
        [string[]]$PrefixArgs
    )

    if (-not (Get-Command $Command -ErrorAction SilentlyContinue)) {
        return $false
    }

    try {
        & $Command @PrefixArgs -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    }
    catch {
        return $false
    }
}

$launcher = $null
$launcherArgs = @()

# Prefer the Windows Python Launcher because the `python` command can be a
# Microsoft Store/App Execution Alias even when no usable interpreter exists.
if (Test-PythonLauncher -Command "py" -PrefixArgs @("-3")) {
    $launcher = "py"
    $launcherArgs = @("-3")
}
elseif (Test-PythonLauncher -Command "python" -PrefixArgs @()) {
    $launcher = "python"
}

if (-not $launcher) {
    throw "A usable Python 3.11+ interpreter was not found. Install Python 3.11 or newer with the Python Launcher enabled, then rerun this script."
}

Write-Host "Using Python launcher: $launcher $($launcherArgs -join ' ')"

$venvPython = Join-Path $PWD ".venv\Scripts\python.exe"

# Remove a partial/broken virtual environment left by a failed prior setup.
if ((Test-Path ".venv") -and (-not (Test-Path $venvPython))) {
    Write-Host "Removing incomplete .venv from a previous failed setup..."
    Remove-Item -Recurse -Force ".venv"
}

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment..."
    & $launcher @launcherArgs -m venv .venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $venvPython)) {
        throw "Python failed to create .venv. Verify that the Python venv module is installed and try again."
    }
}

Write-Host "Upgrading pip..."
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed with exit code $LASTEXITCODE" }

Write-Host "Installing project dependencies..."
& $venvPython -m pip install -e ".[dev]"
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed with exit code $LASTEXITCODE" }

if (-not (Test-Path ".env.local")) {
    Copy-Item ".env.example" ".env.local"
    Write-Host "Created .env.local. Add your OPENAI_API_KEY there locally; do not paste it into chat or commit it."
}

Write-Host "Running deterministic test suite..."
& $venvPython -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed with exit code $LASTEXITCODE" }

Write-Host ""
Write-Host "Setup complete. Start the dashboard with:"
Write-Host ".venv\Scripts\python.exe main.py serve"
