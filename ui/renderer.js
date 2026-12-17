const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');

const W = 1080;
const H = 1920;

let TIMELINE = null;
let KEY_SET = new Set();

const ACCENTS = {
  crimson: { stroke: '#ff6b57', glow: 'rgba(255, 107, 87, 0.35)', text: '#ffb4a8' },
  amber:   { stroke: '#f59e0b', glow: 'rgba(245, 158, 11, 0.35)', text: '#fde68a' },
  cyan:    { stroke: '#38bdf8', glow: 'rgba(56, 189, 248, 0.35)', text: '#bae6fd' },
  emerald: { stroke: '#34d399', glow: 'rgba(52, 211, 153, 0.35)', text: '#a7f3d0' },
};

function cleanTok(s) {
  return String(s || '').toLowerCase().replace(/[^a-z0-9áéíóúüñ%]+/gi, '');
}

function roundRectPath(x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function easeOutBack(x) {
  const t = Math.max(0, Math.min(1, x));
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}

function drawSymptomIcon(type, cx, cy, color) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = 5;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  if (type === 'headache') {
    ctx.beginPath();
    ctx.arc(0, 4, 24, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(-6, -26);
    ctx.lineTo(4, -10);
    ctx.lineTo(-4, -10);
    ctx.lineTo(6, 6);
    ctx.stroke();
  } else if (type === 'dizziness') {
    for (let r = 8; r <= 28; r += 10) {
      ctx.beginPath();
      ctx.arc(0, 0, r, 0.2, Math.PI * 1.65);
      ctx.stroke();
    }
  } else if (type === 'vision') {
    ctx.beginPath();
    ctx.ellipse(-10, 0, 22, 13, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.globalAlpha = 0.55;
    ctx.beginPath();
    ctx.ellipse(10, 0, 22, 13, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.globalAlpha = 1.0;
    ctx.beginPath();
    ctx.arc(-10, 0, 5, 0, Math.PI * 2);
    ctx.arc(10, 0, 5, 0, Math.PI * 2);
    ctx.fill();
  } else if (type === 'weakness') {
    ctx.beginPath();
    ctx.moveTo(-22, -16);
    ctx.lineTo(0, -16);
    ctx.lineTo(18, 12);
    ctx.lineTo(18, 26);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(8, 16);
    ctx.lineTo(18, 26);
    ctx.lineTo(28, 16);
    ctx.stroke();
  } else if (type === 'speech') {
    roundRectPath(-26, -20, 52, 34, 10);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(-14, -3);
    ctx.lineTo(-4, -10);
    ctx.lineTo(4, 4);
    ctx.lineTo(14, -3);
    ctx.stroke();
  } else {
    // Emergency cross
    ctx.fillRect(-7, -22, 14, 44);
    ctx.fillRect(-22, -7, 44, 14);
  }
  ctx.restore();
}

// ============================================================================
// 2D EDITORIAL SCENE 1: RARE COMPLICATION / UNCERTAIN RISK ANGIOGRAM SCAN
// ============================================================================
function drawRiskAngiogramScene(u, timeSec) {
  const bg = ctx.createRadialGradient(W / 2, H * 0.48, 80, W / 2, H * 0.48, 920);
  bg.addColorStop(0, '#1e2530');
  bg.addColorStop(0.55, '#12141a');
  bg.addColorStop(1, '#0b0c10');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Subtle diagnostic grid
  ctx.strokeStyle = 'rgba(125, 211, 252, 0.06)';
  ctx.lineWidth = 1.5;
  for (let x = 90; x < W; x += 90) {
    ctx.beginPath(); ctx.moveTo(x, 340); ctx.lineTo(x, 1680); ctx.stroke();
  }
  for (let y = 360; y < 1680; y += 90) {
    ctx.beginPath(); ctx.moveTo(60, y); ctx.lineTo(W - 60, y); ctx.stroke();
  }

  // Animated Orbital Probability Rings
  const cx = W / 2;
  const cy = 890;
  for (let i = 0; i < 3; i++) {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(timeSec * (0.28 + i * 0.14) * (i % 2 === 0 ? 1 : -1));
    ctx.strokeStyle = i === 0 ? 'rgba(245, 158, 11, 0.52)' : 'rgba(56, 189, 248, 0.34)';
    ctx.lineWidth = 4 - i;
    ctx.setLineDash([70 + i * 30, 42]);
    ctx.beginPath();
    ctx.arc(0, 0, 210 + i * 74, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  // Stylized Glowing Cerebral Angiogram Vessel Tree (smooth Bezier paths)
  ctx.save();
  ctx.translate(cx, cy);
  ctx.shadowColor = '#f59e0b';
  ctx.shadowBlur = 24;
  ctx.strokeStyle = '#fbbf24';
  ctx.lineWidth = 6;
  ctx.lineCap = 'round';
  const branches = [
    [[0, 180], [-10, 60], [-85, -10], [-145, -85]],
    [[0, 180], [10, 60], [85, -15], [150, -90]],
    [[0, 80], [-40, 10], [-125, 35], [-175, -10]],
    [[0, 80], [45, 5], [120, 30], [175, -20]],
    [[0, 50], [-18, -45], [-55, -135], [-20, -195]],
    [[0, 50], [22, -45], [60, -135], [35, -190]],
  ];
  const reveal = Math.min(1, u * 1.4);
  for (const pts of branches) {
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    ctx.bezierCurveTo(pts[1][0], pts[1][1], pts[2][0], pts[2][1], pts[3][0], pts[3][1]);
    ctx.setLineDash([420]);
    ctx.lineDashOffset = 420 * (1 - reveal);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.restore();

  // Pulsing Question / Uncertainty Telemetry Card
  const ui = TIMELINE.ui;
  const cardX = 110;
  const cardY = 1280;
  const cardW = 860;
  const cardH = 265;
  ctx.save();
  roundRectPath(cardX, cardY, cardW, cardH, 26);
  ctx.fillStyle = 'rgba(16, 18, 24, 0.92)';
  ctx.fill();
  ctx.strokeStyle = 'rgba(245, 158, 11, 0.72)';
  ctx.lineWidth = 3;
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.fillStyle = '#fbbf24';
  ctx.font = '800 24px Liberation Sans, DejaVu Sans, sans-serif';
  ctx.fillText(ui.riskTitle, W / 2, cardY + 64);

  ctx.fillStyle = '#fdf8ef';
  ctx.font = '900 40px Liberation Sans, DejaVu Sans, sans-serif';
  ctx.fillText(ui.riskSub, W / 2, cardY + 124);

  // Animated Uncertainty Range Bar
  const barX = cardX + 90;
  const barY = cardY + 168;
  const barW = cardW - 180;
  roundRectPath(barX, barY, barW, 16, 8);
  ctx.fillStyle = 'rgba(255, 255, 255, 0.12)';
  ctx.fill();

  const scanPos = barX + (0.15 + 0.55 * (0.5 + 0.5 * Math.sin(timeSec * 2.2))) * barW;
  const gBar = ctx.createLinearGradient(barX, 0, barX + barW, 0);
  gBar.addColorStop(0, 'rgba(56,189,248,0.15)');
  gBar.addColorStop(0.5, '#f59e0b');
  gBar.addColorStop(1, 'rgba(239,68,68,0.2)');
  roundRectPath(scanPos - 90, barY, 180, 16, 8);
  ctx.fillStyle = gBar;
  ctx.fill();

  ctx.fillStyle = 'rgba(226, 232, 240, 0.8)';
  ctx.font = '700 21px Liberation Sans, DejaVu Sans, sans-serif';
  ctx.fillText(ui.riskStat, W / 2, cardY + 230);
  ctx.restore();
}

// ============================================================================
// 2D EDITORIAL SCENE 2: 6-CARD EMERGENCY WARNING SYMPTOM GRID
// ============================================================================
function drawEmergencySymptomsScene(u, timeSec) {
  const bg = ctx.createRadialGradient(W / 2, H * 0.45, 60, W / 2, H * 0.45, 960);
  bg.addColorStop(0, '#321414');
  bg.addColorStop(0.6, '#170d0e');
  bg.addColorStop(1, '#0d090a');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  const ui = TIMELINE.ui;
  ctx.textAlign = 'center';
  ctx.fillStyle = '#ff8a7a';
  ctx.font = '900 28px Liberation Sans, DejaVu Sans, sans-serif';
  ctx.fillText(ui.emergencyBanner, W / 2, 465);

  const cols = 2;
  const gapX = 28;
  const gapY = 28;
  const cardW = 446;
  const cardH = 310;
  const startX = (W - (cols * cardW + gapX)) / 2;
  const startY = 515;

  ui.symptoms.forEach((sym, idx) => {
    const col = idx % cols;
    const row = Math.floor(idx / cols);
    const cx = startX + col * (cardW + gapX);
    const cy = startY + row * (cardH + gapY);

    const delay = idx * 0.085;
    const localP = Math.max(0, Math.min(1, (u - delay) / 0.16));
    const scale = easeOutBack(localP);
    if (localP <= 0.01) return;

    const is911 = sym.code === '911';
    const pulse = is911 ? 0.5 + 0.5 * Math.sin(timeSec * 8) : 0;

    ctx.save();
    ctx.translate(cx + cardW / 2, cy + cardH / 2);
    ctx.scale(scale, scale);
    ctx.translate(-cardW / 2, -cardH / 2);

    roundRectPath(0, 0, cardW, cardH, 26);
    ctx.fillStyle = is911 ? `rgba(220, 38, 38, ${0.28 + pulse * 0.14})` : 'rgba(24, 16, 17, 0.92)';
    ctx.fill();
    ctx.strokeStyle = is911 ? '#f87171' : 'rgba(255, 190, 160, 0.34)';
    ctx.lineWidth = is911 ? 3.5 : 2.5;
    ctx.stroke();

    // Top row: code + pulsing dot
    ctx.textAlign = 'left';
    ctx.fillStyle = is911 ? '#fca5a5' : '#fbbf24';
    ctx.font = '900 22px Liberation Sans, DejaVu Sans, sans-serif';
    ctx.fillText((is911 ? '▲ ' : '● ') + sym.code, 28, 46);

    // Center custom vector icon
    drawSymptomIcon(sym.icon, cardW / 2, 132, is911 ? '#fca5a5' : '#ff8a7a');

    // Bottom title
    ctx.textAlign = 'center';
    ctx.fillStyle = '#fdf8ef';
    ctx.font = '900 31px Liberation Sans, DejaVu Sans, sans-serif';
    ctx.fillText(sym.title, cardW / 2, 256);

    ctx.restore();
  });
}

// ============================================================================
// TRANSPARENT OVERLAY: TOP CAPTIONS + PROGRESS HAIRLINE + LOWER-THIRD BADGE
// ============================================================================
function drawOverlay(timeSec, frameIdx) {
  ctx.clearRect(0, 0, W, H);
  const totalFrames = TIMELINE.meta.total_frames;

  // 1. Soft dark top gradient scrim so captions always read cleanly over 3D
  const scrim = ctx.createLinearGradient(0, 0, 0, 390);
  scrim.addColorStop(0, 'rgba(10, 9, 11, 0.92)');
  scrim.addColorStop(0.65, 'rgba(10, 9, 11, 0.62)');
  scrim.addColorStop(1, 'rgba(10, 9, 11, 0)');
  ctx.fillStyle = scrim;
  ctx.fillRect(0, 0, W, 390);

  // 2. Top progress hairline
  const barX = 72;
  const barY = 44;
  const barW = W - 144;
  roundRectPath(barX, barY, barW, 5, 3);
  ctx.fillStyle = 'rgba(255, 255, 255, 0.16)';
  ctx.fill();
  const prog = Math.min(1, Math.max(0, frameIdx / Math.max(1, totalFrames - 1)));
  roundRectPath(barX, barY, Math.max(6, barW * prog), 5, 3);
  ctx.fillStyle = '#ff7b6b';
  ctx.fill();

  // 3. Word-locked top-band captions
  const phrases = TIMELINE.phrases || [];
  let active = null;
  for (const p of phrases) {
    if (timeSec >= p.start - 0.04 && timeSec <= (p.displayEnd || p.end + 0.15)) {
      active = p;
      break;
    }
  }
  if (active && active.words && active.words.length) {
    const words = active.words;
    const fontSize = 52;
    const lineHeight = 68;
    const maxW = 910;
    const gap = 16;

    // Wrap words into 1-2 centered lines
    const lines = [];
    let curLine = [];
    let curW = 0;
    for (const w of words) {
      ctx.font = `900 ${fontSize}px Liberation Sans, DejaVu Sans, sans-serif`;
      const tw = ctx.measureText(w.text).width + 20;
      if (curLine.length > 0 && curW + gap + tw > maxW) {
        lines.push({ items: curLine, totalW: curW });
        curLine = [{ w, tw }];
        curW = tw;
      } else {
        curLine.push({ w, tw });
        curW += (curLine.length > 1 ? gap : 0) + tw;
      }
    }
    if (curLine.length) lines.push({ items: curLine, totalW: curW });

    const startY = 215 - ((lines.length - 1) * lineHeight) / 2;
    lines.forEach((ln, li) => {
      let x = (W - ln.totalW) / 2;
      const y = startY + li * lineHeight;
      for (const item of ln.items) {
        const w = item.w;
        const isCurrent = timeSec >= w.start - 0.03 && timeSec <= w.end + 0.08;
        const isPast = timeSec > w.end + 0.08;
        const isKey = KEY_SET.has(cleanTok(w.text));

        ctx.save();
        ctx.font = `${isCurrent ? 900 : 700} ${fontSize}px Liberation Sans, DejaVu Sans, sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';

        const cx = x + item.tw / 2;
        if (isCurrent && isKey) {
          roundRectPath(x - 6, y - 33, item.tw + 12, 66, 12);
          ctx.fillStyle = 'rgba(56, 189, 248, 0.22)';
          ctx.fill();
          ctx.strokeStyle = 'rgba(125, 211, 252, 0.94)';
          ctx.lineWidth = 2.8;
          ctx.stroke();
        }

        ctx.shadowColor = 'rgba(0, 0, 0, 0.85)';
        ctx.shadowBlur = 14;
        ctx.shadowOffsetY = 4;
        ctx.fillStyle = isCurrent
          ? (isKey ? '#7dd3fc' : '#ffffff')
          : isPast
            ? 'rgba(248, 244, 236, 0.88)'
            : 'rgba(218, 212, 202, 0.45)';
        ctx.fillText(w.text, cx, y);
        ctx.restore();

        x += item.tw + gap;
      }
    });
  }

  // 4. Lower-third anatomical callout badge (only for shots with non-empty badge)
  const shots = TIMELINE.shots || [];
  const shot = shots.find((s) => frameIdx >= s.start_frame && frameIdx < s.end_frame);
  if (shot && shot.badge) {
    const localF = frameIdx - shot.start_frame;
    const remF = shot.end_frame - frameIdx;
    const fade = Math.min(1, localF / 8, remF / 6);
    const ac = ACCENTS[shot.accent] || ACCENTS.amber;

    ctx.save();
    ctx.globalAlpha = Math.max(0, Math.min(1, fade));
    ctx.font = '800 26px Liberation Sans, DejaVu Sans, sans-serif';
    const textW = ctx.measureText(shot.badge).width;
    const pillW = Math.min(920, textW + 76);
    const pillH = 62;
    const px = (W - pillW) / 2;
    const py = 1715;

    roundRectPath(px, py, pillW, pillH, 16);
    ctx.fillStyle = 'rgba(12, 11, 14, 0.86)';
    ctx.fill();
    ctx.strokeStyle = ac.stroke;
    ctx.lineWidth = 2.5;
    ctx.stroke();

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#fdf8ef';
    ctx.fillText(shot.badge, W / 2, py + pillH / 2 + 1);
    ctx.restore();
  }
}

window.initTimeline = (tl) => {
  TIMELINE = tl;
  KEY_SET = new Set((tl.keyWords || []).map(cleanTok));
  window.__READY__ = true;
};

window.renderShotFrame = (sceneName, localFrame, totalFrames, fps) => {
  ctx.clearRect(0, 0, W, H);
  const u = Math.min(1, Math.max(0, localFrame / Math.max(1, totalFrames - 1)));
  const timeSec = localFrame / fps;
  if (sceneName === 'risk_angiogram_2d') {
    drawRiskAngiogramScene(u, timeSec);
  } else if (sceneName === 'emergency_symptoms_2d') {
    drawEmergencySymptomsScene(u, timeSec);
  }
};

window.renderOverlayFrame = (frameIdx) => {
  const fps = TIMELINE.meta.fps;
  drawOverlay(frameIdx / fps, frameIdx);
};
