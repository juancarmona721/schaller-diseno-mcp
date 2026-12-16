# Instalador de Schaller MCP Diseno para Claude Desktop (Windows PowerShell 5.1 o superior).
# Uso desde una carpeta con el proyecto:   powershell -ExecutionPolicy Bypass -File instalar.ps1
# Uso en una linea:                         irm <url>/instalar.ps1 | iex
# Variables opcionales (entorno): SCHALLER_DIR (destino), SCHALLER_REPO (url git), SCHALLER_CLAUDE_CONFIG (json de Claude),
# SCHALLER_SIN_VERIFICAR=1 (omite la prueba final).
$ErrorActionPreference = "Stop"
# GitHub exige TLS 1.2; en Windows 10 con PowerShell 5.1 sin actualizar no siempre es el valor por defecto.
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}

function Paso($t) { Write-Host "-> $t" -ForegroundColor Yellow }
function Fallo($t) { Write-Host ""; Write-Host "ERROR: $t" -ForegroundColor Red; throw $t }

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Instalador de Schaller MCP Diseno" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$InstallDir = if ($env:SCHALLER_DIR) { $env:SCHALLER_DIR } else { Join-Path $env:USERPROFILE ".schaller-diseno" }
$Repo = if ($env:SCHALLER_REPO) { $env:SCHALLER_REPO } else { "https://github.com/juancarmona721/schaller-diseno-mcp.git" }
Paso "Carpeta de instalacion: $InstallDir"

# 1. Python 3.11 a 3.13 --------------------------------------------------------
function Buscar-Python {
    $candidatos = @(@("py", "-3.12"), @("py", "-3.11"), @("py", "-3"), @("python"))
    foreach ($c in $candidatos) {
        try {
            $exe = $c[0]; $args2 = @()
            if ($c.Count -gt 1) { $args2 = $c[1..($c.Count - 1)] }
            $v = & $exe @args2 -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
            if ($LASTEXITCODE -eq 0 -and $v) {
                $p = $v.Trim().Split(".")
                # 3.11 a 3.13: es lo probado; una version mas nueva puede no tener ruedas (wheels) de pywin32/pydantic y fallar al instalar.
                if ([int]$p[0] -eq 3 -and [int]$p[1] -ge 11 -and [int]$p[1] -le 13) { return ,@($exe) + $args2 }
            }
        } catch {}
    }
    return $null
}
$Py = Buscar-Python
if (-not $Py) {
    Paso "Python 3.11 a 3.13 no encontrado. Intentando instalar Python 3.12 con winget..."
    try {
        winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements | Out-Null
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
    } catch {}
    $Py = Buscar-Python
}
if (-not $Py) { Fallo "Falta Python 3.11, 3.12 o 3.13 (las versiones mas nuevas aun no estan probadas). Instala Python 3.12 desde python.org (marca 'Add Python to PATH') y vuelve a ejecutar este instalador." }

# 2. Obtener los archivos --------------------------------------------------------
$Origen = $env:SCHALLER_ORIGEN
if (-not $Origen -and $PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot "server.py"))) { $Origen = $PSScriptRoot }

