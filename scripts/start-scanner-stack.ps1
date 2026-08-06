Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

$branch = (git branch --show-current).Trim()
if ($branch -ne "feature/evidence-scanner") {
    throw "Yanlış branch: $branch. Beklenen: feature/evidence-scanner"
}

$status = @(git status --short)
if ($status.Count -gt 0) {
    Write-Host "Çalışma alanı temiz değil:"
    $status | ForEach-Object { Write-Host "  $_" }
    throw "Scanner stack başlatılmadı."
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker komutu bulunamadı."
}

docker info | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Engine çalışmıyor."
}

$composeFile = Join-Path $repo "compose.scanner.yml"
if (-not (Test-Path -LiteralPath $composeFile)) {
    throw "Compose dosyası bulunamadı: $composeFile"
}

$legacyContainer = "cynify-clamav-local"
$legacyExists = docker ps -a `
    --filter "name=^/${legacyContainer}$" `
    --format "{{.Names}}"

if ($legacyExists -eq $legacyContainer) {
    Write-Host "Eski smoke-test ClamAV container'ı kaldırılıyor..."
    docker rm --force $legacyContainer | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Eski ClamAV container kaldırılamadı."
    }
}

docker volume inspect cynify-clamav-db-local *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Kalıcı ClamAV imza volume'u oluşturuluyor..."
    docker volume create cynify-clamav-db-local | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "ClamAV volume oluşturulamadı."
    }
}

$secretDirectory = Join-Path `
    $env:LOCALAPPDATA `
    "Cynify\scanner-secrets"

$secretFile = Join-Path `
    $secretDirectory `
    "supabase_service_role_key.txt"

function Set-RestrictedDirectoryAcl {
    param(
        [Parameter(Mandatory = $true)]
        [string] $Path
    )

    $currentSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    $systemSid = New-Object `
        System.Security.Principal.SecurityIdentifier `
        "S-1-5-18"

    $security = New-Object `
        System.Security.AccessControl.DirectorySecurity

    $security.SetAccessRuleProtection($true, $false)

    foreach ($sid in @($currentSid, $systemSid)) {
        $rule = New-Object `
            System.Security.AccessControl.FileSystemAccessRule `
            $sid,
            "FullControl",
            "ContainerInherit,ObjectInherit",
            "None",
            "Allow"

        [void] $security.AddAccessRule($rule)
    }

    [System.IO.Directory]::SetAccessControl($Path, $security)
}

function Set-RestrictedFileAcl {
    param(
        [Parameter(Mandatory = $true)]
        [string] $Path
    )

    $currentSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    $systemSid = New-Object `
        System.Security.Principal.SecurityIdentifier `
        "S-1-5-18"

    $security = New-Object `
        System.Security.AccessControl.FileSecurity

    $security.SetAccessRuleProtection($true, $false)

    foreach ($sid in @($currentSid, $systemSid)) {
        $rule = New-Object `
            System.Security.AccessControl.FileSystemAccessRule `
            $sid,
            "FullControl",
            "Allow"

        [void] $security.AddAccessRule($rule)
    }

    [System.IO.File]::SetAccessControl($Path, $security)
}

[System.IO.Directory]::CreateDirectory($secretDirectory) | Out-Null
Set-RestrictedDirectoryAcl -Path $secretDirectory

Write-Host ""
Write-Host "Legacy Supabase service_role anahtarını maskeli alana yapıştırın."
Write-Host ""
Write-Host "Docker Desktop bu Windows sürümünde environment-backed secret'ı"
Write-Host "read-only scanner ile bağlayamadığı için anahtar, repo dışında"
Write-Host "ACL ile korunan yerel bir dosyada tutulacak ve container'a"
Write-Host "/run/secrets altında salt okunur Compose secret olarak bağlanacak."
Write-Host ""
Write-Host "Yerel secret yolu:"
Write-Host "  $secretFile"
Write-Host ""

