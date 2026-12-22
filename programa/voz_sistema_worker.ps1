# onecore_tts.ps1 - sintetiza um LOTE de falas com as vozes OneCore do Windows
# (Microsoft Daniel / Maria pt-BR, ja instaladas no Windows). 100% offline.
# Uso: powershell.exe -NoProfile -NonInteractive -File voz_sistema_worker.ps1 -Lote lote.json
#   lote.json = [ {"ssml": "<speak ...>", "saida": "C:\\...\\x.wav"}, ... ]
# Com -Listar, so imprime as vozes disponiveis (nome|idioma|genero).
param([string]$Lote = "", [switch]$Listar)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$t) {
    $m = $asTask.MakeGenericMethod($t); $task = $m.Invoke($null, @($op))
    $task.Wait(-1) | Out-Null; $task.Result
}
if ($Listar) {
    [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ForEach-Object {
        $_.DisplayName + "|" + $_.Language + "|" + $_.Gender }
    exit 0
}
$itens = [IO.File]::ReadAllText($Lote, [Text.Encoding]::UTF8) | ConvertFrom-Json
$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$ok = 0
foreach ($it in $itens) {
    try {
        $st = Esperar ($s.SynthesizeSsmlToStreamAsync($it.ssml)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
        $tam = [uint32]$st.Size
        $rd = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0))
        $null = Esperar ($rd.LoadAsync($tam)) ([uint32])
        $b = New-Object byte[] $tam
        $rd.ReadBytes($b)
        [IO.File]::WriteAllBytes($it.saida, $b)
        $ok++
    } catch {
        Write-Output ("ERRO|" + $it.saida + "|" + $_.Exception.Message)
    }
}
Write-Output ("OK|" + $ok)
