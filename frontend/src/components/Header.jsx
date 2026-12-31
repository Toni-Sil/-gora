import React, { useEffect, useRef, useState } from 'react';
import {
  MessageSquare,
  Bookmark,
  BookOpen,
  Settings,
  MoreVertical,
  Play,
  Pause,
  Compass,
  Sparkles,
  User,
} from 'lucide-react';

export default function Header({
  state,
  isPaused,
  activePanel,
  viewMode,
  onTogglePanel,
  onToggleViewMode,
  onPauseResume,
  onOpenNamePrompt,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const onOutside = (event) => {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', onOutside);
    return () => document.removeEventListener('mousedown', onOutside);
  }, []);

  const choose = (action) => {
    setMenuOpen(false);
    action();
  };

  return (
    <header className="app-header">
      <button
        className="wordmark-btn"
        onClick={() => viewMode !== 'presence' && onToggleViewMode('presence')}
        title="Voltar ao Modo Presença"
      >
        <span className="wordmark">ÁGORA</span>
      </button>

      <nav className="header-rail" aria-label="Navegação principal">
        <button
          className={`rail-btn ${activePanel === 'transcript' ? 'active' : ''}`}
          onClick={() => onTogglePanel('transcript')}
          title="Abrir conversa"
        >
          <MessageSquare size={14} />
          <span>Conversa</span>
        </button>

        <button
          className={`rail-btn ${activePanel === 'memories' ? 'active' : ''}`}
          onClick={() => onTogglePanel('memories')}
          title="Abrir memórias"
        >
          <Bookmark size={14} />
          <span>Memórias</span>
        </button>

        {/* Botão Retomar aparece apenas quando a conversa está pausada */}
        {isPaused && (
          <button
            className="rail-btn resume-pill"
            onClick={onPauseResume}
            title="Retomar conversa"
          >
            <Play size={13} />
            <span>Retomar</span>
          </button>
        )}

        {/* Menu secundário discreto */}
        <div className="menu-wrapper" ref={menuRef}>
          <button
            className={`rail-btn icon-only ${menuOpen ? 'active' : ''}`}
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-label="Mais opções"
            aria-expanded={menuOpen}
          >
            <MoreVertical size={15} />
          </button>

          {menuOpen && (
            <div className="glass-menu" role="menu">
              <button
                className="glass-menu-item"
                onClick={() =>
                  choose(() =>
                    onToggleViewMode(viewMode === 'presence' ? 'explore' : 'presence')
                  )
                }
                role="menuitem"
              >
                {viewMode === 'presence' ? <Compass size={14} /> : <Sparkles size={14} />}
                <span>
                  {viewMode === 'presence' ? 'Modo Exploração' : 'Modo Presença'}
                </span>
              </button>

              <button
                className="glass-menu-item"
                onClick={() => choose(() => onTogglePanel('library'))}
                role="menuitem"
              >
                <BookOpen size={14} />
                <span>Acervo &amp; Fontes</span>
              </button>

              <button
                className="glass-menu-item"
                onClick={() => choose(() => onTogglePanel('settings'))}
                role="menuitem"
              >
                <Settings size={14} />
                <span>Ajustes &amp; Voz</span>
              </button>

              <div className="glass-menu-divider" />

              <button
                className="glass-menu-item"
                onClick={() => choose(onOpenNamePrompt)}
                role="menuitem"
              >
                <User size={14} />
                <span>Identidade</span>
              </button>

              {!isPaused && state !== 'Iniciando' && (
                <button
                  className="glass-menu-item"
                  onClick={() => choose(onPauseResume)}
                  role="menuitem"
                >
                  <Pause size={14} />
                  <span>Pausar conversa</span>
                </button>
              )}
            </div>
          )}
        </div>
      </nav>
    </header>
  );
}