if ($Origen) {
    Paso "Copiando desde $Origen"
    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
    if ((Resolve-Path $Origen).Path -ne (Resolve-Path $InstallDir).Path) {
        robocopy $Origen $InstallDir /E /NFL /NDL /NJH /NJS /NP `
            /XD .venv .git .claude .pytest_cache __pycache__ tests scratch_agente respaldo_antes_de_limpiar fichas perfiles cache `
            /XF *.dwg *.bak *.log *.xlsx zonas_activas.json .mcp.json | Out-Null
        if ($LASTEXITCODE -ge 8) { Fallo "No se pudieron copiar los archivos (robocopy $LASTEXITCODE)." }
    }
} elseif ((Test-Path (Join-Path $InstallDir ".git")) -and (Get-Command git -ErrorAction SilentlyContinue)) {
    Paso "Actualizando instalacion existente..."
    git -C "$InstallDir" pull
    if ($LASTEXITCODE -ne 0) { Fallo "git pull fallo. Revisa tu acceso al repositorio." }
} else {
    $listo = $false
    if ((Get-Command git -ErrorAction SilentlyContinue) -and -not (Test-Path (Join-Path $InstallDir "server.py"))) {
        Paso "Descargando el proyecto con git..."
        git clone $Repo "$InstallDir"
        $listo = ($LASTEXITCODE -eq 0)
    }
    if (-not $listo) {       # sin git (lo normal en un PC de diseno) o si git fallo: se baja el zip
        Paso "Descargando el proyecto (zip, no necesita git)..."
        $zipUrl = if ($env:SCHALLER_ZIP) { $env:SCHALLER_ZIP } else { ($Repo -replace "\.git$", "") + "/archive/refs/heads/main.zip" }
        $tmp = Join-Path $env:TEMP ("sc_" + [guid]::NewGuid().ToString("N").Substring(0, 8))      # corto: Expand-Archive falla con rutas de mas de 260 caracteres
        New-Item -ItemType Directory -Path $tmp -Force | Out-Null
        $zip = Join-Path $tmp "proyecto.zip"
        try {
            $ProgressPreference = "SilentlyContinue"
            if ($zipUrl -match "^https?://") { Invoke-WebRequest -Uri $zipUrl -OutFile $zip -UseBasicParsing } else { Copy-Item $zipUrl $zip }
            Expand-Archive -Path $zip -DestinationPath $tmp -Force
        } catch { Fallo "No se pudo descargar o descomprimir el proyecto ($zipUrl). Causa: $($_.Exception.Message). Revisa tu conexion o pide la carpeta del proyecto y ejecuta instalar_equipo.bat desde ella." }
        $raiz = Get-ChildItem $tmp -Directory | Select-Object -First 1
        New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
        robocopy $raiz.FullName $InstallDir /E /NFL /NDL /NJH /NJS /NP /XD perfiles cache | Out-Null
        if ($LASTEXITCODE -ge 8) { Fallo "No se pudieron copiar los archivos (robocopy $LASTEXITCODE)." }
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
if (-not (Test-Path (Join-Path $InstallDir "server.py")) -or -not (Test-Path (Join-Path $InstallDir "sondas"))) {
    Fallo "La instalacion esta incompleta (faltan server.py o la carpeta sondas)."
}

# 3. Entorno virtual y dependencias ----------------------------------------------
$VenvPython = Join-Path $InstallDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Paso "Creando entorno virtual..."
    $exe = $Py[0]; $a = @(); if ($Py.Count -gt 1) { $a = $Py[1..($Py.Count - 1)] }
    & $exe @a -m venv (Join-Path $InstallDir ".venv")
    if ($LASTEXITCODE -ne 0) { Fallo "No se pudo crear el entorno virtual." }
}
Paso "Instalando dependencias (puede tardar un minuto)..."
& $VenvPython -m pip install -q --disable-pip-version-check -r (Join-Path $InstallDir "requirements.txt")
if ($LASTEXITCODE -ne 0) { Fallo "Fallo la instalacion de dependencias. Revisa tu conexion a internet." }

# Geometria avanzada (Shapely): OPCIONAL. Si falla (sin rueda binaria para esta version de Python, sin internet...), el MCP funciona igual sin ella.
$avanzado = Join-Path $InstallDir "requirements-avanzado.txt"
if (Test-Path $avanzado) {
    & $VenvPython -m pip install -q --disable-pip-version-check --only-binary :all: -r $avanzado
    if ($LASTEXITCODE -ne 0) {
        Write-Host "   (Opcional) No se pudo instalar la geometria avanzada (Shapely): el MCP funciona igual, pero no reconstruira habitaciones desde los muros." -ForegroundColor Yellow
    }
}

# Sin git, anota que version se bajo: asi el MCP puede avisar cuando haya una nueva y actualizarse solo.
if (-not $Origen -and -not (Test-Path (Join-Path $InstallDir ".git"))) {
    try { & $VenvPython (Join-Path $InstallDir "actualizar.py") --marcar } catch {}
}

# 4. Verificar que el servidor arranca ----------------------------------------------
if ($env:SCHALLER_SIN_VERIFICAR -ne "1") {
    Paso "Verificando el servidor..."
    Push-Location $InstallDir
    try {
        $r = & $VenvPython -c "import server; print(len(server.mcp._tool_manager.list_tools()))"
        if ($LASTEXITCODE -ne 0) { Fallo "El servidor no arranca. Ejecuta: $VenvPython -c 'import server' para ver el detalle." }
        Write-Host "   Servidor OK ($r herramientas)." -ForegroundColor Green
    } finally { Pop-Location }
}

# Claude Desktop REAL (la aplicacion), no la "app" que Chrome/Edge crea con 'Instalar Claude como aplicacion':
# esa es solo claude.ai en una ventana propia y NO admite MCP. Se mide ANTES de registrar nada (el registro puede crear carpetas).
$hayDesktop = (Test-Path "$env:LOCALAPPDATA\AnthropicClaude") -or (Test-Path "$env:APPDATA\Claude\claude_desktop_config.json") -or (@(Get-ChildItem "$env:LOCALAPPDATA\Packages" -Directory -Filter "Claude_*" -ErrorAction SilentlyContinue).Count -gt 0)
$pwaClaude = Get-ChildItem "$env:APPDATA\Microsoft\Windows\Start Menu\Programs" -Recurse -Filter "Claude*.lnk" -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match "Chrome|Edge" } | Select-Object -First 1

