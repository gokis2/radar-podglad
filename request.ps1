$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$q = [Console]::In.ReadToEnd() | ConvertFrom-Json
$params = @{ Uri=$q.url; UseBasicParsing=$true; TimeoutSec=20 }
if ($q.body) {
    $params.Method = "Post"
    $params.ContentType = "application/json"
    $params.Body = $q.body | ConvertTo-Json -Compress
}
try {
    $response = Invoke-WebRequest @params
    [Console]::Write([Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray()))
} catch {
    [Console]::Error.Write([int]$_.Exception.Response.StatusCode)
    exit 1
}
