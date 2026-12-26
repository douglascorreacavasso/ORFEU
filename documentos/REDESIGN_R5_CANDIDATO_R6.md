# ORFEU — redesign visual R5 (candidato R6)

**Branch candidata, não é versão publicada de produção.** Base canônica: ORFEU 1.0.16, commit e7d0c603ed9f9431f060fba689c3f13317c96043. A versão instalada, o branch main, as fontes dos motores e as raízes de dados existentes não são substituídos.

## O que muda

- Interface reorganizada em Biblioteca, Composição/Estúdio, Roteiro, DJ, Beatbox, ASMR e Configurações. A navegação para as telas e comandos anteriores permanece disponível.
- Biblioteca com filtros, favoritos, capas não destrutivas, comparação de fontes e importação de originais pela API nativa.
- Roteiro com múltiplos locutores, tempos e marcações em rascunho. Não confundir o plano visual com geração de diálogo multivoz em produção: o teste experimental de locução stock foi isolado e não integra este branch.
- Comparação de versões locais, preparação manual de dois decks, controles e efeitos existentes de DJ/arranjador; sequenciador Beatbox e sua representação do padrão atual; panorama estéreo e edição de recortes ASMR.
- Configurações com preferências visuais persistidas, lista de atalhos existentes, caminhos/backup em leitura e medição pontual de CPU/RAM.
- Rotas visuais são registradas de forma aditiva; backend e motores canônicos não foram reimplementados. A leitura opcional de auditoria de recibos técnicos exige caminho local explícito e SHA-256 correspondente. Não importa, treina ou reinicia mineração.

## Limites e estado de homologação

A interface é uma adaptação funcional dos recursos legados, não uma reprodução pixel a pixel de todos os conceitos desenhados. Recursos não fornecidos pelo motor atual são indicados, desativados ou mantidos no fluxo legado: por exemplo automação de reverb e espectro/vectorscópio completos, ajuste fonêmico e geração multivoz por linha em produção, remix por IA, extração/atribuição arbitrária de sample vocal, encadeamento de múltiplos padrões, gravação/classificação gestual e espacialização HRTF/objetos 3D. Medidores, curvas, capas, instrumentos e progresso dependem de dados ou cálculos reais; não há resultados musicais simulados.

## QA e preservação

A revisão local validou a janela nativa candidata em 123 verificações e 17 testes unitários selecionados dos motores; verificações do mapa de rotas mantiveram 165 rotas existentes, com 8 novas rotas aditivas. A recuperação de backup foi ensaiada exclusivamente em um perfil clone; hashes da origem foram preservados. O programa congelado em embalagem de teste separada passou smoke e abriu em janela nativa. A demonstração pública de roteiro neste branch usa frases genéricas próprias; as referências privadas de design, dados de perfil, mídias, pesos, capturas e instalações não foram incluídos.

Este branch não é um instalador oficial nem uma recomendação para substituir uma instalação existente. Antes de promover uma atualização, valide a raiz de dados pretendida, faça backup verificável, mantenha os executáveis e pesos originais e teste rollback. Não mescle automaticamente raízes de instalação, candidatos ou acervos. Não há alteração de versão oficial ou release nesta entrega.
A publicação deste branch é exclusivamente de código; o CI automático não foi disparado nesta rodada, e nenhuma release ou artefato de instalador foi publicado.

## Refinamento visual R7
A comparação DJ recebeu a navegação Criar remix / Versões / Editor / Gravações com destinos do programa existente e três linhas A/B/E explicitamente indisponíveis quando não há stems registrados. A onda do mix aparece somente se estiver registrada no catálogo. Capas ilustrativas de demonstração usadas em QA ficaram fora do código, do pacote e da biblioteca real; nenhuma imagem privada de referência foi publicada. Os motores, raízes e limitações anteriores continuam inalterados.
QA nativa R7: 129 verificações aprovadas, incluindo os destinos reais das quatro abas DJ e a ausência de ondas inventadas nas três subtrilhas. A demonstração local de capas não faz parte desta publicação.

## R8 — conexões dos recursos existentes

