param([switch]$QA,[switch]$Instalar)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python=Join-Path $root '.venv-orfeu\Scripts\python.exe'
$payload=(Resolve-Path (Join-Path $root '_build_neural\_pyinstaller\dist\ORFEU')).Path
for($i=0;$i -lt 60 -and -not (Test-Path -LiteralPath (Join-Path $payload 'versao.txt'));$i++){Start-Sleep -Seconds 1}
if(-not (Test-Path -LiteralPath (Join-Path $payload 'versao.txt'))){throw 'Payload ainda não concluído'}
$out=Join-Path $root '_build_neural\setup'
New-Item -ItemType Directory -Path $out -Force | Out-Null
$pf=[Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
$iscc=@((Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'),(Join-Path $pf 'Inno Setup 6\ISCC.exe')) |
 Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1
if(-not $iscc -or (Get-AuthenticodeSignature -LiteralPath $iscc).Status -ne 'Valid'){throw 'ISCC ausente ou sem assinatura válida'}
function Compile([string]$versao,[bool]$teste) {
 $name=if($teste){"QA-$versao"}else{$versao}
 Set-Content -LiteralPath (Join-Path $payload 'versao.txt') -Value $versao -Encoding ascii
 $iss=Join-Path $out "$name.iss"
 $opts=@()
 if($teste){$opts+=@('--qa','--versao',$versao)}
 & $python -B -X utf8 (Join-Path $PSScriptRoot 'gerar_neural.py') --payload $payload --saida $out --iss $iss @opts
 if($LASTEXITCODE){throw "Gerador falhou $name"}
 & $iscc $iss *> (Join-Path $out "build-$name.log")
 if($LASTEXITCODE){Get-Content -LiteralPath (Join-Path $out "build-$name.log") -Tail 12;throw "Compilador falhou $name"}
 $setup=Join-Path $out "ORFEU-Neural-$name-Windows-x64.exe"
 "$((Get-FileHash -LiteralPath $setup).Hash.ToLower())  $(Split-Path $setup -Leaf)" | Set-Content -LiteralPath "$setup.sha256" -Encoding ascii
}
function Install([string]$file,[string]$log) {
 $arglog='/LOG="'+(Join-Path $out $log)+'"'
 (Start-Process -FilePath (Join-Path $out $file) -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/MERGETASKS="!desktopicon"',$arglog) -WindowStyle Hidden -Wait -PassThru).ExitCode
}
function Smoke([string]$app,[string]$versao,[string]$data) {
 if((Get-Content -LiteralPath (Join-Path $app 'versao.txt') -Raw).Trim() -ne $versao){throw 'Versão incorreta'}
 if($data){$env:ORFEU_DATA_DIR=$data}else{Remove-Item Env:ORFEU_DATA_DIR -ErrorAction SilentlyContinue}
 $p=Start-Process -FilePath (Join-Path $app 'ORFEU.exe') -ArgumentList '--smoke' -WindowStyle Hidden -Wait -PassThru
 if($p.ExitCode){throw "Smoke EXE falhou: $($p.ExitCode), log em Dados/lancador.log"}
}
$oldData=$env:ORFEU_DATA_DIR
try {
 if($QA) {
  $app=Join-Path $env:LOCALAPPDATA 'Programs\ORFEU Studio Neural QA'
  $data=Join-Path $out ('dados-qa-'+[guid]::NewGuid().ToString('N'))
  if(Test-Path -LiteralPath $app){throw 'Já existe perfil QA, não modificar'}
  & $python -B -X utf8 (Join-Path $root 'programa\data_root.py') --novo $data
  if($LASTEXITCODE){throw 'Raiz QA não inicializada'}
  Compile '1.0.16' $true
  Compile '1.0.17' $true
  $a='ORFEU-Neural-QA-1.0.16-Windows-x64.exe'; $b='ORFEU-Neural-QA-1.0.17-Windows-x64.exe'
  if((Install $a 'instalar-QA1.log') -ne 0){throw 'Setup inicial falhou'}
  Smoke $app '1.0.16' $data
  Push-Location (Join-Path $root 'programa')
  try {& $python -B -X utf8 -c "import projetos; projetos.criar('Projeto sintetico QA')"; if($LASTEXITCODE){throw 'Fixture de banco falhou'}}
  finally{Pop-Location}
  $db=Join-Path $data 'dados_aprendizado\projetos.sqlite3'
  $digest=(Get-FileHash -LiteralPath $db).Hash
  if((Install $b 'instalar-QA2.log') -ne 0){throw 'Upgrade QA falhou'}
  Smoke $app '1.0.17' $data
  if((Get-FileHash -LiteralPath $db).Hash -ne $digest){throw 'Upgrade alterou banco'}
  if((Install $a 'bloquear-downgrade-QA.log') -eq 0){throw 'Downgrade não bloqueado'}
  $p=Start-Process -FilePath (Join-Path $app 'unins000.exe') -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -WindowStyle Hidden -Wait -PassThru
  if($p.ExitCode -or (Get-FileHash -LiteralPath $db).Hash -ne $digest){throw 'Rollback QA falhou'}
  Select-String -LiteralPath (Join-Path $data 'lancador.log') 'smoke aprovado|inferência neural' | ForEach-Object {$_.Line} | Set-Content -LiteralPath (Join-Path $out 'smoke-QA-resumo.log') -Encoding UTF8
  'QA passou: instalação, upgrade, downgrade bloqueado, rollback e SQLite preservado.' | Tee-Object -FilePath (Join-Path $out 'qa-resultado.txt')
 }
 Compile '1.0.17' $false
 if($Instalar) {
  if(-not $QA){throw 'Instalação local exige QA na mesma execução'}
  $app=Join-Path $env:LOCALAPPDATA 'Programs\ORFEU Studio Neural Candidato'
  $data=Join-Path $env:LOCALAPPDATA 'ORFEU Studio Neural Candidato\Dados'
  if((Test-Path -LiteralPath $app) -or (Test-Path -LiteralPath $data)){throw 'Candidato já existente, não modificar'}
  if((Install 'ORFEU-Neural-1.0.17-Windows-x64.exe' 'instalar-candidato.log') -ne 0){throw 'Setup candidato falhou'}
  Smoke $app '1.0.17' ''
  if(-not (Test-Path -LiteralPath (Join-Path $data 'orfeu_dados.json'))){throw 'Marcador candidato ausente'}
  'ORFEU 1.0.17 instalado separadamente e teste do EXE aprovado.' | Tee-Object -FilePath (Join-Path $out 'local-resultado.txt')
 }
}
finally {
 if($null -eq $oldData){Remove-Item Env:ORFEU_DATA_DIR -ErrorAction SilentlyContinue}else{$env:ORFEU_DATA_DIR=$oldData}
 Set-Content -LiteralPath (Join-Path $payload 'versao.txt') -Value '1.0.17' -Encoding ascii
}
