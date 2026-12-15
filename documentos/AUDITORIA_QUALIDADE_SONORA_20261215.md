# ORFEU — auditoria funcional e qualidade sonora (15/12/2026)

Base: 8ab8e5dcbb65c52863e43099ea97e79489545b30. Inspeção do HTML/CSS/JS, API Flask, biblioteca, masterização e captura existente; não equivale a homologar todas as telas em WebView Windows. A bancada independente Qualidade sonora é acessível pela navegação, Início, Biblioteca, menu da música e Orquestrador.

## Matriz: representação visual, função, objetivo e prioridade
| Tela | Visual/controle encontrado no código | Objetivo funcional | Ação prioritária |
| --- | --- | --- | --- |
| Início | Atalhos, recentes, indicadores | Acessar tarefas e retomar trabalho | Atalho Qualidade; retomar o projeto exato, não só abrir Estúdio |
| Treinamento | Pasta, controle de bateria, microfone, evidências | Escuta, corpus, referências vocais | Progresso por etapa real; separar corpus de treino de pesos; recuperação |
| Criar / Compositor | Letra, estilos, ajustes, resultados, editor e referências | Gerar e editar sem destruir original | Pré-escuta, aprovação, histórico e saída lossless quando o motor suportar |
| Voz | Catálogo, texto, ajustes e ambiência | Locução, dublagem e anúncios | Amostra por voz; teste de pronúncia, latência e nível |
| Clonagem | Fonte, stems, trecho e preferências | Selecionar voz e testar fidelidade | Consentimento, comparação de timbre e rejeição de falsos aceites |
| DJ | Decks, BPM, loops, EQ e crossfader | Performance ao vivo | Medição de BPM, sincronismo e análise real do áudio |
| Beatbox | Pads, bancos e sequenciador | Criar batidas e tocar | Latência, quantização e gravação |
| Código | Editor, exemplos e lições | Programação musical | Diagnóstico preciso de erro, parar e exportar |
| Estúdio | Stems, faders, solo/mudo/pan | Mixagem multifaixa | Substituir VU decorativo por medidor real; remover animação falsa agora |
| Laboratório | Efeitos, EQ e espectro didáticos, restauração e IA | Alteração criativa localizada | Distinguir prévia de processamento, validar parâmetros e ouvir A/B |
| Vídeo | Fonte, estilos, legenda, formato e prévia MP4 | Render de clipe | Não prometer clone de boca experimental; comparar sincronia real |
| Biblioteca | Cards, detalhe, waveform e ações | Acervo pesquisável e reutilizável | Evitar waveform decorativa; acesso direto à Qualidade; rastrear versão-fonte |
| Motores | Lista, GPU/RAM, log | Instalação e diagnóstico | Provar disponibilidade com inferência mínima; não só instalar |
| Orquestrador | Plano, fila, lote, agenda, nós | Automação | Atalho para lote de qualidade; persistência e retomada dos jobs |
| Qualidade sonora | Perfil, régua LUFS, teto dBTP, tabela e progresso | Acabamento final e conversão em lote | Medir antes/depois, preservar originais, aviso quando alvo impossível |

## Achados e correções
- Importação antiga /api/subir recodifica em MP3. A nova /api/qualidade/importar copia os bytes para um arquivo único, valida decodificação e cadastra sem recodificar. Não altera o fluxo antigo.
- Medidores do HTML principal recebiam números aleatórios em intervalos. A animação foi removida, medidores sem dados ficam vazios, espectro ilustrativo é rotulado. Miniaturas decorativas antigas ainda existem. Waveform de seleção inicia vazia e a função existente carrega os picos reais.
- A lista permite seleção, busca, importação múltipla, medição, conversão sequencial e parada entre arquivos. O progresso é contagem de arquivos contabilizados, não percentual interno do FFmpeg. Resultados ficam em arquivos novos; a lista de execução não persiste após fechar o app.
- Perfis: original, Vinil Hi-Fi sem oscilação, Vintage com coloração. Não são recuperação de informação perdida, nem simulação física completa de toca-discos. WAV/FLAC 24 bits não garantem qualidade acima da fonte.
- Uniformizar: ganho constante por música com alvo LUFS e preservação das relações internas. Nivelar suave/forte: ganho variável por janelas, canais acoplados, proteção de silêncio absoluto; forte pode elevar ruído e reduzir dinâmica artística. Não confundir volume com afinação.
- Mede loudness e true peak antes e depois com FFmpeg; protege teto por ganho e repete exportação se necessário, inclusive MP3. Alvo impossível gera aviso, não falsa aprovação. Taxa da fonte é mantida nos casos testados WAV/FLAC; formatos comprimidos podem exigir taxa compatível.
- Limites: arquivos de entrada até 500 MiB; processamento sequencial via requisições locais, cancelamento cooperativo; sem restauração espectral generativa, histórico persistente de métricas, ganho igualado na comparação A/B ou integração com agenda nesta entrega.

## Testes e próximos passos
No ambiente isolado Linux, FFmpeg imageio 7.0.2: cinco testes anteriores de acabamento e cinco novos testes DSP aprovados. Sinais sintéticos: três amplitudes no mesmo alvo -18 LUFS (tolerância 0,5); contraste interno de 21,94 dB caiu para 10,52 dB no modo suave e 0,53 dB no forte; duração, silêncio, teto e fonte preservados nos casos testados. Teste de interface isolada Chromium (API simulada) passou seleção, filtro, envio de alvo, resposta, falha, download e breakpoint. Flask indisponível no ambiente isolado: teste de API escrito, não executado localmente; incluído na rotina CI junto com nova captura 16. Não houve ensaio de escuta em música real ou homologação do aplicativo completo.

Próximo ciclo: (P0) captura e teste ponta a ponta de todos os controles, fontes reais e troca de telas; (P1) medidores WebAudio reais por canal, histórico e retomada de lote, presets persistentes, relatório de taxa/duração/LRA e gráfico de loudness por tempo, escuta A/B sincronizada e com nível igualado; (P2) cadeia analógica com perfis calibrados, análise de clipping e ruído, reconstrução espectral apenas como hipótese marcada, avaliação cega com referências, retenção de evidências no grafo interno sem exposição de pesos ou promessas de aprendizado neural.
