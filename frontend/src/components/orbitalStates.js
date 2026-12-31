/**
 * Catálogo visual e semântico dos estados da Ágora (layout orbital de singularidade).
 * Cada estado define paleta RGB, geometria energética e copy concisa para interpolação suave.
 */

export const ORBITAL_STATES = {
  normal: {
    id: 'normal',
    label: 'NORMAL',
    subtitle: 'Em repouso. Pronto para conversar.',
    primary: [244, 194, 108],     // âmbar dourado quente
    secondary: [184, 118, 48],    // bronze orbital
    coreRim: [255, 232, 180],     // borda marfim dourada
    hex: '#f4c26c',
    speed: 0.28,
    swirl: 1.0,
    rays: 0.05,
    flare: 0.0,
    constellation: 0.0,
    rings: 0.15,
    questionMark: 0.0,
    particleCount: 150,
    nebulaIntensity: 0.72,
    pulseAmp: 0.012,
  },
  pesquisando: {
    id: 'pesquisando',
    label: 'PESQUISANDO',
    subtitle: 'Buscando informações e conexões.',
    primary: [92, 168, 255],      // azul elétrico
    secondary: [36, 86, 228],     // índigo profundo
    coreRim: [208, 236, 255],     // branco gelo
    hex: '#5ca8ff',
    speed: 1.15,
    swirl: 1.45,
    rays: 0.35,
    flare: 0.15,
    constellation: 0.25,
    rings: 0.22,
    questionMark: 0.0,
    particleCount: 230,
    nebulaIntensity: 0.95,
    pulseAmp: 0.025,
  },
  duvida: {
    id: 'duvida',
    label: 'DÚVIDA',
    subtitle: 'Não tenho certeza sobre isso. Vamos explorar juntos.',
    primary: [168, 116, 232],     // violeta etéreo
    secondary: [92, 54, 164],     // púrpura profundo
    coreRim: [246, 214, 188],     // halo âmbar-lilás suave
    hex: '#a874e8',
    speed: 0.22,
    swirl: 0.85,
    rays: 0.0,
    flare: 0.0,
    constellation: 0.1,
    rings: 0.08,
    questionMark: 1.0,
    particleCount: 170,
    nebulaIntensity: 0.88,
    pulseAmp: 0.018,
  },
  pensando: {
    id: 'pensando',
    label: 'PENSANDO',
    subtitle: 'Processando ideias e construindo respostas.',
    primary: [255, 198, 72],      // ouro intenso
    secondary: [212, 122, 24],    // âmbar solar
    coreRim: [255, 244, 200],     // incandescente
    hex: '#ffc648',
    speed: 1.05,
    swirl: 1.6,
    rays: 0.2,
    flare: 0.05,
    constellation: 0.0,
    rings: 0.28,
    questionMark: 0.0,
    particleCount: 220,
    nebulaIntensity: 0.85,
    pulseAmp: 0.03,
  },
  explicando: {
    id: 'explicando',
    label: 'EXPLICANDO',
    subtitle: 'Organizando e transmitindo o conhecimento.',
    primary: [110, 235, 182],     // esmeralda luminosa
    secondary: [42, 152, 122],    // verde abissal
    coreRim: [218, 255, 238],     // menta branca
    hex: '#6eebb6',
    speed: 0.48,
    swirl: 0.6,
    rays: 0.1,
    flare: 1.0,
    constellation: 0.12,
    rings: 0.2,
    questionMark: 0.0,
    particleCount: 140,
    nebulaIntensity: 0.62,
    pulseAmp: 0.035,
  },
  conectando: {
    id: 'conectando',
    label: 'CONECTANDO',
    subtitle: 'Encontrando relações entre ideias.',
    primary: [86, 224, 238],      // ciano cristalino
    secondary: [28, 126, 152],    // azul petróleo
    coreRim: [214, 252, 255],     // halo ciano
    hex: '#56e0ee',
    speed: 0.42,
    swirl: 0.45,
    rays: 0.08,
    flare: 0.15,
    constellation: 1.0,
    rings: 0.45,
    questionMark: 0.0,
    particleCount: 160,
    nebulaIntensity: 0.55,
    pulseAmp: 0.02,
  },
  inspirando: {
    id: 'inspirando',
    label: 'INSPIRANDO',
    subtitle: 'Trazendo novas perspectivas e insights.',
    primary: [248, 186, 92],      // dourado solar
    secondary: [198, 112, 34],    // cobre
    coreRim: [255, 240, 200],     // branco dourado
    hex: '#f8ba5c',
    speed: 0.55,
    swirl: 0.55,
    rays: 1.0,
    flare: 0.18,
    constellation: 0.0,
    rings: 0.15,
    questionMark: 0.0,
    particleCount: 190,
    nebulaIntensity: 0.78,
    pulseAmp: 0.028,
  },
  sintetizando: {
    id: 'sintetizando',
    label: 'SINTETIZANDO',
    subtitle: 'Resumindo e integrando conceitos.',
    primary: [154, 122, 248],     // índigo violeta
    secondary: [88, 62, 186],     // violeta escuro
    coreRim: [232, 218, 255],     // lavanda clara
    hex: '#9a7af8',
    speed: 0.32,
    swirl: 0.75,
    rays: 0.18,
    flare: 0.0,
    constellation: 0.35,
    rings: 1.0,
    questionMark: 0.0,
    particleCount: 175,
    nebulaIntensity: 0.72,
    pulseAmp: 0.014,
  },
  concluido: {
    id: 'concluido',
    label: 'CONCLUÍDO',
    subtitle: 'Resposta concluída. Pronto para continuar.',
    primary: [218, 216, 224],     // prata marfim
    secondary: [122, 118, 134],   // grafite suave
    coreRim: [252, 248, 244],     // pérola pura
    hex: '#dad8e0',
    speed: 0.16,
    swirl: 0.25,
    rays: 0.0,
    flare: 0.0,
    constellation: 0.0,
    rings: 0.72,
    questionMark: 0.0,
    particleCount: 95,
    nebulaIntensity: 0.38,
    pulseAmp: 0.008,
  },
};

export const ORBITAL_STATE_ORDER = [
  'normal',
  'pesquisando',
  'duvida',
  'pensando',
  'explicando',
  'conectando',
  'inspirando',
  'sintetizando',
  'concluido',
];

/**
 * Converte o estado real da sessão da Ágora no estado visual orbital.
 */
export function resolveOrbitalState({
  state,
  isSearching = false,
  hasDoubt = false,
  momentaryMood = null,
  previewMood = null,
}) {
  if (previewMood && ORBITAL_STATES[previewMood]) return previewMood;
  if (isSearching) return 'pesquisando';
  if (hasDoubt || state === 'Falha') return 'duvida';
  if (state === 'Processando') return 'pensando';
  if (state === 'Falando') return 'explicando';
  if (state === 'Ouvindo') return 'conectando';
  if (state === 'Pausada') return 'sintetizando';
  if (momentaryMood && ORBITAL_STATES[momentaryMood]) return momentaryMood;
  return 'normal';
}
