import React, { useState, useEffect, useRef, useCallback } from 'react';
import Header from './components/Header';
import Reactor from './components/Reactor';
import { ORBITAL_STATES, resolveOrbitalState } from './components/orbitalStates';
import ExploreView from './components/ExploreView';
import TranscriptPanel from './components/TranscriptPanel';
import MemoriesPanel from './components/MemoriesPanel';
import LibraryPanel from './components/LibraryPanel';
import SettingsPanel from './components/SettingsPanel';
import useLocalVoiceVAD from './hooks/useLocalVoiceVAD';
import { Square, Mic, MicOff, Volume2, ArrowUp, Keyboard } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000';
const WS_URL = 'ws://127.0.0.1:8000/ws/session';

export default function App() {
  const [state, setState] = useState('Iniciando');
  const [sessionId, setSessionId] = useState(null);
  const [interlocutor, setInterlocutor] = useState('Visitante');
  const [provider, setProvider] = useState('mock');
  const [spokenText, setSpokenText] = useState('Iniciando o sistema...');
  const [voiceNote, setVoiceNote] = useState('Conectando ao servidor local...');
  const [isVoiceActive, setIsVoiceActive] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [consumption, setConsumption] = useState(null);
  const [continuousVoiceEnabled, setContinuousVoiceEnabled] = useState(false);

  // Painéis e modo de visualização
  const [activePanel, setActivePanel] = useState(null);
  const [viewMode, setViewMode] = useState('presence'); // 'presence' | 'explore'
  const [inputMode, setInputMode] = useState('voice'); // 'voice' (padrão) | 'text'
  const [draftText, setDraftText] = useState('');
  const [showNamePrompt, setShowNamePrompt] = useState(false);
  const [nameInput, setNameInput] = useState('');
  const autoVoiceTriedRef = useRef(false);

  // Dados
  const [messages, setMessages] = useState([]);
  const [memories, setMemories] = useState([]);
  const [hasPin, setHasPin] = useState(false);
  const [pinUnlocked, setPinUnlocked] = useState(false);
  const [isSearchingKnowledge, setIsSearchingKnowledge] = useState(false);
  const [currentTurnId, setCurrentTurnId] = useState(null);
  const [speakerConfirm, setSpeakerConfirm] = useState(null);
  const [momentaryMood, setMomentaryMood] = useState(null);
  const moodTimerRef = useRef(null);

  const flashMood = useCallback((mood, durationMs = 3600) => {
    if (moodTimerRef.current) clearTimeout(moodTimerRef.current);
    setMomentaryMood(mood);
    moodTimerRef.current = setTimeout(() => {
      setMomentaryMood(null);
      moodTimerRef.current = null;
    }, durationMs);
  }, []);

  const wsRef = useRef(null);
  const speechTokenRef = useRef(0);
  const wsReconnectRef = useRef(null);
  const continuousVoiceEnabledRef = useRef(false);
  const handleEventRef = useRef(null);
  const voicesReadyRef = useRef([]);

  const wsSend = useCallback((payload) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  }, []);

  // ──────────────────────────────────────────────
  // Inicialização
  // ──────────────────────────────────────────────

  useEffect(() => {
    fetchStatus();
    fetchHistory();
    fetchMemories();
    connectWebSocket();

    // Pré-carrega vozes do Chromium/Electron (voiceschanged é assíncrono)
    const loadVoices = () => {
      if (window.speechSynthesis) {
        voicesReadyRef.current = window.speechSynthesis.getVoices() || [];
      }
    };
    loadVoices();
    if (window.speechSynthesis) {
      window.speechSynthesis.addEventListener?.('voiceschanged', loadVoices);
    }

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        setActivePanel(null);
        setShowNamePrompt(false);
        handleInterrupt();
      }
    };
    window.addEventListener('keydown', handleKeyDown);

    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      if (window.speechSynthesis) {
        window.speechSynthesis.removeEventListener?.('voiceschanged', loadVoices);
      }
      if (wsRef.current) wsRef.current.close();
      if (wsReconnectRef.current) clearTimeout(wsReconnectRef.current);
      if (moodTimerRef.current) clearTimeout(moodTimerRef.current);
      window.speechSynthesis?.cancel();
    };
  }, []);

  // ──────────────────────────────────────────────
  // WebSocket
  // ──────────────────────────────────────────────

  const connectWebSocket = useCallback(() => {
    try {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        setVoiceNote('Conectado ao servidor local.');
        if (wsReconnectRef.current) {
          clearTimeout(wsReconnectRef.current);
          wsReconnectRef.current = null;
        }
      };

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          handleEventRef.current?.(payload);
        } catch (err) {
          console.error('Erro ao ler WebSocket payload:', err);
        }
      };

      ws.onclose = () => {
        setVoiceNote('Conexão perdida. Reconectando em 3s...');
        wsReconnectRef.current = setTimeout(connectWebSocket, 3000);
      };

      ws.onerror = () => {
        setVoiceNote('Erro de conexão com o servidor local.');
      };
    } catch (err) {
      console.error('Erro na conexão WS:', err);
    }
  }, []);

  const handleWebSocketEvent = useCallback((payload) => {
    const { event, data } = payload;

    switch (event) {
      case 'state_change':
        setState(data.state);
        if (data.session_id) setSessionId(data.session_id);
        if (data.interlocutor) setInterlocutor(data.interlocutor);
        if (data.provider) setProvider(data.provider);
        if (typeof data.pin_unlocked !== 'undefined') setPinUnlocked(data.pin_unlocked);
        if (data.error) setVoiceNote(`Erro: ${data.error}`);
        break;

      case 'greeting':
        // Saudação de abertura — exibe e fala (SDD 14.2, RF02)
        setSpokenText(data.text);
        setVoiceNote('Saudação de abertura.');
        flashMood('inspirando', 4200);
        if (voiceEnabled) speak(data.text);
        break;

      case 'interlocutor_update':
        // Nome detectado por apresentação natural (ID01)
        setInterlocutor(data.name);
        if (typeof data.has_pin !== 'undefined') setHasPin(data.has_pin);
        if (typeof data.pin_unlocked !== 'undefined') setPinUnlocked(data.pin_unlocked);
        setVoiceNote(`Olá, ${data.name}.`);
        fetchMemories();
        break;

      case 'knowledge_search_started':
        setIsSearchingKnowledge(true);
        if (data.type === 'acervo') setVoiceNote('Consultando passagens do acervo...');
        else setVoiceNote('Pesquisando referências na web...');
        break;

      case 'knowledge_search_ended':
        setIsSearchingKnowledge(false);
        break;

      case 'message_received':
        if (data.turn_id) setCurrentTurnId(data.turn_id);
        setMessages((prev) => {
          // Evita duplicatas pelo turn_id
          const exists = prev.some(m => m.id === data.turn_id && m.role === 'user');
          if (exists) return prev;
          return [...prev, {
            id: data.turn_id,
            role: 'user',
            content: data.content,
            is_voice: data.is_voice,
          }];
        });
        break;

      case 'response_stream':
        // Atualiza texto exibido em tempo real
        setSpokenText(data.accumulated);
        break;

      case 'turn_completed':
        setIsSearchingKnowledge(false);
        if (data.turn_id) setCurrentTurnId(data.turn_id);
        setSpokenText(data.content);
        setMessages((prev) => {
          const exists = prev.some(m => m.id === data.turn_id + '-asst');
          if (exists) return prev;
          return [...prev, {
            id: data.turn_id + '-asst',
            role: 'assistant',
            content: data.content,
          }];
        });
        if (data.usage) {
          setConsumption(prev => ({
            total_prompt_tokens: (prev?.total_prompt_tokens || 0) + (data.usage.prompt_tokens || 0),
            total_completion_tokens: (prev?.total_completion_tokens || 0) + (data.usage.completion_tokens || 0),
          }));
        }
        if (voiceEnabled) speak(data.content);
        else wsSend({
          action: 'playback_ended',
          data: { capture_active: continuousVoiceEnabledRef.current },
        });
        flashMood('concluido', 3400);
        break;

      case 'presence_check':
        setSpokenText(data.text);
        setVoiceNote('Aguardando sua resposta antes de encerrar a sessão.');
        wsSend({ action: 'presence_prompt_started' });
        if (voiceEnabled) {
          speak(data.text, () => wsSend({ action: 'presence_prompt_ended' }));
        } else {
          wsSend({ action: 'presence_prompt_ended' });
        }
        break;

      case 'session_ended':
        recognitionStopRef.current?.();
        continuousVoiceEnabledRef.current = false;
        setContinuousVoiceEnabled(false);
        setSpeakerConfirm(null);
        setSpokenText(data.farewell);
        setVoiceNote('Sessão encerrada por ausência de resposta. O microfone está desligado.');
        if (voiceEnabled) speak(data.farewell);
        break;

      case 'speaker_identity':
        setSpeakerConfirm(null);
        if (data.status === 'overlap') {
          setVoiceNote('Sobreposição de vozes detectada. Atribuição suspensa (Visitante).');
        } else if (data.status === 'known' && data.profile_name) {
          setVoiceNote(`Voz reconhecida: ${data.profile_name} (score ${data.score ?? '—'}). PIN permanece bloqueado.`);
        } else if (data.status === 'unknown') {
          setVoiceNote('Voz não reconhecida. Continuando como Visitante.');
        }
        fetchMemories();
        break;

      case 'speaker_confirmation_needed':
        setSpeakerConfirm({
          suggestedName: data.suggested_name,
          score: data.score,
          prompt: data.prompt,
        });
        setVoiceNote(data.prompt || `É ${data.suggested_name} quem está falando?`);
        break;

      default:
        break;
    }
  }, [voiceEnabled, wsSend]);

  handleEventRef.current = handleWebSocketEvent;

  // ──────────────────────────────────────────────
  // REST
  // ──────────────────────────────────────────────

  const fetchStatus = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/status`);
      const data = await res.json();
      setState(data.state);
      setSessionId(data.session_id);
      if (data.interlocutor) setInterlocutor(data.interlocutor);
      if (data.provider) setProvider(data.provider);
      if (typeof data.has_pin !== 'undefined') setHasPin(data.has_pin);
      if (typeof data.pin_unlocked !== 'undefined') setPinUnlocked(data.pin_unlocked);
    } catch {
      setVoiceNote('Servidor ainda não está respondendo. Aguarde...');
    }
  };

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/history`);
      const data = await res.json();
      if (data.history?.length) setMessages(data.history);
    } catch { /* silencioso */ }
  };

  const fetchMemories = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/memories`);
      const data = await res.json();
      if (data.memories) setMemories(data.memories);
      if (typeof data.pin_unlocked !== 'undefined') setPinUnlocked(data.pin_unlocked);
    } catch { /* silencioso */ }
  };

  // ──────────────────────────────────────────────
  // Síntese de voz (RF02, RF05)
  // ──────────────────────────────────────────────

  const speak = useCallback((text, onFinished) => {
    if (!window.speechSynthesis || !text) {
      onFinished?.();
      return;
    }
    window.speechSynthesis.cancel();
    // Corrige bug do Chromium/Electron em que a fila de fala fica pausada silenciosamente
    try { window.speechSynthesis.resume(); } catch { /* ignorado */ }
    speechTokenRef.current += 1;
    const token = speechTokenRef.current;

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'pt-BR';
    utterance.rate = 0.92;
    utterance.pitch = 0.85; // Voz ligeiramente mais grave

    const liveVoices = window.speechSynthesis.getVoices();
    const voices = liveVoices.length ? liveVoices : voicesReadyRef.current;
    const ptVoice =
      voices.find(v => v.lang?.toLowerCase() === 'pt-br' && /daniel|antonio|google|microsoft/i.test(v.name)) ||
      voices.find(v => v.lang?.toLowerCase().startsWith('pt')) ||
      null;
    if (ptVoice) utterance.voice = ptVoice;

    utterance.onstart = () => { if (token === speechTokenRef.current) setIsVoiceActive(true); };
    utterance.onend = () => {
      if (token === speechTokenRef.current) {
        setIsVoiceActive(false);
        wsSend({
          action: 'playback_ended',
          data: { capture_active: continuousVoiceEnabledRef.current },
        });
        onFinished?.();
      }
    };
    utterance.onerror = () => {
      setIsVoiceActive(false);
      wsSend({
        action: 'playback_ended',
        data: { capture_active: continuousVoiceEnabledRef.current },
      });
      onFinished?.();
    };

    window.speechSynthesis.speak(utterance);
  }, [wsSend]);

  // ──────────────────────────────────────────────
  // Controles
  // ──────────────────────────────────────────────

  const handleInterrupt = useCallback(() => {
    speechTokenRef.current += 1;
    window.speechSynthesis?.cancel();
    setIsVoiceActive(false);
    wsSend({ action: 'interrupt' });
    setVoiceNote('Interrompido.');
  }, [wsSend]);

  const handleSendMessage = useCallback((text) => {
    if (!text.trim()) return;
    if (state === 'Pausada') {
      wsSend({ action: 'resume' });
    }
    wsSend({ action: 'message', data: { text, is_voice: false } });
  }, [wsSend, state]);

  const recognition = useLocalVoiceVAD({
    apiBase: API_BASE,
    isSpeaking: isVoiceActive,
    onTranscript: (text) => {
      setVoiceNote(`Você disse: "${text}"`);
    },
    onTranscribingChange: (active) => {
      if (active) setVoiceNote('Transcrevendo sua fala localmente…');
    },
    onBargeIn: handleInterrupt,
    onListeningChange: (active) => {
      wsSend({ action: active ? 'capture_started' : 'capture_stopped' });
    },
    onError: (error) => {
      const denied = error === 'NotAllowedError' || error === 'not-allowed' || error === 'service-not-allowed';
      if (denied) {
        recognitionStopRef.current?.();
        setContinuousVoiceEnabled(false);
        continuousVoiceEnabledRef.current = false;
        setVoiceNote('Microfone não autorizado no Windows/Electron. A entrada por texto continua disponível.');
      } else if (typeof error === 'string' && error.startsWith('stt-')) {
        setVoiceNote('Motor local de transcrição ainda indisponível. Use Escrever enquanto finaliza.');
      } else {
        setVoiceNote(`Escuta: ${error}. A entrada por texto continua disponível.`);
      }
    },
  });

  const recognitionStopRef = useRef(null);
  recognitionStopRef.current = recognition.stop;

  const handleStartConversation = useCallback(async () => {
    const started = await recognition.start();
    if (started) {
      setContinuousVoiceEnabled(true);
      continuousVoiceEnabledRef.current = true;
      setInputMode('voice');
      setVoiceNote('Escuta contínua ativa. Fale naturalmente.');
    }
  }, [recognition.start]);

  // Tenta iniciar o modo de voz automaticamente uma única vez ao ficar pronta
  useEffect(() => {
    if (autoVoiceTriedRef.current) return;
    if (state !== 'Pronta' || !recognition.supported) return;
    autoVoiceTriedRef.current = true;
    handleStartConversation();
  }, [state, recognition.supported, handleStartConversation]);

  const handlePauseResumeVoice = useCallback(async () => {
    if (state === 'Pausada') {
      wsSend({ action: 'resume' });
      if (continuousVoiceEnabled) await recognition.start();
      return;
    }
    recognition.stop();
    speechTokenRef.current += 1;
    window.speechSynthesis?.cancel();
    setIsVoiceActive(false);
    wsSend({ action: 'pause' });
  }, [state, continuousVoiceEnabled, recognition.start, recognition.stop, wsSend]);

  useEffect(() => {
    window.electronAPI?.updateSessionState({ state, capturing: recognition.listening });
  }, [state, recognition.listening]);

  useEffect(() => window.electronAPI?.onTrayAction(async (action) => {
    if (action === 'pause' && state !== 'Pausada') await handlePauseResumeVoice();
    if (action === 'resume' && state === 'Pausada') await handlePauseResumeVoice();
  }), [state, handlePauseResumeVoice]);

  const handleSubmitName = useCallback(() => {
    const name = nameInput.trim();
    if (name) {
      wsSend({ action: 'set_name', data: { name } });
      setInterlocutor(name);
      setShowNamePrompt(false);
      setNameInput('');
      setVoiceNote(`Prazer, ${name}.`);
    }
  }, [nameInput, wsSend]);

  const handleUnlockPin = async (pin) => {
    try {
      const res = await fetch(`${API_BASE}/api/pin/unlock`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pin }),
      });
      const data = await res.json();
      if (res.ok) {
        setPinUnlocked(true);
        fetchMemories();
        setVoiceNote('Lembranças reservadas liberadas.');
        return { success: true };
      }
      return { success: false, message: data.detail || 'PIN incorreto.' };
    } catch {
      return { success: false, message: 'Falha de comunicação com o servidor.' };
    }
  };

  const handleLockPin = async () => {
    try {
      await fetch(`${API_BASE}/api/pin/lock`, { method: 'POST' });
      setPinUnlocked(false);
      fetchMemories();
      setVoiceNote('Lembranças reservadas bloqueadas.');
    } catch { /* silencioso */ }
  };

  const handleSetPin = async (pin) => {
    try {
      const res = await fetch(`${API_BASE}/api/pin/set`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pin }),
      });
      const data = await res.json();
      if (res.ok) {
        setHasPin(true);
        setVoiceNote('PIN cadastrado com sucesso.');
        return { success: true };
      }
      return { success: false, message: data.detail || 'Erro ao cadastrar PIN.' };
    } catch {
      return { success: false, message: 'Falha de comunicação com o servidor.' };
    }
  };

  const handleSaveMemory = async (content, category = 'geral', isPinned = false, isPrivate = false) => {
    try {
      const res = await fetch(`${API_BASE}/api/memories`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          content,
          category,
          is_pinned: isPinned,
          is_private: isPrivate,
        }),
      });
      if (res.ok) {
        fetchMemories();
        setVoiceNote('Trecho guardado nas memórias.');
      } else {
        const err = await res.json();
        setVoiceNote(err.detail || 'Não foi possível guardar a memória.');
      }
    } catch { /* silencioso */ }
  };

  const handleDeleteMemory = async (id) => {
    try {
      await fetch(`${API_BASE}/api/memories/${id}`, { method: 'DELETE' });
      fetchMemories();
    } catch { /* silencioso */ }
  };

  const activeMoodId = resolveOrbitalState({
    state,
    isSearching: isSearchingKnowledge,
    hasDoubt: Boolean(speakerConfirm),
    momentaryMood,
  });
  const activeMood = ORBITAL_STATES[activeMoodId] || ORBITAL_STATES.normal;
  const orbCssVars = {
    '--orb-accent': activeMood.hex,
    '--orb-rgb': activeMood.primary.join(', '),
  };
  const isActiveTurn = ['Falando', 'Processando'].includes(state) || isVoiceActive;

  const handleToggleMic = useCallback(async () => {
    if (recognition.listening) {
      recognition.stop();
      setContinuousVoiceEnabled(false);
      continuousVoiceEnabledRef.current = false;
      setVoiceNote('Microfone desligado.');
      return;
    }
    await handleStartConversation();
  }, [recognition.listening, recognition.stop, handleStartConversation]);

  const handleDockSubmit = (e) => {
    e?.preventDefault();
    const clean = draftText.trim();
    if (!clean) return;
    handleSendMessage(clean);
    setDraftText('');
    if (viewMode === 'explore') setViewMode('presence');
  };

  // ──────────────────────────────────────────────
  // Render
  // ──────────────────────────────────────────────

  return (
    <div className={`app-container ${reducedMotion ? 'reduced' : ''}`} style={orbCssVars}>
      <Header
        state={state}
        isPaused={state === 'Pausada'}
        activePanel={activePanel}
        viewMode={viewMode}
        onTogglePanel={(panelName) => setActivePanel(activePanel === panelName ? null : panelName)}
        onToggleViewMode={setViewMode}
        onPauseResume={handlePauseResumeVoice}
        onOpenNamePrompt={() => {
          setViewMode('presence');
          setShowNamePrompt(true);
        }}
      />

      {viewMode === 'explore' ? (
        <ExploreView
          mood={activeMoodId}
          isVoiceActive={isVoiceActive}
          reducedMotion={reducedMotion}
          interlocutor={interlocutor}
          memories={memories}
          messages={messages}
          apiBase={API_BASE}
          onBackToPresence={() => setViewMode('presence')}
          onOpenPanel={(panelName) => setActivePanel(panelName)}
        />
      ) : (
        /* Modo Presença (padrão): foco absoluto na entidade central e no diálogo */
        <main className="stage">
          <div className="presence-state" aria-live="polite">
            <span className={`presence-dot ${isActiveTurn || recognition.listening || isSearchingKnowledge ? 'pulse' : ''}`} />
            <span>{activeMood.label}</span>
          </div>

          <Reactor
            mood={activeMoodId}
            isVoiceActive={isVoiceActive}
            voiceLevel={recognition.voiceLevel}
            reducedMotion={reducedMotion}
          />

          <div className="presence-copy">
            <p className="spoken-content">{spokenText}</p>
            {spokenText && (
              <button
                id="btn-ouvir"
                className="listen-inline-btn"
                onClick={() => speak(spokenText)}
                title="Ouvir esta fala"
              >
                <Volume2 size={12} />
                <span>Ouvir</span>
              </button>
            )}
          </div>

          {recognition.partial && (
            <p className="partial-transcript" aria-live="polite">{recognition.partial}</p>
          )}

          {/* Prompt de identidade sob demanda */}
          {showNamePrompt && (
            <div className="name-prompt" role="dialog" aria-label="Informar nome">
              <input
                id="input-nome"
                type="text"
                placeholder="Como você se chama?"
                value={nameInput}
                onChange={(e) => setNameInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') handleSubmitName();
                  if (e.key === 'Escape') setShowNamePrompt(false);
                }}
                autoFocus
                className="name-input"
              />
              <button id="btn-confirmar-nome" className="btn-primary" onClick={handleSubmitName}>
                Salvar
              </button>
            </div>
          )}

          {/* Confirmação única de identidade vocal incerta (E6 / política híbrida 4-C) */}
          {speakerConfirm && (
            <div className="name-prompt" role="dialog" aria-label="Confirmar identidade vocal">
              <span style={{ fontSize: '12px', color: '#f0eee9', marginRight: '6px' }}>
                {speakerConfirm.prompt || `É ${speakerConfirm.suggestedName} quem está falando?`}
              </span>
              <button
                className="btn-primary"
                onClick={async () => {
                  await fetch(`${API_BASE}/api/voice/confirm`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ confirmed: true }),
                  });
                  setSpeakerConfirm(null);
                }}
              >
                Sim
              </button>
              <button
                className="btn-secondary"
                onClick={async () => {
                  await fetch(`${API_BASE}/api/voice/confirm`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ confirmed: false }),
                  });
                  setSpeakerConfirm(null);
                }}
              >
                Visitante
              </button>
            </div>
          )}

          {voiceNote && voiceNote !== 'Conectado ao servidor local.' && voiceNote !== 'Saudação de abertura.' && (
            <div className="voice-note">{voiceNote}</div>
          )}
        </main>
      )}

      {/* Barra inferior unificada: VOZ ativa por padrão + botão para escrever */}
      {inputMode === 'voice' ? (
        <div className="unified-dock voice-dock">
          <button
            id="btn-conversa-continua"
            type="button"
            className={`dock-mic-btn ${recognition.listening ? 'listening' : ''}`}
            onClick={handleToggleMic}
            disabled={!recognition.supported || state === 'Pausada'}
            title={recognition.listening ? 'Desligar microfone' : 'Ativar microfone'}
            aria-label={recognition.listening ? 'Desligar microfone' : 'Ativar microfone'}
          >
            {recognition.listening ? <Mic size={17} /> : <MicOff size={17} />}
          </button>

          <button
            type="button"
            className="dock-voice-status"
            onClick={handleToggleMic}
            disabled={!recognition.supported || state === 'Pausada'}
          >
            <span className={`dock-live-dot ${recognition.listening ? 'on' : ''}`} />
            <span>
              {!recognition.supported
                ? 'Voz indisponível neste ambiente — toque em Escrever'
                : recognition.listening
                  ? (recognition.partial || (recognition.speechDetected ? 'Presença de voz detectada…' : 'Ouvindo você… fale naturalmente'))
                  : state === 'Pausada'
                    ? 'Conversa pausada'
                    : 'Toque no microfone para falar'}
            </span>
          </button>

          {isActiveTurn && (
            <button
              id="btn-interromper"
              type="button"
              className="dock-stop-btn"
              onClick={handleInterrupt}
              title="Interromper (Esc)"
            >
              <Square size={11} />
              <span>Parar</span>
            </button>
          )}

          <button
            id="btn-escrever"
            type="button"
            className="dock-mode-btn"
            onClick={() => setInputMode('text')}
            title="Escrever mensagem"
            aria-label="Escrever mensagem"
          >
            <Keyboard size={15} />
            <span>Escrever</span>
          </button>
        </div>
      ) : (
        <form className="unified-dock" onSubmit={handleDockSubmit}>
          <button
            id="btn-voltar-voz"
            type="button"
            className={`dock-mic-btn ${recognition.listening ? 'listening' : ''}`}
            onClick={() => {
              setInputMode('voice');
              if (!recognition.listening && state !== 'Pausada') handleStartConversation();
            }}
            title="Voltar para conversa por voz"
            aria-label="Voltar para conversa por voz"
          >
            <Mic size={16} />
          </button>

          <input
            type="text"
            className="dock-input"
            placeholder="Escreva para a Ágora…"
            value={draftText}
            onChange={(e) => setDraftText(e.target.value)}
            autoFocus
          />

          {isActiveTurn && (
            <button
              id="btn-interromper"
              type="button"
              className="dock-stop-btn"
              onClick={handleInterrupt}
              title="Interromper (Esc)"
            >
              <Square size={11} />
              <span>Parar</span>
            </button>
          )}

          <button
            type="submit"
            className="dock-send-btn"
            disabled={!draftText.trim()}
            title="Enviar mensagem"
            aria-label="Enviar mensagem"
          >
            <ArrowUp size={17} />
          </button>
        </form>
      )}

      {/* Painel de Transcrição */}
      {activePanel === 'transcript' && (
        <TranscriptPanel
          messages={messages}
          onClose={() => setActivePanel(null)}
          onSaveMemory={handleSaveMemory}
        />
      )}

      {/* Painel de Memórias */}
      {activePanel === 'memories' && (
        <MemoriesPanel
          memories={memories}
          interlocutor={interlocutor}
          hasPin={hasPin}
          pinUnlocked={pinUnlocked}
          onClose={() => setActivePanel(null)}
          onDeleteMemory={handleDeleteMemory}
          onAddMemory={handleSaveMemory}
          onUnlockPin={handleUnlockPin}
          onLockPin={handleLockPin}
          onSetPin={handleSetPin}
        />
      )}

      {/* Painel de Ajustes */}
      {activePanel === 'settings' && (
        <SettingsPanel
          onClose={() => setActivePanel(null)}
          voiceEnabled={voiceEnabled}
          onToggleVoice={setVoiceEnabled}
          reducedMotion={reducedMotion}
          onToggleMotion={setReducedMotion}
          status={state !== 'Iniciando'}
          provider={provider}
          model={provider === 'openai' ? 'gpt-4o-mini' : 'mock'}
          consumption={consumption}
        />
      )}

      {/* Painel de Biblioteca e Fontes (E5) */}
      {activePanel === 'library' && (
        <LibraryPanel
          onClose={() => setActivePanel(null)}
          interlocutor={interlocutor}
          currentTurnId={currentTurnId || messages[messages.length - 1]?.turn_id}
          apiBase={API_BASE}
        />
      )}
    </div>
  );
}