# 5. Conectar con Claude Desktop ----------------------------------------------------------
# Modo normal: se registra en claude_desktop_config.json (conserva lo que ya tengas).
# Modo extension (SCHALLER_MODO=extension): no toca ningun archivo de configuracion; se instala la extension .mcpb desde Claude Desktop.
$modoExtension = ($env:SCHALLER_MODO -eq "extension")
if ($modoExtension) {
    Paso "Modo extension: se omite el archivo de configuracion de Claude Desktop."
} else {
    # Claude Desktop guarda sus propias preferencias en ese mismo archivo: si sigue abierto puede deshacer el registro al cerrarse.
    $desk = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*WindowsApps*Claude_*" -or $_.Path -like "*AnthropicClaude*" })
    if ($desk.Count -gt 0) {
        Write-Host "   Claude Desktop esta abierto. Hay que cerrarlo para registrar el MCP (si no, puede deshacer el cambio al guardar sus preferencias)." -ForegroundColor Yellow
        $resp = "S"
        if ($env:SCHALLER_CERRAR_CLAUDE -eq "0") { $resp = "N" }
        elseif ($env:SCHALLER_CERRAR_CLAUDE -ne "1") { try { $resp = Read-Host "   Cerrar Claude Desktop ahora? (S/n)" } catch { $resp = "N" } }
        if ($resp -notmatch "^[nN]") {
            $desk | Stop-Process -Force -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
            Write-Host "   Claude Desktop cerrado. Abrelo de nuevo al terminar." -ForegroundColor Green
        } else {
            Write-Host "   Sigo sin cerrarlo: cuando termine, cierralo del todo y abrelo de nuevo (y repite la instalacion si no aparece)." -ForegroundColor Yellow
        }
    }
    Paso "Registrando en Claude Desktop..."
    $reg = Join-Path $InstallDir "registrar_claude.py"
    $argsReg = @($reg, $VenvPython, (Join-Path $InstallDir "server.py"))
    if ($env:SCHALLER_CLAUDE_CONFIG) { $argsReg += @("--config", $env:SCHALLER_CLAUDE_CONFIG) }
    & $VenvPython @argsReg
    if ($LASTEXITCODE -ne 0) { Fallo "No se pudo actualizar la configuracion de Claude Desktop (ver mensaje arriba). Tu archivo original no se modifico." }
}

# 6. AutoCAD y biblioteca de bloques --------------------------------------------------
Paso "Preparando AutoCAD..."
$acadExe = $null
foreach ($raiz in @("$env:ProgramFiles\Autodesk", "${env:ProgramFiles(x86)}\Autodesk")) {
    if ($raiz -and (Test-Path $raiz)) {
        $acadExe = Get-ChildItem $raiz -Recurse -Depth 3 -Filter acad.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($acadExe) { break }
    }
}
if (-not $acadExe) { $acadExe = Get-Process acad -ErrorAction SilentlyContinue | Select-Object -First 1 }
if ($acadExe) { Write-Host "   AutoCAD completo detectado." -ForegroundColor Green }
else { Write-Host "   No detecte AutoCAD completo en las rutas habituales. Si usas AutoCAD (no LT), ignora este aviso; AutoCAD LT no sirve." -ForegroundColor Yellow }

