import { useCallback, useEffect, useRef, useState } from 'react';

const FATAL_ERRORS = new Set([
  'not-allowed',
  'service-not-allowed',
  'audio-capture',
  'network',
  'language-not-supported',
]);

const MAX_RAPID_RESTARTS = 3;
const RAPID_WINDOW_MS = 3000;

function normalizeSpeech(text) {
  return text
    .toLocaleLowerCase('pt-BR')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export default function useContinuousRecognition({
  outputText,
  isSpeaking,
  onFinal,
  onBargeIn,
  onListeningChange,
  onError,
}) {
  const [supported] = useState(() => Boolean(window.SpeechRecognition || window.webkitSpeechRecognition));
  const [listening, setListening] = useState(false);
  const [partial, setPartial] = useState('');
  const recognitionRef = useRef(null);
  const enabledRef = useRef(false);
  const restartingRef = useRef(false);
  const restartTimerRef = useRef(null);
  const restartHistoryRef = useRef([]);
  const lastListeningRef = useRef(false);
  const callbacksRef = useRef({ outputText, isSpeaking, onFinal, onBargeIn, onListeningChange, onError });

  callbacksRef.current = { outputText, isSpeaking, onFinal, onBargeIn, onListeningChange, onError };

  const setListeningState = (active) => {
    setListening(active);
    if (lastListeningRef.current !== active) {
      lastListeningRef.current = active;
      callbacksRef.current.onListeningChange(active);
    }
  };

  const clearRestartTimer = () => {
    if (restartTimerRef.current) {
      window.clearTimeout(restartTimerRef.current);
      restartTimerRef.current = null;
    }
  };

  const buildRecognition = useCallback(() => {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) return null;

    const recognition = new Recognition();
    recognition.lang = 'pt-BR';
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onstart = () => {
      restartingRef.current = false;
      setListeningState(true);
    };

    recognition.onresult = (event) => {
      let interim = '';
      const finals = [];
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const transcript = event.results[index][0].transcript.trim();
        if (event.results[index].isFinal) finals.push(transcript);
        else interim += `${transcript} `;
      }

      setPartial(interim.trim());
      const finalText = finals.join(' ').trim();
      if (!finalText) return;

      const current = callbacksRef.current;
      const heard = normalizeSpeech(finalText);
      const spoken = normalizeSpeech(current.outputText || '');
      const resemblesOutput = spoken && (spoken.includes(heard) || heard.includes(spoken));

      if (current.isSpeaking && resemblesOutput) {
        setPartial('');
        return;
      }
      if (current.isSpeaking) current.onBargeIn();
      setPartial('');
      current.onFinal(finalText);
    };

    recognition.onerror = (event) => {
      const err = event?.error || 'unknown';
      if (err === 'aborted' || err === 'no-speech') return;
      if (FATAL_ERRORS.has(err)) {
        // Interrompe imediatamente para evitar loop infinito de OUVINDO <-> PRONTA
        enabledRef.current = false;
        restartingRef.current = false;
        clearRestartTimer();
        setPartial('');
        setListeningState(false);
        try {
          recognition.abort();
        } catch { /* ignorado */ }
      }
      callbacksRef.current.onError(err);
    };

    recognition.onend = () => {
      setListeningState(false);
      if (!enabledRef.current || restartingRef.current) return;

      const now = Date.now();
      restartHistoryRef.current = restartHistoryRef.current.filter((t) => now - t < RAPID_WINDOW_MS);
      if (restartHistoryRef.current.length >= MAX_RAPID_RESTARTS) {
        enabledRef.current = false;
        restartingRef.current = false;
        clearRestartTimer();
        callbacksRef.current.onError('restart-loop-stopped');
        return;
      }
      restartHistoryRef.current.push(now);

      restartingRef.current = true;
      clearRestartTimer();
      restartTimerRef.current = window.setTimeout(() => {
        restartTimerRef.current = null;
        if (!enabledRef.current) {
          restartingRef.current = false;
          return;
        }
        try {
          recognition.start();
        } catch {
          restartingRef.current = false;
          enabledRef.current = false;
          callbacksRef.current.onError('restart-failed');
        }
      }, 350);
    };

    recognitionRef.current = recognition;
    return recognition;
  }, []);

  const start = useCallback(async () => {
    if (!supported) {
      callbacksRef.current.onError('not-supported');
      return false;
    }
    if (enabledRef.current) return true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      stream.getTracks().forEach((track) => track.stop());
      restartHistoryRef.current = [];
      clearRestartTimer();
      enabledRef.current = true;
      restartingRef.current = false;
      const recognition = recognitionRef.current || buildRecognition();
      recognition.start();
      return true;
    } catch (error) {
      enabledRef.current = false;
      restartingRef.current = false;
      clearRestartTimer();
      callbacksRef.current.onError(error?.name || 'microphone-unavailable');
      return false;
    }
  }, [buildRecognition, supported]);

  const stop = useCallback(() => {
    enabledRef.current = false;
    restartingRef.current = false;
    clearRestartTimer();
    restartHistoryRef.current = [];
    setPartial('');
    try {
      recognitionRef.current?.abort();
    } catch { /* ignorado */ }
    setListeningState(false);
  }, []);

  useEffect(() => () => {
    enabledRef.current = false;
    restartingRef.current = false;
    clearRestartTimer();
    try {
      recognitionRef.current?.abort();
    } catch { /* ignorado */ }
  }, []);

  return { supported, listening, partial, start, stop };
}
