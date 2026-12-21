# Offline publisher tool. Never include a private key in a build or commit.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Executable,
    [Parameter(Mandatory)][string]$Notes,
    [Parameter(Mandatory)][string]$OutFile,
    [string]$KeyPath = (Join-Path $env:LOCALAPPDATA 'SkyEditorRelease/publisher-v1.dpapi')
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$file = Get-Item -LiteralPath $Executable
$version = $file.VersionInfo.FileVersion
if ($version -notmatch '^\d+\.\d+\.\d+$' -or
    $file.VersionInfo.ProductName -ne 'Trails in the Sky Trilogy Inventory Editor') {
    throw 'Unexpected release executable'
}
$sha = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
$body = [IO.File]::ReadAllText((Resolve-Path -LiteralPath $Notes)).Replace("`r`n", "`n").Trim()
if (!$body.Contains("v$version-x64.exe") -or $body.Contains('sky-signature:')) {
    throw 'Use the unsigned notes for the exact release version'
}
$body += "`n`n**SHA-256**`n`n" + [char]96 + $sha + [char]96
$data = [Text.Encoding]::UTF8.GetBytes("SkyInventory/1`n$version`n$($file.Length)`n$sha`n$body")
$encrypted = [IO.File]::ReadAllBytes((Resolve-Path -LiteralPath $KeyPath))
$private = [Security.Cryptography.ProtectedData]::Unprotect(
    $encrypted, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
try {
    $key = [Security.Cryptography.CngKey]::Import($private, [Security.Cryptography.CngKeyBlobFormat]::EccPrivateBlob)
    $ec = [Security.Cryptography.ECDsaCng]::new($key)
    $signature = [Convert]::ToBase64String($ec.SignData($data, [Security.Cryptography.HashAlgorithmName]::SHA256))
    $signed = $body + "`n`n<!-- sky-signature:$signature -->`n"
    $stream = [IO.File]::Open($OutFile, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($signed)
        $stream.Write($bytes, 0, $bytes.Length)
    } finally { $stream.Dispose() }
} finally {
    [Array]::Clear($private, 0, $private.Length)
    if ($ec) { $ec.Dispose() }
    if ($key) { $key.Dispose() }
}
