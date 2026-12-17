# Manual do ORFEU (estúdio de música e voz)

Versão de 01/12/2026. O mesmo passo a passo aparece **dentro do programa**: clique no **❔** da barra de cima e os balões apontam cada botão da tela aberta. Na primeira vez que você abre cada tela, os balões aparecem sozinhos (dá para desligar no próprio balão).

## Como abrir
1. Abra o ORFEU pelo atalho do programa. A primeira abertura do dia pode demorar alguns minutos.
2. A barra de cima tem uma tela por botão. O 🎨 muda o visual (suave, neon, texto maior); o ❔ mostra o passo a passo.

## 🎵 Criar (música do zero)
1. Escreva em **"O que você quer"** o estilo, o clima e os instrumentos (ex.: "samba alegre com cavaquinho").
2. Se quiser, cole a **letra**. Sem letra, sai instrumental ou o ORFEU sugere uma.
3. Se quiser, mande um **áudio de referência** para ele seguir o jeito.
4. Em **Avançado**: duração, BPM, tom, idioma, quantas versões, ousadia e fidelidade ao estilo.
5. Clique **🎵 Criar**. A 1ª música do dia demora uns 2 minutos; as próximas, menos.
6. Em **Suas criações**: ▶ ouvir, ▲/▼ ensinar o seu gosto, ⬇ baixar, ⋯ editar (final suave, cortar, fade, velocidade, mashup, abrir no Estúdio).
7. **▦ Grade de versões** põe cada pedido numa coluna. Marque ⭐ na melhor versão.

## 🎚 Estúdio (separar e misturar)
1. Escolha a música e clique **Separar em faixas**: voz, bateria, baixo, guitarra, piano e outros.
2. Em cada faixa: volume, pan, **M** (mudo), **S** (solo) e **🎼 MIDI** (baixa as notas da faixa).
3. **▶ Tocar** para ouvir a mistura; **💾 Exportar mix** salva o resultado.

## 💻 Código & DJ
**Código (estilo Strudel):**
1. Clique numa **lição**: o código aparece e já toca.
2. Mude o código e aperte **Ctrl+Enter**. **Ctrl+.** para.
3. Sons: `s("bd sd hh")`. Notas: `note("c4 e4 g4")`. Camadas: `stack(...)`. Escalas: `n("0 2 4").scale("C:minor")`.
4. **🎲 Surpresa** monta uma música ao acaso; **🎼 MIDI** baixa as notas; **💾 Guardar no Orfeu** salva o código.

**DJ:**
1. Carregue uma música em cada deck (Biblioteca ou 📂 Arquivo). O BPM é medido sozinho; clique nele para corrigir.
2. **SYNC** iguala o ritmo; ◀ ▶ alinham as batidas; **CUE** marca o ponto de volta.
3. Passe o **crossfader** devagar. Troque os graves (abaixe os do deck que sai).
4. **Pads** (teclas 1 a 8) e **sequenciador de 16 passos** (➜ virar código / 🎼 MIDI).
5. **Mostrar** liga e desliga cada parte; **Tamanho dos decks**: completo, compacto ou mini.

## 🧪 Laboratório (arrumar um áudio)
1. Arraste o arquivo para a área de importar (ou **📚 Da Biblioteca**).
2. Marque os **efeitos rápidos**.
3. **EQ visual**: arraste as bolinhas para cima ou para baixo.
4. **Compressor**: ligue e ajuste; o texto mostra os valores reais (dB, razão, ms).
5. **LIMPA** (ruído, chiado, estalos) e **AFINA** (afinação e harmonia).
6. **✨ Processar** aplica tudo, nesta ordem: efeitos, limpeza, afinação e harmonia.
7. **Trocar só um trecho**: início e fim em segundos, o que entra, e só aquele pedaço muda.

## 🎤 Voz
1. **📝 Ler um texto**: escreva, escolha a voz, ajuste velocidade e tom e clique Gerar.
2. **🧬 Clonar**: mande um áudio com a voz; o ORFEU separa quem fala e clona.
3. **🎙 Estúdio de Vozes**: marque 1 voz para falar ou 2 a 3 para misturar numa voz nova.

## 🎬 Vídeo
1. Escolha o áudio, o estilo (capa com onda, letra cantada) e clique Gerar.
2. O vídeo vai para a fila; acompanhe no Orquestrador.

## 📚 Biblioteca
Tudo o que você criou. Clique para tocar, baixar, abrir no Estúdio ou **🧠 Aprender deste áudio**.

## 🧠 Orquestrador
1. **Peça em português** e clique em **Montar plano**.
2. **Lote**: ponha várias músicas e aplique limpar e acabamento em todas.
3. **Fluxo de nós**:
   - escolha o tipo e clique **＋ nó**;
   - ligue a bolinha da direita de um nó na bolinha da esquerda do outro;
   - clique **▶ Rodar fluxo**.
4. **Agenda**: roda o fluxo sozinho (agora, ao abrir o ORFEU, num horário ou todo dia).
   - Só roda com o ORFEU aberto.
   - O resultado vai para `Downloads\ORFEU_AGENDA`.

## O que o ORFEU aprende
Cada uso e cada ▲/▼/⭐ seus vão para o grafo do ORFEU (`E:\NERAEL_GEP\orfeu.gep.sqlite`), que é de onde ele aprende o seu gosto.

## Se algo der errado
- A tela demorou para abrir: provavelmente o disco E: está ocupado por outro trabalho pesado. Espere.
- Música que não sai: o motor de música usa a placa de vídeo e espera a vez se outro trabalho pesado estiver rodando.


## Mesa SMR / ASMR (V1)
Bancada de design sonoro local: batidas binaurais, monaurais e isocrônicas, frequências configuráveis, texturas de ruído, dois recortes do acervo, mix, fades, WAV float32 estéreo 48 kHz, sessão em disco, exportação JSON e envio ao Arranjador. SMR é faixa de ritmo EEG; o áudio não mede nem garante indução desse ritmo. ASMR é produção de texturas. Sem finalidade clínica. Consulte [planejamento e critérios](MESA_SMR_ASMR_20261217.md). V1 candidata, CI e homologação pendentes.
