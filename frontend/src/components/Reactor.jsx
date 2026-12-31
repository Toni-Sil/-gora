import React, { useEffect, useRef } from 'react';
import { ORBITAL_STATES } from './orbitalStates';

const lerp = (a, b, t) => a + (b - a) * t;
const lerpColor = (cur, target, t) => [
  lerp(cur[0], target[0], t),
  lerp(cur[1], target[1], t),
  lerp(cur[2], target[2], t),
];
const rgba = (rgb, a) =>
  `rgba(${Math.round(rgb[0])}, ${Math.round(rgb[1])}, ${Math.round(rgb[2])}, ${Math.max(0, Math.min(1, a))})`;

function createParticles(count) {
  const list = [];
  for (let i = 0; i < count; i += 1) {
    const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.45;
    list.push({
      angle,
      radiusFactor: 1.05 + Math.pow(Math.random(), 1.65) * 2.0,
      speedFactor: 0.35 + Math.random() * 1.15,
      size: 0.55 + Math.random() * 1.75,
      alpha: 0.14 + Math.random() * 0.68,
      phase: Math.random() * Math.PI * 2,
      drift: (Math.random() - 0.5) * 0.2,
      depth: Math.random(),
    });
  }
  return list;
}

function createNodes(count) {
  const nodes = [];
  for (let i = 0; i < count; i += 1) {
    nodes.push({
      angle: Math.random() * Math.PI * 2,
      radiusFactor: 1.18 + Math.random() * 1.4,
      speed: (0.04 + Math.random() * 0.08) * (Math.random() > 0.5 ? 1 : -1),
      pulse: Math.random() * Math.PI * 2,
    });
  }
  return nodes;
}

