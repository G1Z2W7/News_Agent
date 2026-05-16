param(
    [string]$PythonExe = ".\\.venv\\Scripts\\python.exe"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found: $PythonExe"
}

$compileTargets = @(
    "utils/config_utils.py",
    "config/db_conf.py",
    "agent/llm/real_provider.py",
    "agent/llm/mock_provider.py",
    "agent/runtime/complex_task_router.py",
    "agent/runtime/task_planner.py",
    "agent/runtime/worker_dispatcher.py",
    "agent/runtime/supervisor_runtime.py",
    "tests/test_agent_runtime_components.py",
    "scripts/agent_step16_parallel_smoke.py"
)

Write-Host "[1/3] py_compile"
& $PythonExe -m py_compile @compileTargets

Write-Host "[2/3] unittest"
& $PythonExe -m unittest discover -s tests -v

Write-Host "[3/3] parallel smoke"
& $PythonExe scripts/agent_step16_parallel_smoke.py

Write-Host "All agent checks passed."
