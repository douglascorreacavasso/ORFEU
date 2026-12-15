# Acabamento analógico — 15/12/2026

O perfil anterior de vinil cortava a banda acima de 12 kHz e aplicava vibrato em todas as faixas. O perfil Hi-Fi agora usa equalização suave, compressão de baixa razão, reserva de nível e limitador de pico de amostra, sem vibrato. O perfil Vintage mantém a coloração intencional. São simulações DSP, não uma recuperação de informação ausente nem uma reprodução física de disco e agulha.

Menu de música (⋯) → Acabamento e exportação: selecionar WAV 24 bits, FLAC 24 bits ou MP3, aplicar perfil, ouvir original e versão separadamente e baixar. A API mantém MP3 como padrão para clientes antigos. A fonte não é alterada. Erros do FFmpeg impedem a publicação de um arquivo incompleto e o cadastro de uma falsa saída. O limitador do perfil Hi-Fi atua em picos de amostra, não constitui certificação de true peak ou loudness.

Teste isolado executado com FFmpeg empacotado por imageio-ffmpeg: 5 casos aprovados, incluindo identidade PCM entre WAV/FLAC, taxa de 48 kHz e duração preservadas em sinal estéreo sintético, frequências de 440/880 Hz, silêncio, MP3 vintage e falhas de exportação. Teste: cd programa && python -m unittest -v test_masterizacao. Ainda não houve teste do aplicativo completo, escuta humana ou teste no Windows neste ciclo.
