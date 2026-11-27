param(
    [int]$Port = 18123,
    [switch]$KeepStaging
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$SourceBundle = Join-Path $RepoRoot 'dist\CAMPUS-ONE-Desktop-Windows-x64'
if (-not (Test-Path $SourceBundle)) {
    throw "Desktop bundle not found at $SourceBundle. Run scripts\build_windows_dist.ps1 first."
}

$StageDir = Join-Path $env:TEMP ("CampusOne_CleanInstall_Verify_" + [guid]::NewGuid().ToString("N").Substring(0, 8))
$StageData = Join-Path $StageDir 'verify_data'
$EnvFile = Join-Path $StageDir 'config\server.env'
$DesktopCfg = Join-Path $StageDir 'verify_desktop_cfg.json'

# Strip any host .venv / repo PYTHONPATH to prove standalone independence
$origPath = $env:PATH
$origPyPath = $env:PYTHONPATH
$filteredPath = ($env:PATH -split ';' | Where-Object { $_ -and ($_ -notmatch '\\\.venv') -and ($_ -notmatch 'CAMPUS ONE') }) -join ';'
$env:PATH = $filteredPath
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
Get-ChildItem Env:CAMPUSONE_* -ErrorAction SilentlyContinue | Remove-Item -ErrorAction SilentlyContinue

function Invoke-ApiJson {
    param(
        [string]$Method,
        [string]$Url,
        [string]$Token = "",
        $Body = $null,
        [hashtable]$ExtraHeaders = @{}
    )
    $headers = @{}
    foreach ($k in $ExtraHeaders.Keys) { $headers[$k] = $ExtraHeaders[$k] }
    if ($Token) { $headers['Authorization'] = "Bearer $Token" }
    $params = @{ Method = $Method; Uri = $Url; Headers = $headers; TimeoutSec = 15 }
    if ($null -ne $Body) {
        $params['ContentType'] = 'application/json'
        $params['Body'] = ($Body | ConvertTo-Json -Depth 8)
    }
    return Invoke-RestMethod @params
}

try {
    Write-Host "1. Staging clean standalone installation in $StageDir (PATH stripped of .venv)..."
    Copy-Item -Path $SourceBundle -Destination $StageDir -Recurse -Force
    $ServerExe = Join-Path $StageDir 'server\campusone-server.exe'
    $DesktopExe = Join-Path $StageDir 'CampusOneDesktop.exe'
    if (-not (Test-Path $ServerExe)) { throw "Missing $ServerExe" }
    if (-not (Test-Path $DesktopExe)) { throw "Missing $DesktopExe" }

    Write-Host "2. Checking standalone CLI --version & production env initialization..."
    $verOut = (& $ServerExe --version).Trim()
    if ($verOut -notmatch '1\.0\.0') { throw "Unexpected --version output: $verOut" }
    Write-Host "   Server --version -> $verOut"

    & (Join-Path $StageDir 'scripts\init_server_env.ps1') -EnvPath $EnvFile -DataDir $StageData -BindHost '127.0.0.1' -Port $Port -Force
    if ($LASTEXITCODE -ne 0) { throw "init_server_env failed" }

    $initJson = (& $ServerExe --env-file $EnvFile --init-db | Out-String) | ConvertFrom-Json
    if (-not $initJson.ok -or $initJson.journal_mode -ne 'wal' -or -not $initJson.foreign_keys) {
        throw "Unexpected --init-db output: $($initJson | ConvertTo-Json -Compress)"
    }
    Write-Host "   --init-db OK (rev=$($initJson.schema_revision), mode=$($initJson.journal_mode), fk=$($initJson.foreign_keys))"

    Write-Host "3. Starting standalone detached backend & probing health..."
    & (Join-Path $StageDir 'scripts\start_server.ps1') -EnvPath $EnvFile
    if ($LASTEXITCODE -ne 0) { throw "start_server failed" }

    $healthOut = (& $ServerExe --env-file $EnvFile --check-health | Out-String) | ConvertFrom-Json
    if ($healthOut.status -ne 'ok' -or $healthOut.environment -ne 'production') {
        throw "Unexpected --check-health output: $($healthOut | ConvertTo-Json -Compress)"
    }
    Write-Host "   --check-health OK (env=$($healthOut.environment), wal=$($healthOut.database.journal_mode))"

    Write-Host "4. Running real E2E API verification (Bootstrap, Request, ReportLab PDF, PyMuPDF PNG, QR Verify, CPU AI, M12 Messaging)..."
    $baseUrl = "http://127.0.0.1:$Port/api/v1"
    $boot = Invoke-ApiJson -Method POST -Url "$baseUrl/auth/bootstrap" -Body @{
        institutional_id = 'SUP-PKG-01'
        email            = 'sup.pkg@campusone.local'
        full_name        = 'Packaged Super Admin'
        password         = 'PkgPassword123!'
        institution_name = 'CAMPUS ONE Packaged Test'
    }
    $supToken = $boot.access_token

    $fac = Invoke-ApiJson -Method POST -Url "$baseUrl/academics/faculties" -Token $supToken -Body @{ code = 'ENG'; name = 'Engineering' }
    $dept = Invoke-ApiJson -Method POST -Url "$baseUrl/academics/departments" -Token $supToken -Body @{ faculty_id = $fac.id; code = 'CS'; name = 'Computer Science' }
    $prog = Invoke-ApiJson -Method POST -Url "$baseUrl/academics/programs" -Token $supToken -Body @{ department_id = $dept.id; code = 'BSCS'; name = 'B.Sc. CS'; degree_level = 'Bachelor' }
    $stuUser = Invoke-ApiJson -Method POST -Url "$baseUrl/users" -Token $supToken -Body @{
        institutional_id     = 'STU-PKG-01'
        email                = 'stu.pkg@campusone.local'
        full_name            = 'Packaged Student'
        role                 = 'student'
        password             = 'StuPassword123!'
        status               = 'active'
        must_change_password = $false
        student_profile      = @{ student_number = 'SPKG001'; program_id = $prog.id; admission_year = 2026 }
    }
    $tpl = Invoke-ApiJson -Method POST -Url "$baseUrl/templates" -Token $supToken -Body @{
        slug              = 'tpl-cert-pkg'
        title             = 'OFFICIAL ENROLLMENT VERIFICATION'
        form_schema       = @{ fields = @(@{ name = 'purpose'; label = 'Purpose'; type = 'text'; required = $true }) }
        pdf_layout_config = @{
            subtitle        = 'Office of the University Registrar'
            body_template   = 'This certifies that {student_name} ({student_institutional_id}) requested {service_title}.'
            signature_label = 'University Registrar'
            footer_note     = 'Issued locally over CAMPUS ONE LAN'
        }
        is_active         = $true
    }
    $svc = Invoke-ApiJson -Method POST -Url "$baseUrl/services" -Token $supToken -Body @{
        code                         = 'CERT-PKG'
        title                        = 'Enrollment Verification Certificate'
        category                     = 'enrollment'
        template_id                  = $tpl.id
        sla_hours                    = 48
        is_active                    = $true
        requires_teacher_endorsement = $false
    }

    $stuAuth = Invoke-ApiJson -Method POST -Url "$baseUrl/auth/login" -Body @{
        identifier = 'stu.pkg@campusone.local'
        password   = 'StuPassword123!'
        device_id  = 'pkg-verify-student'
        platform   = 'api-client'
    }
    $stuToken = $stuAuth.access_token

    $req = Invoke-ApiJson -Method POST -Url "$baseUrl/requests" -Token $stuToken -ExtraHeaders @{ 'Idempotency-Key' = 'pkg-verify-req-1' } -Body @{
        service_id = $svc.id
        priority   = 'normal'
        payload    = @{ purpose = 'Scholarship renewal' }
    }
    $approved = Invoke-ApiJson -Method POST -Url "$baseUrl/requests/$($req.id)/transition" -Token $supToken -Body @{
        to_status           = 'approved'
        rationale           = 'Verified active enrollment.'
        expected_updated_at = $req.updated_at
    }
    $pdfMeta = Invoke-ApiJson -Method POST -Url "$baseUrl/requests/$($req.id)/generate-pdf" -Token $supToken
    $docId = $pdfMeta.id
    $verifyPublic = Invoke-ApiJson -Method GET -Url "$baseUrl/documents/verify/$($pdfMeta.verification_code)"
    if (-not $verifyPublic.valid) { throw "Public verification returned invalid!" }

    # Verify PNG page rendering via PyMuPDF
    $pngPath = Join-Path $StageDir 'preview_p1.png'
    $pngResp = Invoke-WebRequest -UseBasicParsing -Uri "$baseUrl/documents/$docId/preview-pages/1" -Headers @{ Authorization = "Bearer $supToken" } -OutFile $pngPath -PassThru -TimeoutSec 15
    $pngBytes = (Get-Item $pngPath).Length
    if ($pngResp.StatusCode -ne 200 -or $pngBytes -lt 500) {
        throw "PyMuPDF PNG preview failed ($($pngResp.StatusCode), bytes=$pngBytes)"
    }

    # Verify Local CPU AI Policy Search & Triage
    $null = Invoke-ApiJson -Method POST -Url "$baseUrl/ai/policies" -Token $supToken -Body @{
        title        = 'Enrollment Certificate Policy'
        category     = 'enrollment'
        content_text = 'Students with active registration may request official enrollment verification certificates.'
        is_active    = $true
    }
    $aiSearch = Invoke-ApiJson -Method GET -Url "$baseUrl/ai/search?q=enrollment+certificate" -Token $stuToken
    $aiTriage = Invoke-ApiJson -Method POST -Url "$baseUrl/ai/triage/$($req.id)" -Token $supToken
    if (-not $aiTriage.advisory_only) { throw "AI triage must remain advisory_only!" }

    # Verify M12 Scoped Messaging
    $thread = Invoke-ApiJson -Method POST -Url "$baseUrl/messages/threads" -Token $stuToken -Body @{
        recipient_id = $boot.user.id
        body         = 'Hello Registrar, confirmed receipt in packaged verification.'
    }
    if (-not $thread.thread_id) { throw "Messaging thread creation failed" }

    Write-Host "   E2E API OK (doc=$docId, qr=$($pdfMeta.verification_code), png_bytes=$pngBytes, ai_search=$($aiSearch.total), msg_thread=$($thread.thread_id))"

    Write-Host "5. Testing standalone CampusOneDesktop.exe launch + server decoupling..."
    $dVer = (& $DesktopExe --version | Out-String).Trim()
    # GUI subsystem (--noconsole) may emit nothing to stdout; verify exit 0 either way
    if ($LASTEXITCODE -ne 0) { throw "Desktop --version failed ($LASTEXITCODE)" }

    $cfgJson = @{
        backend_url      = "http://127.0.0.1:$Port"
        server_bind_host = '127.0.0.1'
        server_port      = $Port
        server_data_dir  = $StageData
        server_env       = 'production'
        theme_mode       = 'light'
    } | ConvertTo-Json
    [System.IO.File]::WriteAllText($DesktopCfg, $cfgJson, [System.Text.UTF8Encoding]::new($false))

    $env:QT_QPA_PLATFORM = 'offscreen'
    $env:CAMPUSONE_SMOKE_EXIT = '1'
    $env:CAMPUSONE_DESKTOP_CONFIG = $DesktopCfg
    $deskProc = Start-Process -FilePath $DesktopExe -WorkingDirectory $StageDir -Wait -PassThru
    Remove-Item Env:QT_QPA_PLATFORM, Env:CAMPUSONE_SMOKE_EXIT, Env:CAMPUSONE_DESKTOP_CONFIG -ErrorAction SilentlyContinue
    if ($deskProc.ExitCode -ne 0) { throw "CampusOneDesktop.exe smoke exit returned $($deskProc.ExitCode)" }

    $desktopLog = Join-Path $StageData 'logs\desktop.log'
    if (-not (Test-Path $desktopLog)) { throw "Expected desktop.log was not created at $desktopLog" }

    # Prove backend STILL responds after CampusOneDesktop.exe exited!
    $healthAfterDesktop = (& $ServerExe --env-file $EnvFile --check-health | Out-String) | ConvertFrom-Json
    if ($healthAfterDesktop.status -ne 'ok') { throw "Backend stopped unexpectedly when Desktop GUI exited!" }
    Write-Host "   CampusOneDesktop.exe exited cleanly (0); decoupled campusone-server.exe STILL healthy!"

    Write-Host "6. Testing offline CLI --backup, graceful shutdown & --restore..."
    $bakJson = (& $ServerExe --env-file $EnvFile --backup | Out-String) | ConvertFrom-Json
    if (-not $bakJson.ok) { throw "CLI --backup failed" }

    & (Join-Path $StageDir 'scripts\stop_server.ps1') -EnvPath $EnvFile
    if ($LASTEXITCODE -ne 0) { throw "stop_server failed" }

    $restoreJson = (& $ServerExe --env-file $EnvFile --restore $bakJson.path --expected-sha256 $bakJson.sha256_hex | Out-String) | ConvertFrom-Json
    if (-not $restoreJson.ok) { throw "CLI --restore failed" }

    Write-Host "7. Restarting server after restore and verifying persistence across restarts..."
    & (Join-Path $StageDir 'scripts\start_server.ps1') -EnvPath $EnvFile
    if ($LASTEXITCODE -ne 0) { throw "Post-restore start_server failed" }

    $reauth = Invoke-ApiJson -Method POST -Url "$baseUrl/auth/login" -Body @{
        identifier = 'sup.pkg@campusone.local'
        password   = 'PkgPassword123!'
        device_id  = 'pkg-verify-recheck'
        platform   = 'api-client'
    }
    $reToken = $reauth.access_token
    $persistedVerify = Invoke-ApiJson -Method GET -Url "$baseUrl/documents/verify/$($pdfMeta.verification_code)"
    $persistedReq = Invoke-ApiJson -Method GET -Url "$baseUrl/requests/$($req.id)" -Token $reToken
    $persistedThread = Invoke-ApiJson -Method GET -Url "$baseUrl/messages/threads/$($thread.thread_id)" -Token $reToken
    if (-not $persistedVerify.valid -or $persistedReq.id -ne $req.id -or $persistedThread.messages.Count -lt 1) {
        throw "Post-restart persistence check failed!"
    }
    & (Join-Path $StageDir 'scripts\stop_server.ps1') -EnvPath $EnvFile
    if ($LASTEXITCODE -ne 0) { throw "Final stop_server failed" }
    Write-Host "   BACKEND_RESTART_PERSISTENCE_OK (req=$($persistedReq.reference_code), qr=$($persistedVerify.verification_code))"

    $backendLog = Get-Content (Join-Path $StageData 'logs\backend.log') -Raw
    Write-Host "   CLI --backup ($($bakJson.size_bytes) bytes, sha256=$($bakJson.sha256_hex.Substring(0,16))...) & --restore OK"
    Write-Host "   Clean backend log check present: $($backendLog.Contains('Backend started'))"
    Write-Host "PACKAGED_VERIFICATION_PASSED=True"
}
finally {
    # Ensure any staged server process is terminated cleanly before cleanup
    if (Test-Path $StageDir) {
        try {
            $pidFile = Join-Path $StageData 'backend.pid'
            if (Test-Path $pidFile) {
                $p = (Get-Content $pidFile -Raw).Trim()
                if ($p -match '^\d+$') { Stop-Process -Id ([int]$p) -Force -ErrorAction SilentlyContinue }
            }
        }
        catch {}
        if (-not $KeepStaging) {
            Start-Sleep -Milliseconds 300
            Remove-Item -Recurse -Force -Path $StageDir -ErrorAction SilentlyContinue
        }
    }
    $env:PATH = $origPath
    if ($null -ne $origPyPath) { $env:PYTHONPATH = $origPyPath }
}