- DJ: atribuição manual independente de arquivos locais A/B/E; usa o importador canônico do arranjo e seu desfazer, sem separação automática, renderização ou salvamento implícitos.
- Backup: confirmação explícita, verificação do manifesto nativo e recuperação em cópia independente, sem ativação ou substituição da raiz atual.
- Qualidade: contagem de itens contabilizados, sucesso/falha, medição atual e tempo decorrido; nenhuma porcentagem individual ou estimativa fictícia.
- QA nativa isolada: 135 verificações positivas; três fontes silenciosas inseridas e desfeitas, duas medições reais, backup e recuperação de 15 hashes, raiz preservada. Nenhum material de biblioteca real usado.
- Simulação de rollback por troca de diretórios em clone verificou hashes originais e metadados independentes. Não executou instalação, edição de registro ou migração. A atualização real deve testar o AppId original em ambiente clonado, escolher explicitamente a raiz e verificar restauração antes de promover; o candidato mantém AppId e dados separados.
- Permanecem conceituais os motores de remix IA, extração automática de stems, controle fonético fino, HRTF/gestos, automação musical avançada e processamento espectral não implementados na base. Esta revisão liga apenas capacidades existentes; não declara equivalência integral das propostas, treinamento ou atualização de produção.

## Ponte de recibos técnicos e preparação de atualização (checkpoint)
A ponte RMS lê um checkpoint local explicitamente configurado em r5_receipts_local.json, validando o hash do plano, esquema, contagens, partição, timestamp e identidade do worker. Estado pausado/concluído não é inferido como atividade; worker morto ou desatualizado aparece não confirmado. R4 e R5/R6 ficam separados e somente leitura. Configuração, caminhos, checkpoint, mídia e metadados reais não são publicados. Testes: 19 casos, incluindo casos negativos e leitura de estado pausado.
Não há atualização de produção por esta alteração. O AppId original é reservado à futura atualização integrada; é necessário preservar a raiz externa, verificar backup/rollback, não executar enquanto mineração ativa e homologar módulos adicionais em clone.

## 1.0.20 — integração visual e novos contratos opcionais
Candidato de atualização local, AppId original, ainda não publicado em release. Preserva os motores e dados canônicos; novos módulos são opt-in. Integra espectro Welch e EQ3, compressor multibanda com pico intersample estimado (não dBTP certificado), automação de envelopes/efeitos e panorama estéreo XYZ (não HRTF), temporal frame-exato de recortes fornecidos, locução original stock multivoz em fila local, VAD de fala provável e seis estimativas Demucs em worker local, grafo operacional real inicialmente sem treino, revisão de metadados consultiva e controle RMS com gate de instalação. Não gera música, não clona vozes, não treina automaticamente nem inventa stems. Manter recursos legados e rascunhos/undo/resolução de fontes explícitos.

Testes integrados em clone: 48 backend, 22 GUI, frozen smoke (rotas, capabilities, pinos e metadados preservados). O teste de cursor temporal não é relógio de áudio; locução stock não homologa marcas intra-linha ou interpretação semântica, nem pronúncia; separação não confirma instrumentos/pessoas/canto ou qualidade. Ainda existem propostas não homologadas de remix IA ao vivo, HRTF/gestos/captura, alinhamento palavra/fonema avançado, drivers, recuperação IA e demais recursos não implementados. Não declarar igualdade pixel a pixel.

O pacote local é preparado a partir da base canônica + overlay revisado e inclui fisicamente o código pinado dos workers (incluindo cópias byte-exatas exigidas), nunca pesos, runtimes externos, perfis, recibos do usuário, imagens, arquivos privados ou DBs QA. O catálogo AST corresponde ao código canônico empacotado. A configuração local de autorização de fontes, pin do runtime e checkpoint é fornecida separadamente. O controlador RMS fica somente leitura até instalação homologada, backup e gate explícito; worker controlado específico da fila permanece em artefato local, não no repositório. Este commit não autoriza instalação automática, mudança de main, atualização de release ou retomada da mineração.

## 1.0.21 — correção exclusiva da moldura nativa
A janela pywebview real usa frameless e controles integrados de minimizar, maximizar/restaurar, fechar, mover e redimensionar; não depende do wrapper de QA. O rótulo da fila nativa independente não contradiz a mineração RMS externa. Teste de janela e desacoplamento 15/15, subprocesso contador técnico continuou com mesmo PID/token e avanço ao fechar/reabrir o host. Frozen smoke da corretiva aprovado. Nenhuma alteração de motores, dados ou rotinas de mineração.

A instalação local utiliza gate de backup, runtime e checkpoint autorizados. A retomada real identificou e isolou incompatibilidade de afinidade do worker; foi corrigida por variante externa verificada, sem alterar o plano ou repetir recibos. O worker específico e sua configuração local não integram o repositório. Não publicar o instalador local gated como asset de latest/auto-update; o instalador genérico oficial requer homologação própria. Publicação somente de código, sem referências privadas, mídia, pesos ou configs.
