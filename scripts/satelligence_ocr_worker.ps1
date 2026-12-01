# Fixed local OCR worker. Receives only host-created normalized PNG.
param([Parameter(Mandatory=$true)][string]$InputPath)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$WarningPreference='SilentlyContinue'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
    $null=[Windows.Storage.FileAccessMode,Windows.Storage,ContentType=WindowsRuntime]
    $null=[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
    $null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
    $null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
    $null=[Windows.Graphics.Imaging.BitmapPixelFormat,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
    $null=[Windows.Graphics.Imaging.BitmapAlphaMode,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
    $null=[Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
    $null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
    $null=[Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
        $_.GetGenericArguments().Length -eq 1 -and
        $_.GetParameters().Length -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq ('IAsyncOperation'+[char]96+'1')
    } | Select-Object -First 1
    if ($null -eq $asTask) { throw 'WinRT async adapter unavailable' }
    function Await($operation, [type]$resultType) {
        $task=$asTask.MakeGenericMethod($resultType).Invoke($null,@($operation))
        $task.GetAwaiter().GetResult()
    }
    if (-not [IO.Path]::IsPathRooted($InputPath) -or
        [IO.Path]::GetFileName($InputPath) -cne 'normalized.png' -or
        -not (Test-Path -LiteralPath $InputPath -PathType Leaf)) { throw 'Invalid normalized input' }
    $file=Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($InputPath)) ([Windows.Storage.StorageFile])
    $stream=Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder=Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        if($decoder.PixelWidth -gt 2048 -or $decoder.PixelHeight -gt 2048 -or
           ([long]$decoder.PixelWidth*$decoder.PixelHeight) -gt 2097152){throw 'Image bound exceeded'}
        $bitmap=Await ($decoder.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,[Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied)) ([Windows.Graphics.Imaging.SoftwareBitmap])
        try {
            $engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))
            if($null -eq $engine){throw 'English OCR language unavailable'}
            $res=Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
            $lines=@($res.Lines | ForEach-Object { [string]$_.Text })
            if($lines.Count -gt 128){throw 'OCR line bound exceeded'}
            $total=0
            foreach($line in $lines){$total += [Text.Encoding]::UTF8.GetByteCount($line)}
            if($total -gt 16384){throw 'OCR text bound exceeded'}
            $status=if($lines.Count -eq 0){'no_text'}else{'complete'}
            $obj=[ordered]@{engine='windows-media-ocr';language='en-US';status=$status;lines=$lines}
            [Console]::WriteLine(($obj|ConvertTo-Json -Compress -Depth 4))
        } finally { $bitmap.Dispose() }
    } finally { $stream.Dispose() }
    exit 0
} catch {
    # Never return document contents, paths or native exception strings.
    exit 1
}
