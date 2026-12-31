# Pasta de Layout da Ágora

Estrutura preparada para receber grande volume de conteúdo visual (componentes, estilos, fontes, SVGs, imagens e vídeos locais) sem acoplar com o backend nem quebrar voz, memórias, biblioteca ou PIN.

## Onde colocar cada tipo de arquivo

| Tipo de arquivo | Pasta destino | Como referenciar |
| --- | --- | --- |
| Componentes React (`.jsx`/`.tsx`) | `frontend/src/layout/components/` | `import MeuComp from '@layout/components/MeuComp'` |
| Estilos / temas / animações (`.css`) | `frontend/src/layout/styles/` | `import '@layout/styles/tema.css'` |
| Assets pesados (vídeos, imagens, fontes, áudio, SVGs) | `frontend/public/layout/` | `./layout/nome-do-arquivo.ext` |
| Configurações e manifesto de estados | `frontend/src/layout/index.js` | `import { LAYOUT_CONFIG } from '@layout'` |

## Regras para funcionar 100% local (Electron + FastAPI)

- Use caminhos relativos (`./layout/...`) — nunca `/layout/...` com barra inicial absoluta.
- Não coloque chaves de API, banco SQLite ou dados pessoais dentro desta pasta.
- Ao adicionar ou atualizar arquivos, rode `npm run build` dentro de `frontend/`.
