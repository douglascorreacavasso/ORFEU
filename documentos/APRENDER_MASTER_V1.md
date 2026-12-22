# ORFEU · aprendizagem experimental de masterização V1

A nova memória é especialista em escolher entre **uniformizar** e **nivelar**. Preserva o processamento, a interpretação do usuário e os controles nativos: sugere apenas, não exporta, não ativa efeito em uma faixa e não clona vozes. Usa medição LUFS/true peak/curva do FFmpeg e as funções nativas de Qualidade Sonora. O laboratório avalia ambas as saídas em arquivos temporários, remove-os e persiste somente características, métricas e hashes no checkpoint atômico já empregado pelo `treino_local`. Não confundir com grafo acústico de voz, GEP de estilos ou treinamento de pesos neurais.

## Aprendizado local e consulta

```sh
python programa/aprender_master.py --banco /pasta/isolada --aprender audio_instrumental.wav familia-01
python programa/aprender_master.py --banco /pasta/isolada --sugerir audio_em_revisao.wav
python programa/prova_aprender_master.py /tmp/orfeu-prova-master
```

Use FFmpeg no PATH ou passe `--ffmpeg`. Cadastre somente sinais próprios/explicitamente autorizados; o banco não contém PCM, nomes de usuários ou caminhos, mas os hashes continuam locais. Faça o cadastro por uma sessão CLI por vez (checkpoint atômico não é multiwriter). Duas famílias próximas são requisito mínimo. Se a semelhança ou o ganho estimado faltar, mantém o modo nativo. Sinais curtos, silenciosos ou próximos de saturação não devem ser ajustados por este piloto. Alvos fixos do laboratório: −16 LUFS, teto −1,5 dBTP. Não aplicar uma recomendação em outro ajuste sem revalidar.

A integração opcional da API nativa é `POST /api/qualidade/sugerir-experimental`, com o JSON `{"url":"/gerados/<audio>.wav"}`, apenas se `ORFEU_MASTER_MEMORIA` apontar para a pasta local absoluta do banco. Está desligada por padrão; não cria arquivos nem grava histórico/catálogo ao consultar. Sem troca automática de configuração ou UI/instalador alterado.

## Evidência e decisão

16 exemplos próprios sem voz de quatro famílias no treino (seno, harmônicos, quadrado e batimento); 12 de três famílias na reserva sem reutilização (triangular, chirp e ruído filtrado). Amplitudes/perfis foram gerados por código. Custo da banca = erro absoluto em LUFS + 0,4 × alteração de dinâmica momentânea + penalidade por extrapolar o pico; menor é melhor. O oráculo mede ambos os modos da reserva para escolher o melhor, mas a memória não vê essa escolha.

| Método | Erro LUFS médio | Desvio dinâmico LU | Custo médio |
|---|---:|---:|---:|
| Nativo, sempre uniformizar | 2,6608 | 0,0417 | 2,6775 |
| Regra da folga de pico/dinâmica | 2,6358 | 0,1167 | 2,6825 |
| Memória aprendida | 2,6608 | 0,0417 | 2,6775 |
| Oráculo: mede os dois | 2,6567 | 0,0417 | 2,6733 |

O piloto selecionou o modo nativo em **12/12**, sem violar o teto de pico dentro da tolerância de 0,05 dBTP. **Não demonstrou melhoria sobre o nativo**, e a diferença entre o melhor de dois e o padrão foi pequena neste conjunto. Não promover. Um próximo estudo exige exemplos instrumentais realistas de autoria do projeto e avaliação cega que inclua transientes, além de teste em sessões não usadas para calibrar. Nenhuma gravação ou voz foi publicada.
