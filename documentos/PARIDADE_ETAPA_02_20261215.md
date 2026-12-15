# ORFEU — paridade etapa 02: pistas alinhadas e exportação DAW

Base: 945e89f8bafc28202ad76dda1e441725379a72ea. Implementação independente de serviços externos.
- Estúdio solicita separação Demucs WAV float32, sem conversão MP3 intermediária. Outras chamadas legadas mantêm padrão MP3.
- Exportação ZIP de todas as pistas secas, inclusive as mudas e não-solo. WAV float32, PCM24 ou FLAC24; estéreo 44,1/48 kHz. Início comum em zero, preenchimento de silêncio no final da pista curta, validação da contagem exata de amostras, taxa, canais e subtipo. Não faz alinhamento por correlação, correção de latência ou recuperação de perdas anteriores.
- JSON inclui configuração de mixagem, nome, formato da fonte, pico de amostra, duração, padding e SHA-256 dos arquivos exportados. Nomes únicos, sem caminhos absolutos. Faders, mudo e solo não alteram os arquivos secos; o mix exportado separadamente aplica esses controles.
- Limites: 24 pistas, 30 minutos por pista, 2 GiB de PCM intermediário/alinhado; requer espaço temporário adicional. PCM inteiro rejeita picos >= 0 dBFS para evitar recorte, WAV float mantém valores superiores. Validação de fontes e publicação atômica; erro não publica pacote incompleto.
- Botão e endpoint dedicados com download attachment. Não é projeto nativo de outra DAW; importar pistas a partir de zero, ajustar faders usando JSON. Não é garantia de qualidade da separação neural.
- Testes incluídos no CI: alinhamento e silêncio final, três subtipos, mono/estéreo, resampling, checksums, não aplicação de faders, original preservado, rejeição de clipping, falha atômica e contrato HTTP. Execução integrada depende do resultado do CI; Demucs real, Windows e importação em DAW externa ainda não homologados.

Próximo: extensão generativa com preservação da região original, migração de outras rotas de edição para lossless, timeline persistente com clips independentes. Não alterar identidade visual até aprovação de nova proposta.
