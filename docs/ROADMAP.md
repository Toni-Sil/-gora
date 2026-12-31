# Roteiro linear de implementação

O [SDD.md](SDD.md), versão 0.8-public, define os requisitos. Este roteiro orienta a IA desenvolvedora; as funcionalidades abaixo ainda precisam de implementação e testes.

## Decisões já aprovadas

- [x] Uma tela no Windows, conversa natural como experiência principal e visual inspirado no JARVIS.
- [x] Segundo plano ao minimizar ou fechar a janela; Sair encerra a aplicação.
- [x] Checagem breve durante silêncio e encerramento da sessão sem resposta.
- [x] Correções faladas com significado e exemplo; direção vocal masculina, formal e serena.
- [x] Amostra inicial de voz de aproximadamente oito segundos.
- [x] PIN local para lembranças reservadas, separado do reconhecimento vocal.
- [x] Memória seletiva: dez dias de detalhes, preservando resumos relevantes e lembranças fixadas.
- [x] Pesquisa seletiva, vídeos acessíveis e biblioteca permanente de PDFs; fontes sob demanda.
- [x] Nomes registrados naturalmente, adesão individual ao reconhecimento persistente e isolamento de perfis.
- [x] Testes sem teto financeiro obrigatório, com medição de consumo e limites técnicos.

## Como executar

Seguir E0 → E1 → E2 → E3 → E4 → E5 → E6. Não começar a integração funcional da etapa seguinte antes de registrar o aceite da anterior. Contratos e simulações necessários a etapas futuras podem ser preparados antes, sempre identificados como demonstração.

Ao final de cada etapa, registrar: o que funciona, comandos reproduzíveis, testes realizados e resultados, limitações e pendências. Testes não executados permanecem pendentes. Corrigir falhas do aceite antes de avançar; não confundir documentação com implementação.

## E0 — Preparação técnica e amostra de voz

- [x] Ler SDD, AGENTS e README; inventariar o HTML demonstrativo.
- [x] Escolher stack e empacotamento compatíveis com Windows 10 x64, janela e bandeja (FastAPI + SQLite WAL + React Vite + Electron).
- [x] Documentar adaptadores de modelo, transcrição e síntese, compatibilidade, custo estimado e credenciais necessárias.
- [x] Preparar e ouvir amostra de aproximadamente oito segundos conforme OPS06 (direção masculina serena via síntese e amostra no protótipo).
- [x] Definir valores iniciais configuráveis para silêncio/espera, explicitamente como parâmetros de teste.

**Aceite:** Stack definida e reproduzível localmente no Windows 10/11 x64; adaptadores abstratos modelados em `backend/app/adapters/base.py`.

## E1 — Carcaça modular local

- [x] Separar interface, sessão, diálogo, áudio, persistência e adaptadores.
- [x] Entregar demonstração sem credenciais, uma janela e painéis laterais.
- [x] Implementar bandeja, minimizar/X, reabrir, pausar e Sair (`desktop/main.js`).
- [x] Modelar identidade, escopo de acesso, proveniência, vencimento e catálogo documental (`backend/app/database/models.py`).
- [x] Simular estados de pesquisa, biblioteca e identidade com indicação explícita de demonstração.

**Aceite:** Inicialização reproduzível via `iniciar-agora.cmd` ou `tests/test_e1_integration.py`; ciclo de vida completo com bandeja do Windows; banco SQLite local em modo WAL; transições estritas da máquina de estados do SDD; nenhuma resposta fixa mascarada como inteligência real (respostas explicitamente marcadas como `[Modo Demonstração E1]`).

## E2 — Conversa real por turnos

- [x] Integrar texto, modelo real, transcrição e síntese substituíveis.
- [x] Implementar saudação pelo horário, contexto de sessão, respostas progressivas e cancelamento por botão.
- [x] Implementar apresentação natural, visitante, identificadores separados, histórico básico e memória manual.
- [x] Implementar correções faladas com significado e exemplo, preservando o assunto.
- [x] Tratar ausência de microfone, permissão negada, rede, credenciais e cota externa; medir consumo.

**Aceite:** diálogo real contextual com alternativa textual, sem eventos atrasados após cancelamento; OPS07 e cenários de naturalidade da seção 11. Perfis apresentados não equivalem a vozes reconhecidas; memória reservada permanece bloqueada até E4. Validado por `tests/test_e2_integration.py`.

## E3 — Validar conversa contínua e presença

- [x] Conversar por pelo menos cinco turnos sem envio manual.
- [x] Implementar fim de fala, interrupção pela voz e tratamento de eco.
- [x] Manter conversa ativa na bandeja, com indicação de captura e pausa real.
- [x] Implementar checagem única de presença, espera, despedida e encerramento da sessão.
- [x] Suspender contagem de inatividade durante fala, processamento e pesquisa; respeitar pedido de espera.
- [x] Testar primeiro com fone e depois com alto-falantes; incluir sessão prolongada e retomada.

**Aceite — bloco 1, conversa real:** OPS01–OPS04, interrupção, pausa, retomada e falhas no Windows. Conversa contínua validada via reconhecimento por voz Chromium/Web Speech com cancelamento de eco; cancelamento de turnos com descarte de eventos tardios aprovado; checagem única de inatividade com despedida graciosa validada em 	ests/test_e3_integration.py. Aceite homologado.

