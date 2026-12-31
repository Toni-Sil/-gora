/**
 * Ponto único de entrada da pasta de layout da Ágora (@layout).
 *
 * Coloque seus novos componentes em:  frontend/src/layout/components/
 * Coloque seus estilos/temas em:      frontend/src/layout/styles/
 * Coloque assets estáticos grandes em: frontend/public/layout/  (acessíveis como ./layout/arquivo.ext)
 *
 * O núcleo de sessão, WebSocket, voz (E6), memórias (E4), biblioteca (E5) e PIN
 * permanece isolado em frontend/src/App.jsx e frontend/src/hooks/.
 */

export const LAYOUT_CONFIG = {
  id: 'obsidian-singularity',
  version: '1.0.0',
  assetsBase: './layout',
  defaultMode: 'presence',
};
