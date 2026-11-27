# Gravação de sistemas reais

Scripts que rodam no PC (Windows) para gravar demos públicas de verdade:

- `rec_lib.js` — sessão Playwright no Chrome com cursor visível e screencast via CDP (não precisa de ffmpeg no PC).
- `record_docuseal.js` — fluxo completo na demo.docuseal.tech: sobe PDF, arrasta Assinatura e Data, assina e conclui.
- `login_session.js` — abre janela visível para a pessoa fazer login (a senha é sempre digitada por ela) e salva a sessão.
- `wincap.ps1` — captura de janela de app desktop (ex.: RustDesk) com movimentos de mouse roteirizados.

Depois, `python scripts/assemble_screencast.py` monta os quadros em MP4 30fps (desenha cursor e tarja quando preciso)
e `python -m scripts.tool_short --manifest requests/4-sistemas.tool.json` gera o short 9:16.
