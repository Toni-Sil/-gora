import React, { useState } from 'react';
import { X, Trash2, Download, Plus, Lock, Unlock, Pin, Clock, Shield } from 'lucide-react';

export default function MemoriesPanel({
  memories,
  interlocutor,
  hasPin,
  pinUnlocked,
  onClose,
  onDeleteMemory,
  onAddMemory,
  onUnlockPin,
  onLockPin,
  onSetPin,
}) {
  const [newContent, setNewContent] = useState('');
  const [category, setCategory] = useState('geral');
  const [isPinned, setIsPinned] = useState(false);
  const [isPrivate, setIsPrivate] = useState(false);

  // Estados de PIN
  const [pinInput, setPinInput] = useState('');
  const [pinError, setPinError] = useState('');
  const [showPinModal, setShowPinModal] = useState(false);
  const [isConfiguringPin, setIsConfiguringPin] = useState(false);

  const isVisitor = !interlocutor || interlocutor === 'Visitante';

  const handleAdd = (e) => {
    e.preventDefault();
    if (!newContent.trim()) return;
    onAddMemory(newContent.trim(), category, isPinned, isPrivate);
    setNewContent('');
    setIsPinned(false);
    setIsPrivate(false);
  };

  const handlePinSubmit = async (e) => {
    e.preventDefault();
    setPinError('');
    if (!pinInput.trim() || pinInput.trim().length < 4) {
      setPinError('O PIN deve conter entre 4 e 8 dígitos numéricos.');
      return;
    }

    if (isConfiguringPin) {
      const res = await onSetPin(pinInput.trim());
      if (res.success) {
        setPinInput('');
        setShowPinModal(false);
        setIsConfiguringPin(false);
      } else {
        setPinError(res.message);
      }
    } else {
      const res = await onUnlockPin(pinInput.trim());
      if (res.success) {
        setPinInput('');
        setShowPinModal(false);
      } else {
        setPinError(res.message);
      }
    }
  };

  const handleExport = () => {
    const blob = new Blob([JSON.stringify(memories, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `agora-memorias-${(interlocutor || 'perfil').toLowerCase()}-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <aside className="side-panel">
      <div className="side-panel-header">
        <h3 style={{ fontSize: '14px', letterSpacing: '1px', fontWeight: 600 }}>
          MEMÓRIAS · {interlocutor ? interlocutor.toUpperCase() : 'BASE LOCAL'}
        </h3>
        <button className="panel-close-btn" onClick={onClose} aria-label="Fechar">
          <X size={18} />
        </button>
      </div>

      {/* Faixa de Segurança de PIN */}
      <div
        style={{
          background: '#07161f',
          border: '1px solid #1c3c4a',
          borderRadius: '6px',
          padding: '10px 12px',
          marginBottom: '16px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '8px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Shield size={16} color={pinUnlocked ? '#2ecc71' : '#54cee6'} />
          <div style={{ fontSize: '12px' }}>
            {isVisitor ? (
              <span style={{ color: 'var(--muted)' }}>Modo Visitante (sem PIN ou dados reservados)</span>
            ) : pinUnlocked ? (
              <span style={{ color: '#2ecc71', fontWeight: 500 }}>Lembranças reservadas liberadas</span>
            ) : hasPin ? (
              <span style={{ color: '#e0f8ff' }}>Lembranças reservadas protegidas por PIN</span>
            ) : (
              <span style={{ color: 'var(--muted)' }}>Nenhum PIN local cadastrado</span>
            )}
          </div>
        </div>

        {!isVisitor && (
          <div>
            {pinUnlocked ? (
              <button
                type="button"
                className="rail-btn"
                style={{ padding: '3px 8px', fontSize: '11px' }}
                onClick={onLockPin}
                title="Bloquear lembranças reservadas na sessão ativa"
              >
                <Lock size={12} />
                <span>Bloquear</span>
              </button>
            ) : hasPin ? (
              <button
                type="button"
                className="rail-btn"
                style={{ padding: '3px 8px', fontSize: '11px' }}
                onClick={() => {
                  setIsConfiguringPin(false);
                  setPinError('');
                  setShowPinModal(true);
                }}
              >
                <Unlock size={12} />
                <span>Digitar PIN</span>
              </button>
            ) : (
              <button
                type="button"
                className="rail-btn"
                style={{ padding: '3px 8px', fontSize: '11px' }}
                onClick={() => {
                  setIsConfiguringPin(true);
                  setPinError('');
                  setShowPinModal(true);
                }}
              >
                <Plus size={12} />
                <span>Criar PIN</span>
              </button>
            )}
          </div>
        )}
      </div>

      {/* Modal/Formulário inline de PIN */}
      {showPinModal && (
        <form
          onSubmit={handlePinSubmit}
          style={{
            background: '#0a1d27',
            border: '1px solid #54cee6',
            borderRadius: '6px',
            padding: '12px',
            marginBottom: '16px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
            <span style={{ fontSize: '12px', color: '#54cee6', fontWeight: 600 }}>
              {isConfiguringPin ? 'CADASTRAR PIN LOCAL (4-8 dígitos)' : 'DESBLOQUEAR LEMBRANÇAS RESERVADAS'}
            </span>
            <button
              type="button"
              onClick={() => setShowPinModal(false)}
              style={{ background: 'none', border: 'none', color: 'var(--muted)', cursor: 'pointer' }}
            >
              <X size={14} />
            </button>
          </div>
          <input
            type="password"
            maxLength={8}
            autoFocus
            value={pinInput}
            onChange={(e) => setPinInput(e.target.value.replace(/\D/g, ''))}
            placeholder="Digite o PIN numérico..."
            style={{
              width: '100%',
              padding: '8px 10px',
              background: '#051118',
              border: '1px solid #1c3c4a',
              color: '#fff',
              borderRadius: '4px',
              fontSize: '13px',
              letterSpacing: '3px',
              outline: 'none',
              marginBottom: '6px',
            }}
          />
          {pinError && (
            <p style={{ color: '#ff7675', fontSize: '11px', marginBottom: '8px', lineHeight: 1.3 }}>
              {pinError}
            </p>
          )}
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
            <button
              type="button"
              className="rail-btn"
              style={{ padding: '4px 10px', fontSize: '11px' }}
              onClick={() => setShowPinModal(false)}
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="rail-btn"
              style={{ padding: '4px 12px', fontSize: '11px', borderColor: '#54cee6', color: '#54cee6' }}
            >
              {isConfiguringPin ? 'Salvar PIN' : 'Confirmar'}
            </button>
          </div>
        </form>
      )}

      {/* Formulário para adicionar nova nota */}
      <form onSubmit={handleAdd} style={{ marginBottom: '16px' }}>
        <input
          type="text"
          value={newContent}
          onChange={(e) => setNewContent(e.target.value)}
          placeholder={isVisitor ? 'Adicione uma nota efêmera...' : 'Adicionar ideia, premissa ou reflexão...'}
          style={{
            width: '100%',
            padding: '10px 12px',
            background: '#091a23',
            border: '1px solid #1c3c4a',
            color: '#fff',
            borderRadius: '6px',
            fontSize: '13px',
            outline: 'none',
            marginBottom: '8px',
          }}
        />
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            style={{
              background: '#091a23',
              color: 'var(--muted)',
              border: '1px solid #1c3c4a',
              borderRadius: '4px',
              padding: '4px 8px',
              fontSize: '12px',
            }}
          >
            <option value="geral">Geral</option>
            <option value="filosofia">Filosofia</option>
            <option value="politica">Política</option>
            <option value="religiao">Religião</option>
            <option value="reflexao">Reflexão Íntima</option>
          </select>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '11px', color: 'var(--muted)' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={isPinned}
                onChange={(e) => setIsPinned(e.target.checked)}
              />
              <span>Fixar (sem expirar)</span>
            </label>

            {!isVisitor && (
              <label style={{ display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={isPrivate}
                  onChange={(e) => setIsPrivate(e.target.checked)}
                />
                <span>Privada (PIN)</span>
              </label>
            )}
          </div>

          <button type="submit" className="rail-btn" style={{ padding: '4px 12px' }}>
            <Plus size={13} />
            <span>Salvar</span>
          </button>
        </div>
      </form>

      {/* Lista de memórias */}
      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '10px' }}>
        {memories.length === 0 ? (
          <p style={{ color: 'var(--muted)', fontSize: '13px', textAlign: 'center', marginTop: '30px' }}>
            {isVisitor
              ? 'Visitantes não possuem memórias persistentes gravadas.'
              : 'Nenhuma memória ativa para este perfil.'}
          </p>
        ) : (
          memories.map((m) => (
            <div
              key={m.id}
              style={{
                background: '#091a23',
                border: m.is_private ? '1px solid #e17055' : m.is_pinned ? '1px solid #54cee6' : '1px solid #1c3c4a',
                borderRadius: '6px',
                padding: '12px',
                position: 'relative',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span style={{ fontSize: '10px', textTransform: 'uppercase', color: '#54cee6', letterSpacing: '1px' }}>
                    {m.category || 'Geral'}
                  </span>
                  {m.is_private && (
                    <span
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '2px',
                        fontSize: '9px',
                        background: 'rgba(225, 112, 85, 0.2)',
                        color: '#fab1a0',
                        padding: '1px 5px',
                        borderRadius: '3px',
                      }}
                    >
                      <Lock size={9} /> Reservada
                    </span>
                  )}
                  {m.is_pinned && (
                    <span
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '2px',
                        fontSize: '9px',
                        background: 'rgba(84, 206, 230, 0.2)',
                        color: '#54cee6',
                        padding: '1px 5px',
                        borderRadius: '3px',
                      }}
                    >
                      <Pin size={9} /> Fixada
                    </span>
                  )}
                  {m.is_summary && (
                    <span
                      style={{
                        fontSize: '9px',
                        background: 'rgba(46, 204, 113, 0.2)',
                        color: '#2ecc71',
                        padding: '1px 5px',
                        borderRadius: '3px',
                      }}
                    >
                      Resumo
                    </span>
                  )}
                </div>
                <button
                  onClick={() => onDeleteMemory(m.id)}
                  style={{ background: 'none', border: 'none', color: '#ff7675', cursor: 'pointer' }}
                  title="Excluir da base local"
                >
                  <Trash2 size={13} />
                </button>
              </div>

              <p style={{ fontSize: '13px', color: '#e0f8ff', lineHeight: 1.5, margin: '4px 0' }}>
                {m.content}
              </p>

              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px', color: 'var(--muted)', marginTop: '8px' }}>
                <span>{new Date(m.created_at).toLocaleDateString('pt-BR')}</span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '3px' }}>
                  {m.expires_at ? (
                    <>
                      <Clock size={10} /> Expira em 10 dias
                    </>
                  ) : (
                    'Permanente'
                  )}
                </span>
              </div>
            </div>
          ))
        )}
      </div>

      <div style={{ paddingTop: '12px', borderTop: '1px solid #1c3c4a', marginTop: '10px' }}>
        <button
          onClick={handleExport}
          className="rail-btn"
          style={{ width: '100%', justifyContent: 'center' }}
          disabled={memories.length === 0}
        >
          <Download size={14} />
          <span>Exportar Memórias (JSON)</span>
        </button>
      </div>
    </aside>
  );
}
