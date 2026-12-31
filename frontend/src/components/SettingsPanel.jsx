import React, { useEffect, useState } from 'react';
import { X, ShieldCheck, Database, Cpu, Mic, Trash2, CheckCircle2, Zap, BarChart2 } from 'lucide-react';
import { recordWavSample } from '../utils/wavRecorder';

const API_BASE = 'http://127.0.0.1:8000';

export default function SettingsPanel({
  onClose,
  voiceEnabled,
  onToggleVoice,
  reducedMotion,
  onToggleMotion,
  status,
  provider = 'mock',
  model = 'mock',
  consumption = null,
}) {
  const isReal = provider !== 'mock';
  const totalTokens = consumption
    ? (consumption.total_prompt_tokens || 0) + (consumption.total_completion_tokens || 0)
    : 0;

  // Estado do reconhecimento vocal local (E6 / 5-A)
  const [voiceStatus, setVoiceStatus] = useState(null);
  const [enrolledProfiles, setEnrolledProfiles] = useState([]);
  const [profileName, setProfileName] = useState('');
  const [consent, setConsent] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [voiceFeedback, setVoiceFeedback] = useState(null);

  const loadVoiceData = async () => {
    try {
      const [stRes, pfRes] = await Promise.all([
        fetch(`${API_BASE}/api/voice/status`),
        fetch(`${API_BASE}/api/voice/profiles`),
      ]);
      if (stRes.ok) setVoiceStatus(await stRes.json());
      if (pfRes.ok) {
        const data = await pfRes.json();
        setEnrolledProfiles(data.profiles || []);
      }
    } catch {
      // Backend offline ou ainda iniciando
    }
  };

  useEffect(() => {
    loadVoiceData();
  }, []);

  const handleEnrollVoice = async () => {
    const clean = profileName.trim();
    if (!clean || clean.toLowerCase() === 'visitante') {
      setVoiceFeedback({ type: 'error', text: 'Informe um nome de perfil válido (não Visitante).' });
      return;
    }
    if (!consent) {
      setVoiceFeedback({ type: 'error', text: 'Confirme a adesão explícita antes de gravar a referência vocal.' });
      return;
    }
    setIsRecording(true);
    setVoiceFeedback({ type: 'info', text: 'Gravando amostra por 6 segundos... fale naturalmente.' });
    try {
      const wavBlob = await recordWavSample(6000, 16000);
      setVoiceFeedback({ type: 'info', text: 'Processando assinatura vocal localmente (ECAPA-TDNN)...' });
      const form = new FormData();
      form.append('file', wavBlob, 'enroll.wav');
      form.append('profile_name', clean);
      form.append('consent_confirmed', 'true');
      const res = await fetch(`${API_BASE}/api/voice/enroll`, { method: 'POST', body: form });
      const data = await res.json();
      if (!res.ok) {
        setVoiceFeedback({ type: 'error', text: data.detail || 'Falha ao cadastrar voz.' });
      } else {
        setVoiceFeedback({ type: 'success', text: `Voz de "${clean}" cadastrada com criptografia local.` });
        setProfileName('');
        setConsent(false);
        await loadVoiceData();
      }
    } catch (err) {
      setVoiceFeedback({ type: 'error', text: err.message || 'Erro ao acessar microfone.' });
    } finally {
      setIsRecording(false);
    }
  };

  const handleVerifyVoice = async () => {
    setIsRecording(true);
    setVoiceFeedback({ type: 'info', text: 'Ouvindo por 4 segundos para testar identificação...' });
    try {
      const wavBlob = await recordWavSample(4000, 16000);
      const form = new FormData();
      form.append('file', wavBlob, 'verify.wav');
      const res = await fetch(`${API_BASE}/api/voice/verify`, { method: 'POST', body: form });
      const data = await res.json();
      if (!res.ok) {
        setVoiceFeedback({ type: 'error', text: data.detail || 'Falha na verificação.' });
      } else {
        setVoiceFeedback({
          type: data.status === 'known' ? 'success' : 'info',
          text: `Resultado: ${data.status.toUpperCase()}${data.profile_name ? ` (${data.profile_name})` : ''} · score ${data.score ?? 0} — ${data.reason}`,
        });
      }
    } catch (err) {
      setVoiceFeedback({ type: 'error', text: err.message || 'Erro ao testar voz.' });
    } finally {
      setIsRecording(false);
    }
  };

  const handleDeleteVoice = async (name) => {
    try {
      const res = await fetch(`${API_BASE}/api/voice/profiles/${encodeURIComponent(name)}`, { method: 'DELETE' });
      if (res.ok) {
        setVoiceFeedback({ type: 'success', text: `Referência vocal de "${name}" excluída e cache invalidado.` });
        await loadVoiceData();
      } else {
        setVoiceFeedback({ type: 'error', text: 'Não foi possível excluir a referência vocal.' });
      }
    } catch {
      setVoiceFeedback({ type: 'error', text: 'Erro de conexão ao excluir referência vocal.' });
    }
  };

  return (
    <aside className="side-panel">
      <div className="side-panel-header">
        <h3 style={{ fontSize: '15px', letterSpacing: '1px', fontWeight: 600 }}>
          AJUSTES &amp; DIAGNÓSTICO
        </h3>
        <button className="panel-close-btn" onClick={onClose} aria-label="Fechar painel de ajustes">
          <X size={18} />
        </button>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '20px' }}>

        {/* Voz e Presença */}
        <section>
          <h4 style={{ fontSize: '12px', color: '#54cee6', letterSpacing: '1.5px', marginBottom: '10px' }}>
            VOZ E REPRODUÇÃO
          </h4>
          <label style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              id="toggle-voz"
              type="checkbox"
              checked={voiceEnabled}
              onChange={(e) => onToggleVoice(e.target.checked)}
            />
            <span>Síntese de voz nas respostas</span>
          </label>
          <p style={{ fontSize: '11px', color: 'var(--muted)', marginTop: '6px' }}>
            Direção vocal aprovada no SDD: Masculina, serena, sóbria e formal.<br />
            A voz utilizada é a do Web Speech API do seu navegador/sistema.
          </p>
        </section>

        {/* Acessibilidade */}
        <section>
          <h4 style={{ fontSize: '12px', color: '#54cee6', letterSpacing: '1.5px', marginBottom: '10px' }}>
            ACESSIBILIDADE
          </h4>
          <label style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              id="toggle-motion"
              type="checkbox"
              checked={reducedMotion}
              onChange={(e) => onToggleMotion(e.target.checked)}
            />
            <span>Reduzir animações do reator</span>
          </label>
        </section>

        {/* Consumo da sessão (E2) */}
        {isReal && (
          <section style={{ background: '#091a23', padding: '14px', borderRadius: '8px', border: '1px solid #1c3c4a' }}>
            <h4 style={{ fontSize: '11px', color: 'var(--muted)', letterSpacing: '1.5px', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '6px' }}>
              <BarChart2 size={13} /> CONSUMO DA SESSÃO
            </h4>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--muted)' }}>Tokens enviados (prompt)</span>
                <strong>{consumption?.total_prompt_tokens ?? '—'}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--muted)' }}>Tokens recebidos (completion)</span>
                <strong>{consumption?.total_completion_tokens ?? '—'}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderTop: '1px solid #1c3c4a', paddingTop: '8px', marginTop: '4px' }}>
                <span style={{ color: 'var(--muted)' }}>Total desta sessão</span>
                <strong style={{ color: '#54cee6' }}>{totalTokens} tokens</strong>
              </div>
            </div>
            <p style={{ fontSize: '10px', color: 'var(--muted)', marginTop: '10px', lineHeight: 1.5 }}>
              Estimativa de custo não inclui impostos nem variações de preço da API.
              Sem teto financeiro obrigatório em fase de testes (SDD 9).
            </p>
          </section>
        )}

        {/* Reconhecimento Vocal Local (E6 / 5-A) */}
        <section style={{ background: '#091a23', padding: '14px', borderRadius: '8px', border: '1px solid #1c3c4a' }}>
          <h4 style={{ fontSize: '11px', color: '#54cee6', letterSpacing: '1.5px', marginBottom: '10px', display: 'flex', alignItems: 'center', gap: '6px' }}>
            <Mic size={13} /> RECONHECIMENTO VOCAL (E6 LOCAL)
          </h4>
          <p style={{ fontSize: '11px', color: 'var(--muted)', lineHeight: 1.5, marginBottom: '10px' }}>
            Motor: <strong>{voiceStatus?.engine || 'ECAPA-TDNN'}</strong> ·{' '}
            Proteção: <strong>{(voiceStatus?.encryption || 'dpapi').toUpperCase()}</strong> ·{' '}
            Status:{' '}
            <strong style={{ color: voiceStatus?.available ? '#70ffc7' : '#f1c40f' }}>
              {voiceStatus?.available ? 'Pronto localmente' : 'Instalando / indisponível'}
            </strong>
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '10px' }}>
            <input
              type="text"
              placeholder="Nome do perfil (ex.: Sócrates)"
              value={profileName}
              onChange={(e) => setProfileName(e.target.value)}
              disabled={isRecording}
              style={{
                background: '#051017',
                border: '1px solid #1c3c4a',
                borderRadius: '6px',
                color: '#d9f4fa',
                padding: '7px 10px',
                fontSize: '12px',
              }}
            />
            <label style={{ display: 'flex', alignItems: 'flex-start', gap: '8px', fontSize: '11px', color: 'var(--muted)', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                disabled={isRecording}
              />
              <span>Autorizo salvar minha assinatura vocal cifrada localmente (pode ser apagada a qualquer momento).</span>
            </label>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                onClick={handleEnrollVoice}
                disabled={isRecording}
                style={{
                  flex: 1,
                  padding: '7px 10px',
                  fontSize: '11px',
                  borderRadius: '6px',
                  border: '1px solid #54cee6',
                  background: isRecording ? '#102d3a' : '#0f3947',
                  color: '#d9f4fa',
                  cursor: isRecording ? 'not-allowed' : 'pointer',
                }}
              >
                {isRecording ? 'Gravando...' : 'Cadastrar voz (6s)'}
              </button>
              <button
                onClick={handleVerifyVoice}
                disabled={isRecording || enrolledProfiles.length === 0}
                style={{
                  padding: '7px 10px',
                  fontSize: '11px',
                  borderRadius: '6px',
                  border: '1px solid #1c3c4a',
                  background: '#0b222d',
                  color: '#9fd8e6',
                  cursor: isRecording || enrolledProfiles.length === 0 ? 'not-allowed' : 'pointer',
                }}
              >
                Testar
              </button>
            </div>
          </div>

          {voiceFeedback && (
            <p style={{
              fontSize: '11px',
              lineHeight: 1.4,
              marginBottom: '10px',
              color: voiceFeedback.type === 'error' ? '#ff8b8b' : voiceFeedback.type === 'success' ? '#70ffc7' : '#9fd8e6',
            }}>
              {voiceFeedback.text}
            </p>
          )}

          {enrolledProfiles.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', borderTop: '1px solid #1c3c4a', paddingTop: '8px' }}>
              {enrolledProfiles.map((p) => (
                <div key={p.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '12px' }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <CheckCircle2 size={12} color="#70ffc7" />
                    <strong>{p.profile_name}</strong>
                    <span style={{ color: 'var(--muted)', fontSize: '10px' }}>
                      ({p.quality_score}% · {p.duration_seconds}s)
                    </span>
                  </span>
                  <button
                    onClick={() => handleDeleteVoice(p.profile_name)}
                    title={`Excluir voz de ${p.profile_name}`}
                    style={{ background: 'transparent', border: 'none', color: '#ff8b8b', cursor: 'pointer', padding: '2px' }}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p style={{ fontSize: '11px', color: 'var(--muted)' }}>
              Nenhum perfil com referência vocal cadastrada. Visitantes conversam sem persistência biométrica.
            </p>
          )}
          <p style={{ fontSize: '10px', color: 'var(--muted)', marginTop: '8px', lineHeight: 1.4 }}>
            A voz reconhecida não substitui o PIN para lembranças reservadas (ID10).
          </p>
        </section>

        {/* Estado do sistema */}
        <section style={{ background: '#091a23', padding: '14px', borderRadius: '8px', border: '1px solid #1c3c4a' }}>
          <h4 style={{ fontSize: '11px', color: 'var(--muted)', letterSpacing: '1.5px', marginBottom: '12px' }}>
            ESTADO DO SISTEMA (E6)
          </h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '12px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Cpu size={14} color="#54cee6" />
              <span>Backend: <strong>{status ? 'Conectado (localhost:8000)' : 'Desconectado'}</strong></span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Database size={14} color="#54cee6" />
              <span>Persistência: <strong>SQLite (Modo WAL)</strong></span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Zap size={14} color={isReal ? '#70ffc7' : '#f1c40f'} />
              <span>
                Modelo: <strong style={{ color: isReal ? '#70ffc7' : '#f1c40f' }}>
                  {isReal ? model : 'Demonstração (mock)'}
                </strong>
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <ShieldCheck size={14} color="#54cee6" />
              <span>Provedor: <strong>{provider}</strong></span>
            </div>
          </div>
        </section>

        {/* Privacidade */}
        <section style={{ borderTop: '1px solid #1c3c4a', paddingTop: '16px' }}>
          <h4 style={{ fontSize: '12px', color: '#d9f4fa', marginBottom: '8px' }}>
            Privacidade &amp; Segurança
          </h4>
          <p style={{ fontSize: '12px', color: 'var(--muted)', lineHeight: 1.6 }}>
            Nenhuma credencial, gravação ou histórico pessoal é publicado no repositório.
            Dados ficam exclusivamente no banco SQLite local do seu computador.
            {isReal && ' Mensagens são enviadas à API OpenAI para geração de resposta.'}
          </p>
        </section>
      </div>
    </aside>
  );
}