function createRays(count) {
  const rays = [];
  for (let i = 0; i < count; i += 1) {
    rays.push({
      angle: (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.06,
      length: 0.35 + Math.random() * 0.95,
      width: 0.6 + Math.random() * 1.7,
      phase: Math.random() * Math.PI * 2,
      speed: 1.1 + Math.random() * 1.9,
    });
  }
  return rays;
}

export default function Reactor({
  mood = 'normal',
  isVoiceActive = false,
  voiceLevel = 0,
  reducedMotion = false,
  compact = false,
}) {
  const canvasRef = useRef(null);
  const targetMoodRef = useRef(mood);
  const isVoiceActiveRef = useRef(isVoiceActive);
  const voiceLevelRef = useRef(voiceLevel);
  const reducedMotionRef = useRef(reducedMotion);

  targetMoodRef.current = ORBITAL_STATES[mood] ? mood : 'normal';
  isVoiceActiveRef.current = isVoiceActive;
  voiceLevelRef.current = Math.max(0, Math.min(1, Number(voiceLevel) || 0));
  reducedMotionRef.current = reducedMotion;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const ctx = canvas.getContext('2d');
    if (!ctx) return undefined;

    const initial = ORBITAL_STATES[targetMoodRef.current] || ORBITAL_STATES.normal;
    const current = {
      primary: [...initial.primary],
      secondary: [...initial.secondary],
      coreRim: [...initial.coreRim],
      speed: initial.speed,
      swirl: initial.swirl,
      rays: initial.rays,
      flare: initial.flare,
      constellation: initial.constellation,
      rings: initial.rings,
      questionMark: initial.questionMark,
      nebulaIntensity: initial.nebulaIntensity,
      pulseAmp: initial.pulseAmp,
      explainWave: targetMoodRef.current === 'explicando' ? 1 : 0,
      doubtWobble: targetMoodRef.current === 'duvida' ? 1 : 0,
    };

    const particles = createParticles(240);
    const nodes = createNodes(30);
    const rays = createRays(64);

    let time = 0;
    let lastTs = performance.now();
    let rafId = null;
    let width = 460;
    let height = 460;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = Math.max(220, Math.round(rect.width || 460));
      height = Math.max(220, Math.round(rect.height || 460));
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    window.addEventListener('resize', resize);

    const draw = (now) => {
      const dt = Math.min(0.05, Math.max(0.001, (now - lastTs) / 1000));
      lastTs = now;

      const moodId = targetMoodRef.current;
      const target = ORBITAL_STATES[moodId] || ORBITAL_STATES.normal;
      const smooth = reducedMotionRef.current ? 1 : Math.min(1, dt * 3.4);

      current.primary = lerpColor(current.primary, target.primary, smooth);
      current.secondary = lerpColor(current.secondary, target.secondary, smooth);
      current.coreRim = lerpColor(current.coreRim, target.coreRim, smooth);
      current.speed = lerp(current.speed, target.speed, smooth);
      current.swirl = lerp(current.swirl, target.swirl, smooth);
      current.rays = lerp(current.rays, target.rays, smooth);
      current.flare = lerp(current.flare, target.flare, smooth);
      current.constellation = lerp(current.constellation, target.constellation, smooth);
      current.rings = lerp(current.rings, target.rings, smooth);
      current.questionMark = lerp(current.questionMark, target.questionMark, smooth);
      current.nebulaIntensity = lerp(current.nebulaIntensity, target.nebulaIntensity, smooth);
      current.pulseAmp = lerp(current.pulseAmp, target.pulseAmp, smooth);
      current.explainWave = lerp(current.explainWave, moodId === 'explicando' ? 1 : 0, smooth);
      current.doubtWobble = lerp(current.doubtWobble, moodId === 'duvida' ? 1 : 0, smooth);

      // Mesmo parado em repouso mantém presença orgânica sutil
      if (!reducedMotionRef.current) {
        const voiceBoost = isVoiceActiveRef.current ? 1.38 : 1.0;
        time += dt * Math.max(0.18, current.speed) * voiceBoost;
      }

      const cx = width / 2;
      const cy = height / 2;
      const baseRadius = Math.min(width, height) * 0.225;
      const liveLevel = reducedMotionRef.current ? 0 : voiceLevelRef.current;
      const voicePulse =
        isVoiceActiveRef.current && !reducedMotionRef.current
          ? Math.sin(now * 0.011) * 0.032 + Math.sin(now * 0.022) * 0.015
          : liveLevel * 0.085;
      const ambientBreath = reducedMotionRef.current
        ? 0
        : Math.sin(now * 0.0017) * (0.014 + current.pulseAmp);
      const coreR = baseRadius * (1 + ambientBreath + voicePulse);

      ctx.clearRect(0, 0, width, height);

      // 1) Halo / nebulosa volumétrica de fundo
      ctx.save();
      ctx.globalCompositeOperation = 'screen';

      const halo = ctx.createRadialGradient(cx, cy, coreR * 0.85, cx, cy, coreR * 2.55);
      halo.addColorStop(0.0, rgba(current.primary, 0.36 * current.nebulaIntensity));
      halo.addColorStop(0.3, rgba(current.secondary, 0.22 * current.nebulaIntensity));
      halo.addColorStop(0.65, rgba(current.secondary, 0.06 * current.nebulaIntensity));
      halo.addColorStop(1.0, rgba(current.secondary, 0));
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR * 2.55, 0, Math.PI * 2);
      ctx.fill();

      // 2) Braços espirais orbitais (disco de acreção sempre vivo)
      const armCount = 5;
      for (let arm = 0; arm < armCount; arm += 1) {
        const baseAngle = (Math.PI * 2 * arm) / armCount + time * 0.58;
        const grad = ctx.createRadialGradient(cx, cy, coreR, cx, cy, coreR * 2.3);
        grad.addColorStop(0.0, rgba(current.primary, 0.26 * current.nebulaIntensity));
        grad.addColorStop(0.45, rgba(current.secondary, 0.11 * current.nebulaIntensity));
        grad.addColorStop(1.0, rgba(current.secondary, 0));

        ctx.strokeStyle = grad;
        ctx.lineWidth = (9 + (arm % 2) * 6) * (0.65 + current.swirl * 0.25);
        ctx.lineCap = 'round';
        ctx.beginPath();
        for (let s = 0; s <= 30; s += 1) {
          const p = s / 30;
          const wobble =
            current.doubtWobble *
            Math.sin(p * 6 + now * 0.002 + arm) *
            coreR *
            0.09;
          const r = coreR * (1.03 + p * (1.08 + current.swirl * 0.22)) + wobble;
          const a = baseAngle + p * (1.55 + current.swirl * 0.65);
          const x = cx + Math.cos(a) * r;
          const y = cy + Math.sin(a) * r * 0.9;
          if (s === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }

      // 3) Ondas concêntricas expansivas (EXPLICANDO / Falando)
      if (current.explainWave > 0.03 && !reducedMotionRef.current) {
        const waveCount = 3;
        for (let w = 0; w < waveCount; w += 1) {
          const progress = ((now * 0.00038 + w / waveCount) % 1);
          const wr = coreR * (1.05 + progress * 1.45);
          const wa = (1 - progress) * 0.34 * current.explainWave;
          ctx.strokeStyle = rgba(current.coreRim, wa);
          ctx.lineWidth = 1.4 - progress * 0.7;
          ctx.beginPath();
          ctx.arc(cx, cy, wr, 0, Math.PI * 2);
          ctx.stroke();
        }
      }

      // 4) Raios solares / coroa radial (INSPIRANDO / PESQUISANDO)
      if (current.rays > 0.02) {
        ctx.lineCap = 'round';
        for (let i = 0; i < rays.length; i += 1) {
          const ray = rays[i];
          const flicker = reducedMotionRef.current
            ? 0.85
            : 0.65 + 0.35 * Math.sin(now * 0.0028 * ray.speed + ray.phase);
          const a = ray.angle + time * 0.1;
          const rStart = coreR * 1.01;
          const rEnd = coreR * (1.06 + ray.length * current.rays * flicker * 0.94);
          const x1 = cx + Math.cos(a) * rStart;
          const y1 = cy + Math.sin(a) * rStart;
          const x2 = cx + Math.cos(a) * rEnd;
          const y2 = cy + Math.sin(a) * rEnd;

          const rg = ctx.createLinearGradient(x1, y1, x2, y2);
          rg.addColorStop(0, rgba(current.coreRim, 0.82 * current.rays * flicker));
          rg.addColorStop(0.35, rgba(current.primary, 0.45 * current.rays * flicker));
          rg.addColorStop(1, rgba(current.secondary, 0));
          ctx.strokeStyle = rg;
          ctx.lineWidth = ray.width;
          ctx.beginPath();
          ctx.moveTo(x1, y1);
          ctx.lineTo(x2, y2);
          ctx.stroke();
        }
      }

      // 5) Constelação geométrica (CONECTANDO / Ouvindo)
      if (current.constellation > 0.03) {
        const pts = nodes.map((n) => {
          const a = n.angle + time * n.speed * 2.1;
          const r = coreR * n.radiusFactor + (isVoiceActiveRef.current ? Math.sin(now * 0.008 + n.pulse) * 4 : 0);
          return {
            x: cx + Math.cos(a) * r,
            y: cy + Math.sin(a) * r,
            p: 0.6 + 0.4 * Math.sin(now * 0.003 + n.pulse),
          };
        });

        const maxDist = coreR * 1.05;
        ctx.lineWidth = 0.8;
        for (let i = 0; i < pts.length; i += 1) {
          for (let j = i + 1; j < pts.length; j += 1) {
            const dx = pts[i].x - pts[j].x;
            const dy = pts[i].y - pts[j].y;
            const d = Math.hypot(dx, dy);
            if (d < maxDist) {
              const linkAlpha = (1 - d / maxDist) * 0.34 * current.constellation;
              ctx.strokeStyle = rgba(current.primary, linkAlpha);
              ctx.beginPath();
              ctx.moveTo(pts[i].x, pts[i].y);
              ctx.lineTo(pts[j].x, pts[j].y);
              ctx.stroke();
            }
          }
        }

        for (let i = 0; i < pts.length; i += 1) {
          ctx.fillStyle = rgba(current.coreRim, 0.78 * current.constellation * pts[i].p);
          ctx.beginPath();
          ctx.arc(pts[i].x, pts[i].y, 1.85, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // 6) Anéis concêntricos de precisão (PENSANDO / SINTETIZANDO / CONCLUÍDO)
      if (current.rings > 0.03) {
        [1.34, 1.62, 1.92].forEach((factor, idx) => {
          ctx.strokeStyle = rgba(current.primary, (0.26 - idx * 0.055) * current.rings);
          ctx.lineWidth = idx === 0 ? 1.05 : 0.7;
          if (idx === 1) ctx.setLineDash([4, 9]);
          else ctx.setLineDash([]);
          const rot = time * (idx % 2 === 0 ? 0.14 : -0.1);
          ctx.beginPath();
          ctx.arc(cx, cy, coreR * factor, rot, Math.PI * 2 + rot);
          ctx.stroke();
        });
        ctx.setLineDash([]);
      }

      // 7) Campo de partículas orbitais
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < particles.length; i += 1) {
        const pt = particles[i];
        const a = pt.angle + time * pt.speedFactor * (0.42 + 0.58 / pt.radiusFactor);
        const wobble = Math.sin(now * 0.0014 + pt.phase) * coreR * (0.04 + current.doubtWobble * 0.05);
        const r = coreR * pt.radiusFactor + wobble;
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r * (0.94 + pt.drift * 0.24);

        const distFade = Math.max(0.04, 1 - (pt.radiusFactor - 1.0) / 2.2);
        const alpha = pt.alpha * distFade * (0.44 + 0.56 * current.nebulaIntensity);
        const color =
          pt.depth > 0.68 ? current.coreRim : pt.depth > 0.28 ? current.primary : current.secondary;

        ctx.fillStyle = rgba(color, alpha);
        ctx.beginPath();
        ctx.arc(x, y, pt.size, 0, Math.PI * 2);
        ctx.fill();
      }

      // 8) Flare anamórfico horizontal (EXPLICANDO)
      if (current.flare > 0.03) {
        const flareW =
          coreR * (2.65 + (isVoiceActiveRef.current ? Math.sin(now * 0.015) * 0.2 : 0));
        const flareGrad = ctx.createLinearGradient(cx - flareW, cy, cx + flareW, cy);
        flareGrad.addColorStop(0.0, rgba(current.primary, 0));
        flareGrad.addColorStop(0.28, rgba(current.primary, 0.26 * current.flare));
        flareGrad.addColorStop(0.5, rgba(current.coreRim, 0.9 * current.flare));
        flareGrad.addColorStop(0.72, rgba(current.primary, 0.26 * current.flare));
        flareGrad.addColorStop(1.0, rgba(current.primary, 0));

        ctx.fillStyle = flareGrad;
        ctx.beginPath();
        ctx.ellipse(cx, cy, flareW, 2.4 + current.flare * 2.2, 0, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();

      // 9) Núcleo negro absoluto (Horizonte de Eventos) com halo irregular em Dúvida
      ctx.save();
      ctx.fillStyle = '#020204';
      ctx.beginPath();
      ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
      ctx.fill();

      const rimGrad = ctx.createLinearGradient(cx - coreR, cy - coreR, cx + coreR, cy + coreR);
      rimGrad.addColorStop(0, rgba(current.coreRim, 0.98));
      rimGrad.addColorStop(0.45, rgba(current.primary, 0.95));
      rimGrad.addColorStop(0.75, rgba(current.coreRim, 0.85));
      rimGrad.addColorStop(1, rgba(current.primary, 0.78));

      ctx.shadowColor = rgba(current.primary, 0.95);
      ctx.shadowBlur = 26 + (isVoiceActiveRef.current ? 12 : 0);
      ctx.strokeStyle = rimGrad;
      ctx.lineWidth = 2.6;
      ctx.beginPath();
      if (current.doubtWobble > 0.05) {
        const segs = 90;
        for (let i = 0; i <= segs; i += 1) {
          const theta = (Math.PI * 2 * i) / segs;
          const irreg =
            Math.sin(theta * 5 + now * 0.0022) * 2.6 * current.doubtWobble +
            Math.cos(theta * 3 - now * 0.0016) * 1.8 * current.doubtWobble;
          const x = cx + Math.cos(theta) * (coreR + 0.8 + irreg);
          const y = cy + Math.sin(theta) * (coreR + 0.8 + irreg);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.closePath();
      } else {
        ctx.arc(cx, cy, coreR + 0.8, 0, Math.PI * 2);
      }
      ctx.stroke();

      ctx.shadowBlur = 8;
      ctx.shadowColor = rgba(current.coreRim, 0.9);
      ctx.strokeStyle = rgba(current.coreRim, 0.92);
      ctx.lineWidth = 1.0;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR - 0.5, 0, Math.PI * 2);
      ctx.stroke();

      ctx.shadowBlur = 0;
      const innerShadow = ctx.createRadialGradient(cx, cy, coreR * 0.7, cx, cy, coreR);
      innerShadow.addColorStop(0, 'rgba(0,0,0,0.98)');
      innerShadow.addColorStop(1, rgba(current.primary, 0.14));
      ctx.fillStyle = innerShadow;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR - 1, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();

      // 10) Interrogação etérea flutuante (DÚVIDA)
      if (current.questionMark > 0.04) {
        const floatY = reducedMotionRef.current ? 0 : Math.sin(now * 0.0026) * 5;
        ctx.save();
        ctx.font = `300 ${Math.round(coreR * 0.45)}px Cinzel, Georgia, serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.shadowColor = rgba(current.primary, 0.9);
        ctx.shadowBlur = 14;
        ctx.fillStyle = rgba(current.coreRim, 0.88 * current.questionMark);
        ctx.fillText('?', cx, cy - coreR * 1.46 + floatY);
        ctx.restore();
      }

      rafId = window.requestAnimationFrame(draw);
    };

    rafId = window.requestAnimationFrame(draw);

    return () => {
      window.removeEventListener('resize', resize);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  return (
    <div className={`reactor-stage ${compact ? 'compact' : ''}`} aria-hidden="true">
      <canvas ref={canvasRef} className="reactor-canvas" />
    </div>
  );
}
