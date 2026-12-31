import { useCallback, useEffect, useRef, useState } from 'react';

const TARGET_SAMPLE_RATE = 16000;
const BASE_SPEECH_RMS = 0.018;      // Limiar mínimo de energia para detectar fala real
const NOISE_MULTIPLIER = 2.6;       // Precisa superar ruído ambiente * multiplicador
const SILENCE_HANG_MS = 1200;       // Silêncio após fala para fechar e enviar a frase
const MIN_SPEECH_MS = 420;          // Descarta estalos/ruídos muito curtos
const MAX_UTTERANCE_MS = 25000;     // Segurança contra frase infinita
const PRE_ROLL_CHUNKS = 4;          // Guarda ~300ms antes do início da fala

function floatTo16BitPCM(view, offset, input) {
  for (let i = 0; i < input.length; i += 1, offset += 2) {
    const s = Math.max(-1, Math.min(1, input[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
}

function writeString(view, offset, str) {
  for (let i = 0; i < str.length; i += 1) {
    view.setUint8(offset + i, str.charCodeAt(i));
  }
}

function downsampleBuffer(buffer, inputRate, outputRate) {
  if (inputRate === outputRate) return buffer;
  const ratio = inputRate / outputRate;
  const newLength = Math.round(buffer.length / ratio);
  const result = new Float32Array(newLength);
  let offsetResult = 0;
  let offsetBuffer = 0;
  while (offsetResult < result.length) {
    const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
    let accum = 0;
    let count = 0;
    for (let i = offsetBuffer; i < nextOffsetBuffer && i < buffer.length; i += 1) {
      accum += buffer[i];
      count += 1;
    }
    result[offsetResult] = count > 0 ? accum / count : 0;
    offsetResult += 1;
    offsetBuffer = nextOffsetBuffer;
  }
  return result;
}

function encodeWAV(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  writeString(view, 0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeString(view, 8, 'WAVE');
  writeString(view, 12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  writeString(view, 36, 'data');
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  view.setUint32(40, samples.length * 2, true);
  floatTo16BitPCM(view, 44, samples);
  return new Blob([view], { type: 'audio/wav' });
}

function computeRms(chunk) {
  let sum = 0;
  for (let i = 0; i < chunk.length; i += 1) {
    sum += chunk[i] * chunk[i];
  }
  return Math.sqrt(sum / chunk.length);
}

/**
 * VAD local em tempo real + envio automático ao STT local (faster-whisper).
 * Funciona 100% dentro do Electron e do navegador, sem depender do Google Speech.
 */
export default function useLocalVoiceVAD({
  apiBase,
  isSpeaking = false,
  onTranscript,
  onTranscribingChange,
  onBargeIn,
  onListeningChange,
  onError,
}) {
  const [supported] = useState(() =>
    Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)
  );
  const [listening, setListening] = useState(false);
  const [speechDetected, setSpeechDetected] = useState(false);
  const [voiceLevel, setVoiceLevel] = useState(0);
  const [partial, setPartial] = useState('');

  const streamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const sourceRef = useRef(null);
  const processorRef = useRef(null);
  const enabledRef = useRef(false);
  const inSpeechRef = useRef(false);
  const speechStartRef = useRef(0);
  const lastVoiceRef = useRef(0);
  const noiseFloorRef = useRef(0.005);
  const preRollRef = useRef([]);
  const chunksRef = useRef([]);
  const totalSamplesRef = useRef(0);
  const uploadingRef = useRef(false);
  const lastLevelEmitRef = useRef(0);

  const callbacksRef = useRef({
    apiBase,
    isSpeaking,
    onTranscript,
    onTranscribingChange,
    onBargeIn,
    onListeningChange,
    onError,
  });
  callbacksRef.current = {
    apiBase,
    isSpeaking,
    onTranscript,
    onTranscribingChange,
    onBargeIn,
    onListeningChange,
    onError,
  };

  const resetCaptureBuffer = () => {
    inSpeechRef.current = false;
    chunksRef.current = [];
    totalSamplesRef.current = 0;
    setSpeechDetected(false);
  };

  const flushAndTranscribe = useCallback(async (inputRate) => {
    const chunks = chunksRef.current;
    const total = totalSamplesRef.current;
    const durationMs = inputRate > 0 ? (total / inputRate) * 1000 : 0;
    resetCaptureBuffer();

    if (!chunks.length || durationMs < MIN_SPEECH_MS || uploadingRef.current) {
      return;
    }

    const merged = new Float32Array(total);
    let offset = 0;
    for (const c of chunks) {
      merged.set(c, offset);
      offset += c.length;
    }

    const resampled = downsampleBuffer(merged, inputRate, TARGET_SAMPLE_RATE);
    const wavBlob = encodeWAV(resampled, TARGET_SAMPLE_RATE);

    uploadingRef.current = true;
    setPartial('Transcrevendo sua fala…');
    callbacksRef.current.onTranscribingChange?.(true);

    try {
      const form = new FormData();
      form.append('file', wavBlob, 'utterance.wav');
      form.append('language', 'pt');
      form.append('dispatch', 'true');

      const res = await fetch(`${callbacksRef.current.apiBase}/api/stt/transcribe`, {
        method: 'POST',
        body: form,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        callbacksRef.current.onError?.(data.detail || `stt-http-${res.status}`);
        setPartial('');
        return;
      }
      const text = (data.text || '').trim();
      setPartial('');
      if (text) {
        callbacksRef.current.onTranscript?.(text);
      }
    } catch {
      setPartial('');
      callbacksRef.current.onError?.('stt-network-error');
    } finally {
      uploadingRef.current = false;
      callbacksRef.current.onTranscribingChange?.(false);
    }
  }, []);

  const stop = useCallback(() => {
    enabledRef.current = false;
    resetCaptureBuffer();
    preRollRef.current = [];
    setVoiceLevel(0);
    setPartial('');

    try { processorRef.current?.disconnect(); } catch { /* ignorado */ }
    try { sourceRef.current?.disconnect(); } catch { /* ignorado */ }
    try { streamRef.current?.getTracks().forEach((t) => t.stop()); } catch { /* ignorado */ }
    try { audioCtxRef.current?.close(); } catch { /* ignorado */ }

    processorRef.current = null;
    sourceRef.current = null;
    streamRef.current = null;
    audioCtxRef.current = null;

    setListening(false);
    callbacksRef.current.onListeningChange?.(false);
  }, []);

  const start = useCallback(async () => {
    if (!supported) {
      callbacksRef.current.onError?.('not-supported');
      return false;
    }
    if (enabledRef.current) return true;

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const audioCtx = new AudioCtx();
      const source = audioCtx.createMediaStreamSource(stream);
      const processor = audioCtx.createScriptProcessor(2048, 1, 1);
      // Mantém o grafo ativo sem reproduzir o áudio de volta nos alto-falantes
      const silentGain = audioCtx.createGain();
      silentGain.gain.value = 0;

      streamRef.current = stream;
      audioCtxRef.current = audioCtx;
      sourceRef.current = source;
      processorRef.current = processor;
      enabledRef.current = true;
      noiseFloorRef.current = 0.005;
      preRollRef.current = [];

      processor.onaudioprocess = (event) => {
        if (!enabledRef.current) return;

        const input = event.inputBuffer.getChannelData(0);
        const rms = computeRms(input);
        const now = performance.now();

        // Atualiza nível visual da voz (~15Hz) para animar o buraco negro sem pesar na CPU
        if (now - lastLevelEmitRef.current > 65) {
          lastLevelEmitRef.current = now;
          const normalized = Math.min(1, Math.max(0, (rms - 0.004) / 0.09));
          setVoiceLevel(normalized);
        }

        const copy = new Float32Array(input.length);
        copy.set(input);

        // Enquanto a Ágora fala, só interrompe (barge-in) se houver voz muito forte
        const speakingNow = callbacksRef.current.isSpeaking;
        const dynamicThreshold = Math.max(
          BASE_SPEECH_RMS,
          noiseFloorRef.current * NOISE_MULTIPLIER
        );
        const threshold = speakingNow ? dynamicThreshold * 2.2 : dynamicThreshold;

        if (!inSpeechRef.current) {
          // Adapta lentamente o piso de ruído ambiente durante silêncio
          if (!speakingNow && rms < dynamicThreshold) {
            noiseFloorRef.current = noiseFloorRef.current * 0.96 + rms * 0.04;
          }
          preRollRef.current.push(copy);
          if (preRollRef.current.length > PRE_ROLL_CHUNKS) preRollRef.current.shift();

          if (rms >= threshold && !uploadingRef.current) {
            if (speakingNow) callbacksRef.current.onBargeIn?.();
            inSpeechRef.current = true;
            speechStartRef.current = now;
            lastVoiceRef.current = now;
            chunksRef.current = [...preRollRef.current];
            totalSamplesRef.current = chunksRef.current.reduce((acc, c) => acc + c.length, 0);
            setSpeechDetected(true);
            setPartial('Captando sua voz…');
          }
        } else {
          chunksRef.current.push(copy);
          totalSamplesRef.current += copy.length;

          if (rms >= dynamicThreshold * 0.85) {
            lastVoiceRef.current = now;
          }

          const silenceElapsed = now - lastVoiceRef.current;
          const utteranceElapsed = now - speechStartRef.current;

          if (silenceElapsed >= SILENCE_HANG_MS || utteranceElapsed >= MAX_UTTERANCE_MS) {
            flushAndTranscribe(audioCtx.sampleRate);
          }
        }
      };

      source.connect(processor);
      processor.connect(silentGain);
      silentGain.connect(audioCtx.destination);

      setListening(true);
      callbacksRef.current.onListeningChange?.(true);
      return true;
    } catch (error) {
      stop();
      callbacksRef.current.onError?.(error?.name || 'microphone-unavailable');
      return false;
    }
  }, [supported, flushAndTranscribe, stop]);

  useEffect(() => () => stop(), [stop]);

  return {
    supported,
    listening,
    speechDetected,
    voiceLevel,
    partial,
    start,
    stop,
  };
}
