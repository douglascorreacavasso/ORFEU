# Prova Windows do candidato ORFEU Neural 1.0.17

- Compilação local com PyInstaller 6.22.3 e Inno Setup 6 autenticado.
- QA em identidade/pasta independentes: instalação sintética 1.0.16,
  upgrade para 1.0.17, downgrade bloqueado, desinstalação que preservou
  SHA do SQLite da fixture. Smoke do EXE aprovado antes e depois do upgrade.
- No Edge headless no Windows, o caminho real Qualidade sonora → Triagem
  neural exibiu o alerta em WAV procedimental. Nenhum efeito aplicado, zero
  erros JS. Duas tentativas externas da interface geral foram bloqueadas
  pelo ensaio; não eram necessárias à operação. [Captura real](interface-windows.jpg).
- Setup local do candidato: 137.709.406 bytes,
  SHA-256 `214a1149e72626de551692a1053883eb0da68136e2f1a47e0cdca21bc5e28421`.
  O arquivo local é um setup do projeto recém-compilado, não um executável
  Authenticode assinado. A distribuição do workflow recompila o setup;
  use o SHA-256 que acompanha cada build.
- Nenhum dado do checkout original foi importado. A inclusão de histórico
  pessoal depende de migração revisada e explícita. Modelos externos de
  voz não se confundem com o pequeno motor treinado para triagem técnica.
- A instalação real 1.0.17 aparece no registro do usuário, atalho do Menu Iniciar e recursos de ícone presentes; o smoke do EXE instalado passou em perfil candidato separado. Teste visual foi Edge headless, não abertura desktop manual.
