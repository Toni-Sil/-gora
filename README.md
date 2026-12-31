# -gora

## Ágora — interlocutora intelectual por voz

Projeto para Windows com uma única tela futurista, conversas naturais sobre filosofia, política e religião, correções linguísticas discretas e memória revisável.

**Estado: E5 concluído / Preparando E6.** Fases E0 a E5 integralmente homologadas. Pesquisa seletiva na web e resolvedor de vídeos com declaração honesta de cobertura (WEB01–WEB10), acervo perpétuo de PDFs com localização verificável de páginas físicas, detecção de OCR e isolamento por perfil (LIB01–LIB11), além de proteção contra prompt injection, aprovados em testes automatizados e integrados à UI React. A próxima fase é E6 (Reconhecimento vocal e adesão biométrica fora do diálogo principal).

### Como executar a aplicação (Fase E1)

1. Dê um duplo clique no script:
   ```cmd
   iniciar-agora.cmd
   ```
   *O script inicializará o backend FastAPI (porta 8000) e abrirá a janela desktop com suporte nativo à bandeja do Windows (System Tray).*
2. Alternativamente, você pode testar via navegador em:
   ```
   http://localhost:8000/
   ```
3. Para executar a suíte de testes automatizados de integração:
   ```cmd
   .\.venv\Scripts\python tests\test_e1_integration.py
   ```
   O recorte automatizado atual de E3 pode ser verificado com:
   ```cmd
   .\.venv\Scripts\python tests\test_e3_integration.py
   ```

### Documentação

- [Especificação completa — SDD](docs/SDD.md)
- [Etapas de implementação e aceites](docs/ROADMAP.md)
- [Instruções para a IA desenvolvedora](AGENTS.md)

### Arquitetura da Entrega E1

- **Backend**: Python 3.12 + FastAPI + SQLite (WAL mode) em `backend/`.
- **Frontend**: React 18 + Vite com o design futurista do reator azul-ciano, painéis translúcidos e controles em `frontend/`.
- **Shell Desktop**: Electron 29 com suporte a System Tray (minimizar/fechar para a bandeja, pausar/retomar, sair definitivo) em `desktop/`.
- **Persistência Local**: Banco local seguro `data/agora.db` (sessões, turnos, mensagens e memórias com retenção de 10 dias).
- **Sem credenciais**: Executável sem necessidade de chaves de API nesta fase demonstrativa.

Este repositório não contém credenciais, gravações nem histórico pessoal de conversas.
