# ORFEU — auditoria e fluxo de bancadas (14/12/2026)

Base auditada: d74fda678988573211f0635e5d0481437f1a7674. O aplicativo usa Flask local e WebView. As mesas de Voz/Clonar, Criar, Estúdio, Laboratório, Vídeo, Biblioteca, Motores, Orquestrador e Código já existiam. DJ e Beatbox já existiam dentro de Código & DJ, mas não tinham entradas dedicadas. A navegação agora reaproveita o motor original avançado (dois decks, EQ, BPM, loops, sequenciador, bancos e MIDI). As bancadas simplificadas são apenas fallback se o script original faltar. Os exercícios musicais existentes dependem de caminhos Windows fixos, de aud_base externo e de motores locais.

## Novo fluxo
```mermaid
flowchart TD
  A[INICIAR_ORFEU.bat] --> B[Desktop WebView + Flask local]
  B --> C[Início]
  C --> D[Treinamento automático]
  D --> E[Escolher pasta e confirmar autorização]
  E --> F[Inventário recursivo]
  F --> G{Arquivo já processado?}
  G -- Sim --> H[Próximo arquivo]
  G -- Não --> I[FFmpeg: extrair áudio]
  I --> J[Demucs: separar voz]
  J --> K[Whisper: idioma e transcrição]
  K --> L[XTTS: amostra falada clonada]
  L --> Z{Cover ativado?}
  Z -- Sim --> Z1[ACE-Step: recriação musical]
  Z1 --> M
  Z -- Não --> M[Referência + clone + checkpoint]
  M --> N[Biblioteca de treinamento]
  N --> H
  I -. erro .-> O[Registrar falha]
  J -. erro .-> O
  K -. erro .-> O
  L -. erro .-> O
  O --> H
  H --> P{Restam arquivos?}
  P -- Sim --> G
  P -- Não --> Q{Monitorar?}
  Q -- Sim --> F
  Q -- Não --> R[Concluir]
  C --> S[Voz: texto / clonagem / catálogo]
  C --> T[Criar música: ACE-Step]
  C --> U[DJ original: decks, BPM, EQ, loops e crossfader]
  C --> V[Beatbox original: 8 pads, bancos e sequenciador]
  C --> W[Estúdio: stems e mixagem]
  C --> X[Laboratório: efeitos e edição]
  C --> Y[Vídeo / Biblioteca / Motores / Orquestrador / Código]
```

## Limites e operação
- A barra indica arquivos contabilizados, incluindo falhas separadas; não inventa progresso de inferência. Pausa/parada são cooperativas entre etapas; Demucs/Whisper/XTTS podem demorar. Fechar o programa interrompe a thread, e iniciar novamente retoma os checkpoints completos.
- O modo contínuo reescaneia a pasta a cada 30 segundos, sem refazer os arquivos concluídos; alterações no tamanho/data geram outra entrada. Falhas ficam registradas e podem ser repetidas explicitamente.
- O aprendizado aqui é um acervo de transcrições, idiomas detectados e amostras clonadas. Não altera pesos neurais, não demonstra fluência nova nem recria a música completa. A voz gerada é falada, não canto. O fluxo antigo de exercícios/cover permanece separado.
- Resultados em gerados/ e dados_aprendizado/treino_local.json (não enviar ao GitHub). Use material com autorização de análise e clonagem vocal. A pasta de origem não é modificada.
- Demucs e faster-whisper podem baixar modelos na primeira execução; XTTS precisa instalado. Reconhecimento de canto pode errar; a confiança reportada é a do Whisper, não verificação da identidade vocal.
- DJ e Beatbox usam as bancadas avançadas já existentes no ORFEU; sua execução de áudio ainda necessita homologação.
- Capturas reais: abra o backend local (python backend.py, porta 7860), instale Playwright no ambiente e execute python capturar_telas.py http://127.0.0.1:7860. A ferramenta visita 15 telas/subtelas sem simular respostas do servidor. Captura apenas o estado atual, sem importar arquivos pessoais.
- Testes unitários: python -m unittest test_treino_local (dentro de programa). Homologação desktop, áudio e GPU pendentes. Não há evidência de execução dos testes nesta alteração até rodá-los.

- Integração: referências, clones e covers produzidos também entram na Biblioteca geral com tags de treinamento. O corpus local exporta as transcrições e frequências de palavras por idioma; reconhecimento incerto e erros continuam separados. A exportação não é um modelo treinado.
