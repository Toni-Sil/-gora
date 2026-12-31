import React, { useState } from 'react';
import { Send, X } from 'lucide-react';

export default function Composer({ onSend, onClose }) {
  const [text, setText] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    onSend(text.trim());
    setText('');
    onClose();
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const topics = [
    "Às vezes parece que vivo só para trabalhar.",
    "A liberdade individual deve ter limites?",
    "É possível ter fé e ainda questionar?"
  ];

  return (
    <div className="composer-overlay">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
        <span style={{ fontSize: '11px', color: '#6893a2', letterSpacing: '1px' }}>
          ENTRADA MANUAL POR TEXTO
        </span>
        <button onClick={onClose} style={{ background: 'none', border: 'none', color: 'var(--muted)', cursor: 'pointer' }}>
          <X size={16} />
        </button>
      </div>

      <div style={{ display: 'flex', gap: '8px', marginBottom: '10px', flexWrap: 'wrap' }}>
        {topics.map((t, idx) => (
          <button
            key={idx}
            type="button"
            className="rail-btn"
            style={{ fontSize: '11px', padding: '4px 10px' }}
            onClick={() => setText(t)}
          >
            {t.slice(0, 30)}...
          </button>
        ))}
      </div>

      <textarea
        className="composer-input"
        placeholder="Escreva sua ideia, reflexão ou questionamento... (Enter envia, Shift+Enter quebra linha)"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
        autoFocus
      />

      <div className="composer-controls">
        <span style={{ fontSize: '11px', color: 'var(--muted)' }}>
          Alternativa por texto garantida em todos os estados do sistema (RF05)
        </span>
        <button
          className="btn-primary"
          style={{ padding: '7px 18px', display: 'flex', alignItems: 'center', gap: '6px' }}
          onClick={handleSubmit}
        >
          <Send size={13} />
          <span>Enviar</span>
        </button>
      </div>
    </div>
  );
}