$biblio = $env:SCHALLER_BIBLIOTECA
if (-not $biblio) {
    $raices = @("$env:USERPROFILE\Downloads", "$env:USERPROFILE\Desktop", "$env:USERPROFILE\Documents")
    $raices += (Get-ChildItem $env:USERPROFILE -Directory -Filter "OneDrive*" -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    $hallados = foreach ($r in $raices) {
        if (Test-Path $r) { Get-ChildItem $r -Recurse -Depth 4 -Filter "bloques*schaller*.dwg" -File -ErrorAction SilentlyContinue }
    }
    # Desde el 25/11/2026 la biblioteca oficial es bloques_schaller_corregido (el nombre puede traer espacio o guion bajo): esa primero.
    $mejor = $hallados | Sort-Object @{ Expression = { $_.Name -match "corregid" }; Descending = $true }, @{ Expression = { $_.LastWriteTime }; Descending = $true } | Select-Object -First 1
    if ($mejor) { $biblio = $mejor.FullName }
}
if ($biblio -and (Test-Path $biblio)) { Write-Host "   Biblioteca encontrada: $biblio" -ForegroundColor Green }
else { $biblio = $null; Write-Host "   No encontre bloques_schaller_corregido.dwg. Guardalo en Documentos y vuelve a ejecutar este instalador, o abrelo a mano en AutoCAD." -ForegroundColor Yellow }

$cli = Join-Path $InstallDir "schaller_cli.py"
$ready = $false
if (Test-Path $cli) {
    Push-Location $InstallDir
    try { & $VenvPython $cli diagnostico; $ready = ($LASTEXITCODE -eq 0) } catch {} finally { Pop-Location }
}
if (-not $ready -and $biblio -and $env:SCHALLER_NO_ABRIR -ne "1") {
    Paso "Abriendo la biblioteca en AutoCAD (puede tardar un momento)..."
    try { Start-Process $biblio } catch { Write-Host "   No pude abrirla sola; abre $biblio en AutoCAD." -ForegroundColor Yellow }
}

if (-not $hayDesktop) {
    Write-Host ""
    Write-Host "==========================================================" -ForegroundColor Yellow
    Write-Host "  AVISO: no encontre Claude Desktop (la aplicacion)." -ForegroundColor Yellow
    if ($pwaClaude) { Write-Host "  Tu acceso directo 'Claude' es una web app de Chrome/Edge: se ve como una aplicacion pero NO admite MCP." -ForegroundColor Yellow }
    Write-Host "  Descarga la aplicacion en https://claude.ai/download, instalala, inicia sesion y vuelve a ejecutar este instalador." -ForegroundColor Yellow
    Write-Host "==========================================================" -ForegroundColor Yellow
}
$mcpb = Join-Path $InstallDir "extension\schaller-diseno.mcpb"
if ($modoExtension) {
    if (-not (Test-Path $mcpb)) { Fallo "No encuentro la extension ($mcpb). Vuelve a ejecutar el instalador para actualizar." }
    if ($env:SCHALLER_NO_ABRIR -ne "1") {
        Paso "Abriendo la extension en Claude Desktop: pulsa 'Instalar' en la ventana que aparece."
        try { Start-Process $mcpb } catch { Write-Host "   No pude abrirla sola." -ForegroundColor Yellow }
        try { Start-Process explorer.exe -ArgumentList "/select,`"$mcpb`"" } catch {}
    }
}

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "  LISTO. Schaller MCP Diseno instalado." -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
if ($modoExtension) {
    Write-Host "1. En Claude Desktop pulsa 'Instalar' en la ventana de la extension. Si no se abrio sola, arrastra este archivo a la ventana de Claude:" -ForegroundColor White
    Write-Host "   $mcpb" -ForegroundColor White
    Write-Host "2. Despues veras 'Schaller Diseno (AutoCAD)' en Configuracion > Aplicacion de escritorio > Extensiones, con su interruptor." -ForegroundColor White
} else {
    Write-Host "1. CIERRA Claude Desktop por completo (icono de la bandeja > Quit) y vuelve a abrirlo." -ForegroundColor White
    Write-Host "2. En Claude: Configuracion > Aplicacion de escritorio > Extensiones, y abajo, en 'Servidores MCP locales', veras 'schaller-diseno'." -ForegroundColor White
    Write-Host "   (En ingles: Settings > Desktop app > Extensions > Local MCP servers.) Prueba pidiendole: 'Revisa el estado de AutoCAD'." -ForegroundColor White
    Write-Host "   Si NO aparece, repite la instalacion en modo extension: `$env:SCHALLER_MODO='extension'  y vuelve a ejecutar este instalador." -ForegroundColor Yellow
}
if ($ready) { Write-Host "3. AutoCAD ya esta listo con la biblioteca: puedes empezar a pedirle cosas a Claude." -ForegroundColor White }
else { Write-Host "3. Abre tu plano en AutoCAD (con bloques_schaller_corregido.dwg abierto). Para comprobarlo: $VenvPython $cli diagnostico" -ForegroundColor White }
Write-Host "==========================================================" -ForegroundColor Cyan