$secureKey = Read-Host "SUPABASE_SERVICE_ROLE_KEY" -AsSecureString
$bstr = [IntPtr]::Zero
$plainKey = $null

try {
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
    $plainKey = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)

    if ([string]::IsNullOrWhiteSpace($plainKey)) {
        throw "Service-role anahtarı boş bırakılamaz."
    }

    if (-not $plainKey.StartsWith("eyJ")) {
        throw "Legacy JWT service_role anahtarı bekleniyor; sb_secret_ kullanmayın."
    }

    [System.IO.File]::WriteAllText(
        $secretFile,
        $plainKey,
        [System.Text.UTF8Encoding]::new($false)
    )
    Set-RestrictedFileAcl -Path $secretFile

    $env:CYNIFY_SUPABASE_SECRET_FILE = $secretFile.Replace("\", "/")

    Write-Host ""
    Write-Host "Compose yapılandırması doğrulanıyor..."
    docker compose -f $composeFile config --quiet
    if ($LASTEXITCODE -ne 0) {
        throw "Compose yapılandırması geçersiz."
    }

    Write-Host "Önceki kısmi stack temizleniyor..."
    docker compose -f $composeFile down --remove-orphans
    if ($LASTEXITCODE -ne 0) {
        throw "Önceki kısmi stack temizlenemedi."
    }

    Write-Host "Scanner image build edilip stack başlatılıyor..."
    docker compose -f $composeFile up -d --build
    if ($LASTEXITCODE -ne 0) {
        throw "Scanner stack başlatılamadı."
    }
}
finally {
    Remove-Item `
        Env:CYNIFY_SUPABASE_SECRET_FILE `
        -ErrorAction SilentlyContinue

    $plainKey = $null

    if ($bstr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

Write-Host ""
Write-Host "ClamAV health ve scanner process durumu bekleniyor..."

$deadline = (Get-Date).AddMinutes(15)
$ready = $false

while ((Get-Date) -lt $deadline) {
    $clamId = (
        docker compose -f $composeFile ps -q clamav
    ).Trim()

    $scannerId = (
        docker compose -f $composeFile ps -q scanner
    ).Trim()

    if ($clamId -and $scannerId) {
        $clamHealth = docker inspect `
            --format "{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}" `
            $clamId

        $scannerRunning = docker inspect `
            --format "{{.State.Running}}" `
            $scannerId

        if (
            $clamHealth -eq "healthy" -and
            $scannerRunning -eq "true"
        ) {
            $ready = $true
            break
        }
    }

    Write-Host -NoNewline "."
    Start-Sleep -Seconds 5
}

Write-Host ""

if (-not $ready) {
    Write-Host "Stack 15 dakika içinde hazır olmadı."
    docker compose -f $composeFile ps -a

    Write-Host ""
    Write-Host "ClamAV son logları:"
    docker compose -f $composeFile logs --tail 120 clamav

    Write-Host ""
    Write-Host "Scanner son logları:"
    docker compose -f $composeFile logs --tail 120 scanner

    throw "Scanner stack readiness testi başarısız."
}

Write-Host ""
docker compose -f $composeFile ps

Write-Host ""
Write-Host "Scanner son logları:"
docker compose -f $composeFile logs --tail 40 scanner

Write-Host ""
Write-Host "Sürekli çalışan staging scanner stack hazır."
Write-Host "ClamAV portu host'a yayınlanmadı."
Write-Host "Production ve Lovable deployment'ına dokunulmadı."
Write-Host ""
Write-Host "Yerel secret dosyası:"
Write-Host "  $secretFile"
Write-Host ""
Write-Host "Durum:"
Write-Host "  docker compose -f compose.scanner.yml ps"
Write-Host "Log:"
Write-Host "  docker compose -f compose.scanner.yml logs -f scanner"
Write-Host "Durdur:"
Write-Host "  docker compose -f compose.scanner.yml stop"
Write-Host "Secret'ı silmek için önce stack'i durdurun, ardından:"
Write-Host "  Remove-Item `"$secretFile`" -Force"