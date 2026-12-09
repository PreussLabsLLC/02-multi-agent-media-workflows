param([switch]$BlobsOnly)

$ErrorActionPreference = 'Stop'
$repo = 'D:\HuggingFace\hub\models--Wan-AI--Wan2.2-TI2V-5B-Diffusers'
$blobDirectory = Join-Path $repo 'blobs'

if ($BlobsOnly) {
    # Completed cache blobs have hash names. Skip partial downloads and reparse points.
    $weights = @(Get-ChildItem -LiteralPath $blobDirectory -File | Where-Object {
        $_.Name -match '^(?:[0-9a-f]{40}|[0-9a-f]{64})$' -and
            -not ($_.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
    } | Sort-Object FullName)
    if ($weights.Count -eq 0) { throw "No regular cache blobs found in $blobDirectory" }
} else {
    $revision = (Get-Content -LiteralPath (Join-Path $repo 'refs\main') -Raw).Trim()
    $snapshot = Join-Path (Join-Path $repo 'snapshots') $revision
    $weights = @(Get-ChildItem -LiteralPath $snapshot -File -Recurse -Filter '*.safetensors' |
        Sort-Object FullName)
    if ($weights.Count -eq 0) { throw "No safetensors files found in $snapshot" }
}

$buffer = New-Object byte[] (8MB)
$total = 0L
$timer = [System.Diagnostics.Stopwatch]::StartNew()

foreach ($file in $weights) {
    $readPath = $file.FullName
    if ($file.LinkType -eq 'SymbolicLink') {
        # Hugging Face snapshot links may be relative to the shard's directory.
        $target = [string]($file.Target | Select-Object -First 1)
        if (-not $target) { throw "Cannot read the link target for $($file.FullName)" }
        if (-not [System.IO.Path]::IsPathRooted($target)) {
            $target = [System.IO.Path]::Combine($file.DirectoryName, $target)
        }
        $readPath = [System.IO.Path]::GetFullPath($target)
        if ([System.IO.Path]::GetDirectoryName($readPath) -ne $blobDirectory) {
            throw "Expected a Hugging Face cache blob for $($file.FullName), got $readPath"
        }
    }

    Write-Host "Reading $readPath"
    $stream = [System.IO.File]::OpenRead($readPath)
    try {
        while (($read = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
            $total += $read
        }
    } finally {
        $stream.Dispose()
    }
}

'{0:N1} GiB read in {1:N1}s ({2:N0} MB/s)' -f (
    $total / 1GB), $timer.Elapsed.TotalSeconds, ($total / 1e6 / $timer.Elapsed.TotalSeconds)
