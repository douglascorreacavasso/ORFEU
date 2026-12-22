# ORFEU Studio Neural Candidato 1.0.17 (Windows)

O checkout original permaneceu na revisão pública e7d0c60, sem alterações
locais rastreadas. O candidato tem identidade de instalação, pasta e raiz
de dados próprias; a versão anterior do código não é substituída. Arquivos
de preferências e histórico do checkout anterior não são empacotados ou
migrados automaticamente.

## Uso

Na mesa **Qualidade sonora**, importe um WAV/FLAC próprio e clique em
**Triagem neural (experimental)** na linha do arquivo. O primeiro trecho
de até oito segundos é analisado em memória, localmente. Não há execução
automática ao abrir faixa, não há envio de áudio e a função não aplica
efeitos, muda presets nem treina no uso. Áudio fora do perfil recebe
abstenção (ou recusa de entrada). Cuidado: o alerta não separa
instrumentação intencional de ruído em música real; não diagnostica o
áudio inteiro. Demais formatos continuam no fluxo convencional.

O motor MLP tem oito características, doze unidades tanh e uma saída.
Pesos treinados via retropropagação e Adam, persistidos como JSON
limitado/verificado. Não usa pesos externos e não depende de PyTorch.
Ele não é o grafo ORFEU-NGB, não é o recomendador de masterização R02
(6ec231b) e não ativa o treinamento de redes de fala. O grafo acústico usa
descritores Librosa e propagação em SQLite. Corrigimos o fechamento da
conexão do SQLite na suíte e isolamos os pins Python 3.12, NumPy 2.2.6 e
Numba 0.61.2. Nenhuma alteração no Python global. Motores opcionais de
voz pretreinada, transcrição, separação e composição não estão homologados
pelo candidato principal.

## Evidência

- Treino em 256 sinais procedurais; reserva 120 sinais de três famílias
  diferentes das quatro de treino. O alvo conhece apenas a injeção
  sintética criada pela prova, não uma anotação de qualidade em música real.
- MLP sem abstenção 119/120; limiar calibrado sobre treino 117/120;
  coexistência com fallback 119/120, 37 abstenções do MLP.
  O fallback é somente comparação de laboratório; na interface o modelo
  abstém explicitamente e não alterna método escondido. Não promovido.
- Contraprova separada: absteve-se em 32/32 baixos intencionais e sinalizou 32/32 oscilações subgraves procedurais sem ajustar pesos. A evidência não generaliza para música real.
- Teste do grafo 4/4. Em bancada, 14 testes de grafo/dados/lançador/retomada
  aprovados, um caso de alias de diretório pulado; demais 8/8 em qualidade
  e teste HTTP sintético do novo endpoint. Nada foi escrito no perfil antigo.

## Instalação, atualização e rollback

Use apenas o setup candidato 1.0.17 e confira o SHA-256 informado com
ele. O ícone oficial do ORFEU consta no setup, executável e atalho.
Requer WebView2 disponível no Windows; não instala componentes do sistema.
A modalidade experimental não agenda atualização; upgrades explícitos
do mesmo canal preservam a pasta de dados e o setup impede downgrade
acidental. Para rollback, desinstale **ORFEU Studio Neural Candidato** em
Aplicativos instalados: o perfil experimental de dados fica mantido,
e o checkout anterior não é removido nem sobrescrito.

A prova reprodutível usa os scripts `construir_neural.py`,
`gerar_neural.py` e `compilar_neural.ps1 -QA`; o ambiente separado deve
ser Python 3.12 com `programa/requirements-core.txt` e PyInstaller
6.22.3. O workflow do candidato disponibiliza o instalador apenas após
o smoke do EXE e o teste de atualização/remoção em dados sintéticos.
