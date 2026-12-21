<#
.SYNOPSIS
  Baixa, prepara e sobe a calculadora oficial da Receita Federal (CBS/IBS/IS, regime regular).

.DESCRIPTION
  1. Acha o JDK 25 (JAVA_HOME ou Temurin em "C:\Program Files\Eclipse Adoptium").
  2. Clona ReceitaFederal/calculadora-rtc-regime-regular em calculadora/vendor/ (fora do Git).
  3. Gera o banco SQLite com o Flyway (so na primeira vez).
  4. Compila o JAR sem rodar os testes (so na primeira vez, ou com -Rebuild).
  5. Sobe na porta 8080 em segundo plano e espera o Swagger responder.

  Instalar o JDK (gratuito): winget install --id EclipseAdoptium.Temurin.25.JDK -e

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File calculadora\setup.ps1
  powershell -ExecutionPolicy Bypass -File calculadora\setup.ps1 -Foreground
  powershell -ExecutionPolicy Bypass -File calculadora\setup.ps1 -Stop
#>
param(
    [int]$Port = 8080,
    [switch]$Foreground,
    [switch]$Rebuild,
    [switch]$NoStart,
    [switch]$Stop,
    [string]$Ref = "main"
)

$ErrorActionPreference = "Stop"
$Repo = "https://github.com/ReceitaFederal/calculadora-rtc-regime-regular.git"
$Root = $PSScriptRoot
$Vendor = Join-Path $Root "vendor"
$AppDir = Join-Path $Vendor "calculadora-rtc-regime-regular"
$PidFile = Join-Path $Vendor "calculadora.pid"
$LogFile = Join-Path $Vendor "calculadora.log"
$Jar = Join-Path $AppDir "target\api-regime-geral.jar"
$Db = Join-Path $AppDir "calculadora\db\calculadora-pro.db"
$SwaggerUrl = "http://localhost:$Port/api/swagger-ui.html"

function Write-Step([string]$msg) { Write-Host "==> $msg" -ForegroundColor Cyan }

function Stop-Calculadora {
    if (Test-Path $PidFile) {
        $procId = Get-Content $PidFile
        try { Stop-Process -Id $procId -Force -ErrorAction Stop; Write-Step "Calculadora parada (PID $procId)." }
        catch { Write-Step "Processo $procId ja nao estava rodando." }
        Remove-Item $PidFile -Force
    } else {
        Write-Step "Nenhum PID salvo; nada a parar."
    }
}

function Find-JavaHome {
    $candidates = @()
    if ($env:JAVA_HOME) { $candidates += $env:JAVA_HOME }
    $adoptium = "C:\Program Files\Eclipse Adoptium"
    if (Test-Path $adoptium) {
        $candidates += Get-ChildItem $adoptium -Directory -Filter "jdk-25*" |
            Sort-Object Name -Descending | ForEach-Object { $_.FullName }
    }
    foreach ($c in $candidates) {
        $java = Join-Path $c "bin\java.exe"
        if (Test-Path $java) {
            $ver = & cmd /c "`"$java`" -version 2>&1"
            if (($ver -join " ") -match 'version "(\d+)') {
                if ([int]$Matches[1] -ge 25) { return $c }
            }
        }
    }
    throw "JDK 25 nao encontrado. Instale com: winget install --id EclipseAdoptium.Temurin.25.JDK -e"
}

function Test-Swagger {
    try {
        $r = Invoke-WebRequest -Uri $SwaggerUrl -UseBasicParsing -TimeoutSec 3 -MaximumRedirection 5
        return $r.StatusCode -eq 200
    } catch { return $false }
}

if ($Stop) { Stop-Calculadora; exit 0 }

$env:JAVA_HOME = Find-JavaHome
$env:Path = (Join-Path $env:JAVA_HOME "bin") + ";" + $env:Path
Write-Step "JAVA_HOME = $env:JAVA_HOME"

New-Item -ItemType Directory -Force $Vendor | Out-Null
if (-not (Test-Path (Join-Path $AppDir ".git"))) {
    Write-Step "Clonando $Repo ($Ref)"
    git clone --depth 1 --branch $Ref $Repo $AppDir
    if ($LASTEXITCODE -ne 0) { throw "git clone falhou" }
} else {
    Write-Step "Repositorio ja clonado em $AppDir"
}

Push-Location $AppDir
try {
    if (-not (Test-Path $Db)) {
        Write-Step "Gerando banco SQLite com Flyway"
        New-Item -ItemType Directory -Force (Split-Path $Db) | Out-Null
        & .\mvnw.cmd flyway:migrate "-Dflyway.configFiles=flyway\flyway-pro.conf" --batch-mode --errors -q
        if ($LASTEXITCODE -ne 0) { throw "flyway:migrate falhou" }
    } else {
        Write-Step "Banco ja existe: $Db"
    }

    if ($Rebuild -or -not (Test-Path $Jar)) {
        Write-Step "Compilando JAR (testes da Receita pulados)"
        & .\mvnw.cmd clean package -DskipTests --batch-mode --errors -q
        if ($LASTEXITCODE -ne 0) { throw "mvnw package falhou" }
    } else {
        Write-Step "JAR ja compilado: $Jar"
    }

    if ($NoStart) { Write-Step "Preparado. Use sem -NoStart para subir."; exit 0 }

    if (Test-Swagger) { Write-Step "Ja esta rodando: $SwaggerUrl"; exit 0 }

    $javaArgs = @("-Dspring.profiles.active=offline", "-Dserver.port=$Port", "-jar", $Jar)
    if ($Foreground) {
        Write-Step "Subindo em primeiro plano na porta $Port (Ctrl+C para parar)"
        & java @javaArgs
        exit $LASTEXITCODE
    }

    Write-Step "Subindo em segundo plano na porta $Port (log: $LogFile)"
    $proc = Start-Process -FilePath (Join-Path $env:JAVA_HOME "bin\java.exe") -ArgumentList $javaArgs `
        -WorkingDirectory $AppDir -RedirectStandardOutput $LogFile -RedirectStandardError "$LogFile.err" `
        -WindowStyle Hidden -PassThru
    $proc.Id | Set-Content $PidFile

    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
        if ($proc.HasExited) { throw "A calculadora encerrou na subida. Veja $LogFile" }
        if (Test-Swagger) { Write-Step "Pronta: $SwaggerUrl (PID $($proc.Id))"; exit 0 }
        Start-Sleep -Seconds 2
    }
    throw "Timeout esperando o Swagger em $SwaggerUrl. Veja $LogFile"
} finally {
    Pop-Location
}