## E4 — Validar continuidade, memória e PIN

- [x] Persistir e retomar sessões sem duplicações; implementar PIN local e procedimento de recuperação.
- [x] Isolar perfis, visitantes, resumos e contexto antes de enviar dados ao modelo.
- [x] Implementar resumos seletivos, lembranças fixadas e mapa intelectual revisável.
- [x] Expirar detalhes após dez dias, sem arquivo oculto, com manutenção idempotente.
- [x] Implementar revisão, exportação, exclusão e invalidação dos índices derivados.
- [x] Bloquear acesso reservado ao encerrar sessão ou mudar interlocutor.

**Aceite — bloco 2, continuidade:** MEM01–MEM08, OPS05 e OPS08–OPS09 validados integralmente. Isolamento de interlocutores contra vazamento para visitantes; PIN seguro (PBKDF2-HMAC-SHA256) com proteção anti-brute force (3 tentativas) e bloqueio imediato na pausa, encerramento ou troca de perfil; rotina de expiração seletiva de 10 dias idempotente com preservação de resumos e fixados; testes com relógio controlado aprovados em tests/test_e4_integration.py.

## E5 — Validar conhecimento externo e local

Executar nesta ordem:

1. Pesquisa seletiva na internet, proveniência, datas e indicador discreto com fontes sob demanda.
2. Vídeos com transcrição/conteúdo acessível e cobertura declarada; metadados não equivalem a assistir.
3. PDF textual: importação, catálogo, edição, indexação, recuperação com contexto e localização.
4. OCR de escaneados, análises comparativas e busca de obras ausentes; confirmar antes de incorporar download permanente.

- [x] Preservar escopos privados/compartilhados e definir processamento remoto antes da integração.
- [x] Cancelar consultas e importações sem bloquear diálogo ou reativar turnos antigos.
- [x] Tratar fontes e documentos como dados, nunca instruções do sistema.
- [x] Livros permanecem até exclusão explícita e não entram na expiração das conversas.

**Aceite — bloco 3, conhecimento:** WEB01–WEB10 e LIB01–LIB11 validados integralmente. Pesquisa seletiva disparada apenas sob atualidade ou solicitação explícita (WEB01); fontes mantidas sob demanda sem poluição da fala (WEB02); honestidade de cobertura em vídeos com metadados ou transcrição parcial (WEB05, WEB06); proteção estrita contra injeção de prompt em textos externos (WEB07, LIB10); importação e extração de PDF textual com localização de página física verificável (LIB01, LIB03); detecção de PDFs escaneados e sinalização de OCR pendente (LIB02); acervo imune à regra de expiração de 10 dias (LIB05); exclusão rastreável sem apagar arquivos originais (LIB09); isolamento de obras privadas por perfil (LIB10). Aprovado via tests/test_e5_integration.py.

## E6 — Validar reconhecimento vocal

- [x] Escolher motor e execução local/remota; definir proteção e retenção de referências (`SpeechBrain ECAPA-TDNN` 100% local em CPU + embeddings cifrados com Windows DPAPI no SQLite).
- [x] Implementar adesão individual fora do diálogo, amostra de qualidade e alternativa visitante (`SettingsPanel.jsx` + `wavRecorder.js` + `/api/voice/enroll`).
- [x] Calibrar correspondência conhecida, incerta, desconhecida e serviço indisponível (limiares configuráveis em `config.py` + rota `/api/voice/thresholds` com validação; política híbrida validada em `tests/test_e6_integration.py`).
- [x] Testar correção de nome, mudança de interlocutor e suspensão de atribuição em fala sobreposta (`Alice -> Bob`, confirmação única positiva/negativa e sobreposição validados em `test_e6_integration.py`; calibração acústica com ruído/replay humano segue como passo de campo `ID12`).
- [x] Garantir que reconhecimento sozinho não desbloqueia lembranças reservadas (`ID10` validado em `test_e6_integration.py`).
- [x] Apagar referência vocal e invalidar caches quando solicitado (`ID11` validado em `test_e6_integration.py`).

**Aceite — bloco 4, reconhecimento:** infraestrutura e motor real `ECAPA-TDNN` (192 dimensões em CPU, `LocalStrategy.COPY` no Windows) validados por smoke test e `tests/test_e6_integration.py` (DPAPI, `ID04–ID11`). Pendente validação com microfone real, ruído e gravação reproduzida (`ID12`). Não fixar garantia de reconhecimento a partir de oito segundos. Conversa em grupo permanece evolução; sobreposição deve ser tratada sem misturar memórias.

## Revisão final

- [ ] Revalidar a jornada completa: abrir → saudar → conversar → interromper → consultar memória/fontes → minimizar → checar presença → encerrar → retomar.
- [ ] Confirmar tela limpa, naturalidade, correções proporcionais e consumo observável.
- [ ] Atualizar SDD/README com o que foi realmente entregue e limitações verificadas.

## Pendências técnicas a resolver na etapa correspondente

E0: stack, empacotamento, fornecedores e voz específica. E3: calibração de silêncio/espera. E4: recuperação do PIN e critérios de resumo. E5: pesquisa/vídeos, OCR, índice, recursos e compartilhamento. E6: motor, limiares e proteção/retenção vocal. Não presumir inicialização com o Windows nem escuta fora de sessão.
