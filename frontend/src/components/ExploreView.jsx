import React, { useEffect, useState } from 'react';
import { Bookmark, BookOpen, MessageSquare, Sparkles } from 'lucide-react';
import Reactor from './Reactor';

export default function ExploreView({
  mood,
  isVoiceActive,
  reducedMotion,
  interlocutor,
  memories = [],
  messages = [],
  apiBase,
  onBackToPresence,
  onOpenPanel,
}) {
  const [documents, setDocuments] = useState([]);

  useEffect(() => {
    fetch(`${apiBase}/api/library/documents`)
      .then((r) => (r.ok ? r.json() : { documents: [] }))
      .then((d) => setDocuments(d.documents || []))
      .catch(() => setDocuments([]));
  }, [apiBase]);

  const recentMessages = messages.slice(-6).reverse();
  const pinnedMemories = memories.slice(0, 6);

  return (
    <section className="explore-shell" aria-label="Modo Exploração">
      <div className="explore-hero">
        <Reactor
          mood={mood}
          isVoiceActive={isVoiceActive}
          reducedMotion={reducedMotion}
          compact
        />
        <div className="explore-hero-text">
          <span className="explore-eyebrow">MODO EXPLORAÇÃO</span>
          <h2>{interlocutor !== 'Visitante' ? `Mapa de ideias de ${interlocutor}` : 'Espaço de exploração'}</h2>
          <p>Memórias, obras de referência e trechos recentes em um só lugar.</p>
        </div>
        <button className="btn-secondary" onClick={onBackToPresence}>
          <Sparkles size={14} />
          <span>Voltar à Presença</span>
        </button>
      </div>

      <div className="explore-grid">
        <article className="explore-card">
          <header>
            <Bookmark size={14} />
            <h3>Memórias</h3>
            <button onClick={() => onOpenPanel('memories')}>Gerenciar</button>
          </header>
          {pinnedMemories.length > 0 ? (
            <ul>
              {pinnedMemories.map((m) => (
                <li key={m.id}>
                  <span className="explore-tag">{m.category || 'geral'}</span>
                  <p>{m.content}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="explore-empty">Nenhuma memória registrada para este perfil ainda.</p>
          )}
        </article>

        <article className="explore-card">
          <header>
            <BookOpen size={14} />
            <h3>Acervo &amp; Referências</h3>
            <button onClick={() => onOpenPanel('library')}>Abrir acervo</button>
          </header>
          {documents.length > 0 ? (
            <ul>
              {documents.slice(0, 6).map((doc) => (
                <li key={doc.id}>
                  <span className="explore-tag">{doc.author || 'Obra'}</span>
                  <p>{doc.title}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="explore-empty">Nenhuma obra importada. Adicione PDFs no Acervo.</p>
          )}
        </article>

        <article className="explore-card">
          <header>
            <MessageSquare size={14} />
            <h3>Diálogo Recente</h3>
            <button onClick={() => onOpenPanel('transcript')}>Ver tudo</button>
          </header>
          {recentMessages.length > 0 ? (
            <ul>
              {recentMessages.map((msg, idx) => (
                <li key={msg.id || idx}>
                  <span className="explore-tag">{msg.role === 'user' ? 'Você' : 'Ágora'}</span>
                  <p className="explore-clamp">{msg.content}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="explore-empty">Inicie uma conversa no Modo Presença para registrar tópicos.</p>
          )}
        </article>
      </div>
    </section>
  );
}
