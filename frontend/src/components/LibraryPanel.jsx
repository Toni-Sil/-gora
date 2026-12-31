import React, { useState, useEffect } from 'react';
import { X, Book, Globe, Upload, Trash2, FileText, AlertTriangle, ExternalLink, ShieldCheck } from 'lucide-react';

export default function LibraryPanel({
  onClose,
  interlocutor,
  currentTurnId,
  apiBase = '',
}) {
  const [activeTab, setActiveTab] = useState('library'); // 'library' | 'sources'
  const [documents, setDocuments] = useState([]);
  const [sourcesData, setSourcesData] = useState({ sources: [], book_excerpts: [] });
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [uploadSuccess, setUploadSuccess] = useState('');

  // Formulário de importação
  const [title, setTitle] = useState('');
  const [author, setAuthor] = useState('');
  const [edition, setEdition] = useState('');
  const [isPrivate, setIsPrivate] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);

  const fetchDocuments = async () => {
    try {
      const res = await fetch(`${apiBase}/api/library/documents`);
      const data = await res.json();
      if (data.documents) setDocuments(data.documents);
    } catch { /* silencioso */ }
  };

  const fetchTurnSources = async () => {
    if (!currentTurnId) return;
    try {
      const res = await fetch(`${apiBase}/api/search/sources?turn_id=${currentTurnId}`);
      const data = await res.json();
      if (data) setSourcesData(data);
    } catch { /* silencioso */ }
  };

  useEffect(() => {
    fetchDocuments();
    fetchTurnSources();
  }, [currentTurnId, interlocutor]);

  const handleImport = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setUploadError('Selecione um arquivo PDF.');
      return;
    }
    setUploading(true);
    setUploadError('');
    setUploadSuccess('');

    const formData = new FormData();
    formData.append('file', selectedFile);
    if (title.trim()) formData.append('title', title.trim());
    if (author.trim()) formData.append('author', author.trim());
    if (edition.trim()) formData.append('edition', edition.trim());
    formData.append('access_scope', isPrivate && interlocutor !== 'Visitante' ? interlocutor : 'compartilhado');

    try {
      const res = await fetch(`${apiBase}/api/library/import`, {
        method: 'POST',
        body: formData,
      });
      const data = await res.json();
      if (res.ok) {
        setUploadSuccess(`Obra "${data.document.title}" incorporada ao acervo permanente!`);
        setSelectedFile(null);
        setTitle('');
        setAuthor('');
        setEdition('');
        setIsPrivate(false);
        fetchDocuments();
      } else {
        setUploadError(data.detail || 'Falha ao importar PDF.');
      }
    } catch {
      setUploadError('Erro de conexão ao enviar o arquivo.');
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (docId) => {
    try {
      const res = await fetch(`${apiBase}/api/library/documents/${docId}`, { method: 'DELETE' });
      if (res.ok) fetchDocuments();
    } catch { /* silencioso */ }
  };

  return (
    <aside className="side-panel" style={{ width: '420px' }}>
      <div className="side-panel-header">
        <h3 style={{ fontSize: '14px', letterSpacing: '1px', fontWeight: 600 }}>
          CONHECIMENTO & ACERVO PERMANENTE
        </h3>
        <button className="panel-close-btn" onClick={onClose} aria-label="Fechar">
          <X size={18} />
        </button>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '8px', marginBottom: '16px', borderBottom: '1px solid #1c3c4a', paddingBottom: '8px' }}>
        <button
          className="rail-btn"
          style={{
            flex: 1,
            justifyContent: 'center',
            borderColor: activeTab === 'library' ? '#54cee6' : '#1c3c4a',
            color: activeTab === 'library' ? '#54cee6' : 'var(--muted)',
          }}
          onClick={() => setActiveTab('library')}
        >
          <Book size={14} />
          <span>Biblioteca de PDFs</span>
        </button>
        <button
          className="rail-btn"
          style={{
            flex: 1,
            justifyContent: 'center',
            borderColor: activeTab === 'sources' ? '#54cee6' : '#1c3c4a',
            color: activeTab === 'sources' ? '#54cee6' : 'var(--muted)',
          }}
          onClick={() => {
            setActiveTab('sources');
            fetchTurnSources();
          }}
        >
          <Globe size={14} />
          <span>Fontes do Turno</span>
        </button>
      </div>

      {/* Aba de Biblioteca de PDFs */}
      {activeTab === 'library' && (
        <div style={{ display: 'flex', flexDirection: 'column', flex: 1, overflowY: 'auto' }}>
          <p style={{ fontSize: '12px', color: 'var(--muted)', marginBottom: '12px', lineHeight: 1.4 }}>
            Obras adicionadas permanecem no computador perpetuamente (imunes à regra dos 10 dias de conversas).
          </p>

          {/* Formulário de Upload */}
          <form
            onSubmit={handleImport}
            style={{
              background: '#07161f',
              border: '1px solid #1c3c4a',
              borderRadius: '6px',
              padding: '12px',
              marginBottom: '16px',
            }}
          >
            <div style={{ fontSize: '11px', color: '#54cee6', fontWeight: 600, marginBottom: '8px' }}>
              INCORPORAR NOVO PDF AO ACERVO
            </div>

            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setSelectedFile(e.target.files[0] || null)}
              style={{ fontSize: '11px', color: 'var(--muted)', marginBottom: '8px', width: '100%' }}
            />

            <input
              type="text"
              placeholder="Título da obra (opcional)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              style={{
                width: '100%',
                padding: '6px 8px',
                background: '#091a23',
                border: '1px solid #1c3c4a',
                color: '#fff',
                borderRadius: '4px',
                fontSize: '12px',
                outline: 'none',
                marginBottom: '6px',
              }}
            />

            <div style={{ display: 'flex', gap: '6px', marginBottom: '8px' }}>
              <input
                type="text"
                placeholder="Autor (ex: Platão)"
                value={author}
                onChange={(e) => setAuthor(e.target.value)}
                style={{
                  flex: 1,
                  padding: '6px 8px',
                  background: '#091a23',
                  border: '1px solid #1c3c4a',
                  color: '#fff',
                  borderRadius: '4px',
                  fontSize: '12px',
                  outline: 'none',
                }}
              />
              <input
                type="text"
                placeholder="Edição / Tradução"
                value={edition}
                onChange={(e) => setEdition(e.target.value)}
                style={{
                  flex: 1,
                  padding: '6px 8px',
                  background: '#091a23',
                  border: '1px solid #1c3c4a',
                  color: '#fff',
                  borderRadius: '4px',
                  fontSize: '12px',
                  outline: 'none',
                }}
              />
            </div>

            {interlocutor !== 'Visitante' && (
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11px', color: 'var(--muted)', marginBottom: '10px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={isPrivate}
                  onChange={(e) => setIsPrivate(e.target.checked)}
                />
                <span>Restrito ao meu perfil ({interlocutor})</span>
              </label>
            )}

            {uploadError && <p style={{ color: '#ff7675', fontSize: '11px', marginBottom: '6px' }}>{uploadError}</p>}
            {uploadSuccess && <p style={{ color: '#2ecc71', fontSize: '11px', marginBottom: '6px' }}>{uploadSuccess}</p>}

            <button
              type="submit"
              className="rail-btn"
              disabled={uploading}
              style={{ width: '100%', justifyContent: 'center', borderColor: '#54cee6', color: '#54cee6' }}
            >
              <Upload size={13} />
              <span>{uploading ? 'Indexando trechos...' : 'Incorporar Obra'}</span>
            </button>
          </form>

          {/* Lista de Documentos */}
          <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ fontSize: '11px', color: '#54cee6', fontWeight: 600, marginBottom: '4px' }}>
              OBRAS NO ACERVO ({documents.length})
            </div>
            {documents.length === 0 ? (
              <p style={{ color: 'var(--muted)', fontSize: '12px', textAlign: 'center', marginTop: '20px' }}>
                Nenhum livro no catálogo ainda.
              </p>
            ) : (
              documents.map((doc) => (
                <div
                  key={doc.id}
                  style={{
                    background: '#091a23',
                    border: '1px solid #1c3c4a',
                    borderRadius: '6px',
                    padding: '10px',
                    fontSize: '12px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                    <div>
                      <div style={{ fontWeight: 600, color: '#e0f8ff' }}>{doc.title}</div>
                      <div style={{ fontSize: '11px', color: 'var(--muted)' }}>
                        {doc.author} · {doc.edition}
                      </div>
                    </div>
                    <button
                      onClick={() => handleDelete(doc.id)}
                      style={{ background: 'none', border: 'none', color: '#ff7675', cursor: 'pointer' }}
                      title="Excluir do acervo (mantém arquivo original no computador)"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>

                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginTop: '8px' }}>
                    <span style={{ fontSize: '9px', background: '#07161f', color: '#54cee6', padding: '1px 5px', borderRadius: '3px' }}>
                      {doc.page_count} pág(s)
                    </span>
                    {doc.is_scanned ? (
                      <span style={{ fontSize: '9px', background: 'rgba(230, 126, 34, 0.2)', color: '#f39c12', padding: '1px 5px', borderRadius: '3px', display: 'flex', alignItems: 'center', gap: '3px' }}>
                        <AlertTriangle size={9} /> Escaneado (Requer OCR)
                      </span>
                    ) : (
                      <span style={{ fontSize: '9px', background: 'rgba(46, 204, 113, 0.2)', color: '#2ecc71', padding: '1px 5px', borderRadius: '3px' }}>
                        Texto Indexado
                      </span>
                    )}
                    {doc.access_scope !== 'compartilhado' && (
                      <span style={{ fontSize: '9px', background: 'rgba(155, 89, 182, 0.2)', color: '#9b59b6', padding: '1px 5px', borderRadius: '3px' }}>
                        Privado: {doc.access_scope}
                      </span>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Aba de Fontes do Turno Atual */}
      {activeTab === 'sources' && (
        <div style={{ display: 'flex', flexDirection: 'column', flex: 1, overflowY: 'auto' }}>
          <p style={{ fontSize: '12px', color: 'var(--muted)', marginBottom: '12px', lineHeight: 1.4 }}>
            Fontes externas e trechos do acervo consultados no turno atual (sob demanda, sem leitura de links na voz).
          </p>

          {/* Trechos de Livros */}
          {sourcesData.book_excerpts && sourcesData.book_excerpts.length > 0 && (
            <div style={{ marginBottom: '16px' }}>
              <div style={{ fontSize: '11px', color: '#54cee6', fontWeight: 600, marginBottom: '6px' }}>
                PASSAGENS DO ACERVO BIBLIOGRÁFICO
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {sourcesData.book_excerpts.map((b, i) => (
                  <div key={i} style={{ background: '#091a23', border: '1px solid #1c3c4a', borderRadius: '6px', padding: '10px' }}>
                    <div style={{ fontWeight: 600, color: '#e0f8ff', fontSize: '12px' }}>
                      {b.author} — <em>{b.title}</em>
                    </div>
                    <div style={{ fontSize: '10px', color: '#54cee6', margin: '2px 0 6px 0' }}>
                      Página física {b.page_physical} {b.edition ? `(${b.edition})` : ''}
                    </div>
                    <p style={{ fontSize: '11px', color: '#b0d8e4', fontStyle: 'italic', margin: 0 }}>
                      "{b.content}"
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Fontes Web / Vídeos */}
          {sourcesData.sources && sourcesData.sources.length > 0 ? (
            <div>
              <div style={{ fontSize: '11px', color: '#54cee6', fontWeight: 600, marginBottom: '6px' }}>
                FONTES DA INTERNET & VÍDEOS
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {sourcesData.sources.map((s, i) => (
                  <div key={i} style={{ background: '#091a23', border: '1px solid #1c3c4a', borderRadius: '6px', padding: '10px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span style={{ fontWeight: 600, color: '#e0f8ff', fontSize: '12px' }}>{s.title}</span>
                      <span style={{ fontSize: '9px', textTransform: 'uppercase', background: '#07161f', color: '#54cee6', padding: '1px 5px', borderRadius: '3px' }}>
                        {s.source_type}
                      </span>
                    </div>

                    {s.author_channel && (
                      <div style={{ fontSize: '10px', color: 'var(--muted)', marginTop: '2px' }}>
                        Autor/Canal: {s.author_channel} {s.date ? `· ${s.date}` : ''}
                      </div>
                    )}

                    <p style={{ fontSize: '11px', color: '#b0d8e4', margin: '6px 0' }}>{s.snippet}</p>

                    {s.coverage_note && (
                      <div style={{ fontSize: '10px', color: '#f39c12', background: 'rgba(230, 126, 34, 0.1)', padding: '4px 6px', borderRadius: '4px', marginBottom: '6px' }}>
                        ⚠️ {s.coverage_note}
                      </div>
                    )}

                    {s.url && (
                      <a
                        href={s.url}
                        target="_blank"
                        rel="noreferrer"
                        style={{ fontSize: '10px', color: '#54cee6', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '3px' }}
                      >
                        <span>Abrir referência</span>
                        <ExternalLink size={10} />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            !sourcesData.book_excerpts?.length && (
              <p style={{ color: 'var(--muted)', fontSize: '12px', textAlign: 'center', marginTop: '20px' }}>
                Nenhuma fonte externa consultada no turno mais recente.
              </p>
            )
          )}
        </div>
      )}
    </aside>
  );
}

