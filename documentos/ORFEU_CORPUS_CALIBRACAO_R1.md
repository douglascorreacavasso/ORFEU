# ORFEU — candidato de calibração local R1 (laboratório R6)

## Escopo
Base `e7d0c603ed9f9431f060fba689c3f13317c96043`; o candidato inclui o laboratório visual R6 e nova referência somente leitura. A análise de acervo é estatística descritiva. Não é ajuste de pesos de um modelo musical, geração de canções, reconhecimento de pessoas, clonagem de timbres vocais, treinamento de cantores nem classificação de voz humana. Nenhum material pessoal, perfil de acervo ou peso de terceiros é incluído.

## Calibração e garantia
`redesign_calibration.py` aceita apenas uma cópia SQLite terminal, íntegra e sem WAL. Lê os campos de características (sem nomes, caminhos ou áudio), separa versões dos estimadores, exclui métricas de qualidade sem cobertura explícita de faixa integral, cria bandas descritivas e reserva retrospectiva por hash determinístico de ID. O ID não sai no relatório. A cobertura não mede qualidade musical nem generalização; é distribuição local. O endpoint de referência retorna somente campos numéricos aprovados do perfil. A bancada Qualidade continua com os parâmetros nativos -26 LUFS / -6 dBTP da demonstração R6, sem aplicar ganho automaticamente com base no acervo. Pico verdadeiro acima de 0 dBTP não prova clipping: a fração de amostras próxima do trilho foi estimada em janelas diferentes. Perfil e prints de calibração ficam privados, fora do Git.

Reprodução local (use caminhos explícitos de trabalho e um snapshot autorizado; preserve a biblioteca instalada):
```text
python -B programa/redesign_calibration.py <snapshot.sqlite> <perfil-local.json>
# Defina ORFEU_CALIBRATION_PROFILE para o perfil local e TEMP/TMP em pasta de trabalho.
python -B programa/redesign_lab.py
```
Na URL loopback exibida, navegue à mesa #4, Bancada local — abrir, leia a faixa de referência, escolha perfil e execute na amostra autoral; download WAV verificado por SHA-256. Teste Edge real no Windows, zero erro JS, tentativa de injeção Kaspersky bloqueada pela instrumentação (nenhuma outra rede), sem abrir áudio pessoal.

## Técnica de sinais periódicos (sem pessoa ou clonagem)
`aprender_musicas.py`: hipótese de pitch YIN em ruído era aceita pela função nativa, então foi adicionado gate de periodicidade com abstenção; frequência de vibrato não é relatada em sinal quase estável. A mudança não aprende identidades nem gera vozes. O teste de reserva sintética (novos sinais e sementes) deu 9/9 medições periódicas aceitas em ambos, com f0 <3% de erro e vibrato <0,3 Hz quando presente; controles de silêncio/ruído: baseline 1/5 abstenções, candidato 5/5. Não generalizar para canto real, misturas, vozes soprosas ou técnicas de cantores. HPSS é proxy, não medida clínica de HNR.

A inspeção do runtime do Windows revelou conflito NumPy 2.5/Numba. O teste foi executado com NumPy==2.4.6 em uma pasta de compatibilidade isolada, sem substituir os pacotes do sistema. NumPy, librosa, SciPy e demais dependências devem ser instalados em ambiente de testes próprio apenas conforme suas licenças.

## Separação de seis fontes: reprovada como solução ampla
`redesign_stem_benchmark.py` é pesquisa sintética offline, CPU duas threads. Ele usa, somente se fornecido explicitamente, o peso local existente htdemucs_6s cujo nome contém checksum prefix 34c22ccb e fingerprint SHA-256 fixada; inspeciona globals e carrega usando weights_only=True e lista restrita de classes. Não baixa peso, não transmite, não processa arquivo do usuário. Demucs código MIT ([origem](https://github.com/facebookresearch/demucs)); o [autor esclarece pesos somente para finalidade científica](https://github.com/facebookresearch/demucs/issues/327), por isso não redistribuir pesos nem aplicar este peso em produção/comércio. Buscar alternativa com direitos de pesos explícitos antes de integração produtiva.

Duas misturas sintéticas estéreo de quatro segundos, seeds independentes fixadas, produziram seis saídas finitas 2x176400 em 5,72s e 5,24s CPU2. Baixo SDR 8,863/8,933 dB; bateria e "outros" pioraram versus divisão igual da mistura; pista vocal sintética, guitarra e piano quase silenciadas, logo melhorias numéricas ante baseline fraco não comprovam recuperação (baseline zero vence nesses casos). RMSE da reconstrução da mistura 0,008342/0,008305 não é isolamento. Não promover modelo. Nenhuma voz real usada, nem métricas de acervo divulgadas.

## Testes
No candidato: 10/10 métodos unittest (calibração, técnica de sinal sintético, fila/timbre), mais fluxo visual acima. 
```
python -B -m unittest test_redesign_calibration test_redesign_vocal_gate test_redesign_queue test_redesign_timbre
```
Execute no diretório programa com ambiente isolado. Não há homologação instalador ou perfil pessoal, macOS ou produção. Nenhum ajuste automático ou treinamento real está aprovado.