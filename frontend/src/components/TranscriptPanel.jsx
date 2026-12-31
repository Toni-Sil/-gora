import React from 'react';
import { X, BookmarkPlus } from 'lucide-react';

export default function TranscriptPanel({ messages, onClose, onSaveMemory }) {
  return (
    <aside className="transcript-panel">
      <div className="transcript-header">
        <h3 style={{ fontSize: '15px', letterSpacing: '1px', fontWeight: 600 }}>
          TRANSCRIÇÃO · SESSÃO ATIVA
        </h3>
        <button className="panel-close-btn" onClick={onClose} aria-label="Fechar">
          <X size={18} />
        </button>
      </div>

      <div className="transcript-list">
        {messages.length === 0 ? (
          <p style={{ color: 'var(--muted)', fontSize: '13px', textAlign: 'center', marginTop: '40px' }}>
            Nenhuma mensagem trocada ainda nesta sessão.
          </p>
        ) : (
          messages.map((m, idx) => (
            <div key={m.id || idx} className={`message-card ${m.role}`}>
              <div className="message-author">
                {m.role === 'user' ? 'VOCÊ' : 'ÁGORA · DEMO'}
              </div>
              <div className="message-text">{m.content}</div>
              {m.role === 'assistant' && (
                <button
                  className="save-memory-btn"
                  onClick={() => onSaveMemory(m.content)}
                  title="Salvar este trecho nas memórias de longo prazo"
                >
                  <BookmarkPlus size={12} />
                  <span>Guardar trecho</span>
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
