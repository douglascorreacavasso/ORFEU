# Ouvido do ORFEU

O que há nesta pasta, de onde veio e com que licença.

| Arquivo | O que faz | Origem | Licença |
|---|---|---|---|
| `yamnet-f16.npz` | Reconhece sons em geral | YAMNet, Google | Apache 2.0 |
| `voz-f16.npz` | Diz se dois trechos parecem da mesma voz | Resemblyzer, Resemble AI | Apache 2.0 |
| `cabeca.npz` | Reconhece 20 famílias de instrumentos | Treinada para o ORFEU | A do ORFEU |

As medidas finas da onda (afinação, tremor, vibrato, ataque, brilho) vêm do MCRF, em `programa/mcrf`.

## Com que sons a cabeça aprendeu

Cerca de 7 mil notas: GeneralUser GS 2.0 (S. Christian Collins), VCSL e VSCO 2 CE (CC0),
Karoryfer Shinyguitar e Black and Green Guitars (CC0), FreePats Spanish Classical Guitar (CC0),
tonejs-instruments (N. Brosowsky, CC BY 3.0) e NSynth (Google Magenta, CC BY 4.0).

## Quanto acerta

- Instrumento nunca ouvido no treino, por pedaço de 1 segundo, entre 20 famílias: cerca de 62%.
- Vozes que se revezam foram conferidas com trechos de canto de 143 músicas (MUSDB18, só para medir; nada dele está aqui).
- Duas pessoas cantando ao mesmo tempo ficam na mesma faixa.
