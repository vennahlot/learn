// A coordinate plane for lessons: an SVG redrawn from a state object on every change.
//
// Plane(host, {
//   x: [min, max], y: [min, max], unit: px per unit (default 40),
//   state: {...},                               // shared with draw, handles and sliders
//   draw(g, state),                             // draw with g.grid, g.arrow, g.seg, g.line, g.dot, g.star, g.text, g.poly, g.shade
//   handles: [{key, color, snap}],              // draggable points stored in state[key] as [x, y]
//   tap(point), tapSnap,                        // called with the snapped point when the plane is tapped
//   onChange(state),
// }) -> {svg, state, redraw(), lock()}
'use strict';
const Plane = (() => {
  const NS = 'http://www.w3.org/2000/svg';
  const C = { blue: '#2563eb', orange: '#c2410c', ink: '#111827', purple: '#7c3aed', gray: '#9ca3af',
    green: '#059669', gold: '#d4a017', red: '#dc2626' };
  const mul = (M, v) => [M[0][0] * v[0] + M[0][1] * v[1], M[1][0] * v[0] + M[1][1] * v[1]];

  function make(host, o) {
    const xr = o.x || [-5, 5], yr = o.y || [-4, 4], U = o.unit || 40;
    const W = (xr[1] - xr[0]) * U, H = (yr[1] - yr[0]) * U;
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('class', 'plane' + (o.handles || o.tap ? ' live' : ''));
    host.appendChild(svg);
    const state = o.state || {};
    const px = ([x, y]) => [(x - xr[0]) * U, (yr[1] - y) * U];
    const put = (tag, attrs, text) => {
      const e = document.createElementNS(NS, tag);
      for (const k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
      if (text != null) e.textContent = text;
      svg.appendChild(e);
      return e;
    };
    const K = Math.max(xr[1] - xr[0], yr[1] - yr[0]) + 2;  // long enough to cross the view

    const g = {
      C, U, mul,
      // Integer grid and axes. With M, also the grid moved by the matrix M.
      // shift moves the whole grid (used to show a transformation that is not linear).
      grid({ M, shift, axes = true } = {}) {
        if (shift) { const s0 = shift; M = M || [[1, 0], [0, 1]]; const m = M; M = null;
          g.grid({ axes });
          const T = p => { const q = mul(m, p); return [q[0] + s0[0], q[1] + s0[1]]; };
          for (let k = -K; k <= K; k++) {
            g.seg(T([k, -K]), T([k, K]), { color: k ? '#c7d7fb' : '#7c9cf0', w: k ? 1 : 1.4 });
            g.seg(T([-K, k]), T([K, k]), { color: k ? '#c7d7fb' : '#7c9cf0', w: k ? 1 : 1.4 });
          }
          return;
        }
        for (let k = Math.floor(Math.min(xr[0], yr[0])) - 1; k <= Math.ceil(Math.max(xr[1], yr[1])) + 1; k++) {
          if (k >= xr[0] && k <= xr[1]) g.seg([k, yr[0]], [k, yr[1]], { color: M ? '#f3f4f6' : '#eceef1', w: 1 });
          if (k >= yr[0] && k <= yr[1]) g.seg([xr[0], k], [xr[1], k], { color: M ? '#f3f4f6' : '#eceef1', w: 1 });
        }
        if (M) for (let k = -K; k <= K; k++) {
          g.seg(mul(M, [k, -K]), mul(M, [k, K]), { color: k ? '#c7d7fb' : '#7c9cf0', w: k ? 1 : 1.4 });
          g.seg(mul(M, [-K, k]), mul(M, [K, k]), { color: k ? '#c7d7fb' : '#7c9cf0', w: k ? 1 : 1.4 });
        }
        if (axes) { g.seg([xr[0], 0], [xr[1], 0], { color: '#9ca3af', w: 1 }); g.seg([0, yr[0]], [0, yr[1]], { color: '#9ca3af', w: 1 }); }
      },
      seg(a, b, { color = C.gray, w = 1.5, dash, opacity } = {}) {
        const [x1, y1] = px(a), [x2, y2] = px(b);
        put('line', { x1, y1, x2, y2, stroke: color, 'stroke-width': w, 'stroke-dasharray': dash ? '5 4' : null, opacity });
      },
      line(d, opts) { g.seg([-K * d[0], -K * d[1]], [K * d[0], K * d[1]], opts); },
      arrow(to, { from = [0, 0], color = C.ink, label, w = 2.5, dash, opacity, labelAt } = {}) {
        const [x1, y1] = px(from), [x2, y2] = px(to), L = Math.hypot(x2 - x1, y2 - y1);
        if (L < 2) { put('circle', { cx: x1, cy: y1, r: 4, fill: color, opacity }); }
        else {
          const ux = (x2 - x1) / L, uy = (y2 - y1) / L, h = Math.min(12, L * 0.5), s = h * 0.45;
          put('line', { x1, y1, x2: x2 - ux * h * 0.8, y2: y2 - uy * h * 0.8, stroke: color, 'stroke-width': w,
            'stroke-dasharray': dash ? '6 4' : null, opacity });
          put('polygon', { points: `${x2},${y2} ${x2 - ux * h - uy * s},${y2 - uy * h + ux * s} ${x2 - ux * h + uy * s},${y2 - uy * h - ux * s}`, fill: color, opacity });
        }
        if (label) {
          const at = labelAt ? px(labelAt) : [x2, y2], dx = L ? (x2 - x1) / L : 0, dy = L ? (y2 - y1) / L : -1;
          put('text', { x: at[0] + dx * 10 + (dx < -0.3 ? -4 : 4), y: at[1] + dy * 10 + (dy > 0.3 ? 12 : -4),
            fill: color, 'font-size': 14, 'font-weight': 600, 'text-anchor': dx < -0.3 ? 'end' : 'start', opacity }, label);
        }
      },
      dot(p, { color = C.ink, r = 4.5, ring } = {}) {
        const [cx, cy] = px(p);
        put('circle', ring ? { cx, cy, r: r + 3, fill: 'none', stroke: color, 'stroke-width': 2.5 } : { cx, cy, r, fill: color });
      },
      star(p, { color = C.gold, r = 10 } = {}) {
        const [cx, cy] = px(p);
        const pts = Array.from({ length: 10 }, (_, i) => {
          const a = Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.45 : r;
          return `${cx + rr * Math.cos(a)},${cy - rr * Math.sin(a)}`;
        });
        put('polygon', { points: pts.join(' '), fill: color });
      },
      text(p, s, { color = C.ink, size = 14, dx = 6, dy = -6, anchor = 'start', weight = 600 } = {}) {
        const [x, y] = px(p);
        put('text', { x: x + dx, y: y + dy, fill: color, 'font-size': size, 'font-weight': weight, 'text-anchor': anchor }, s);
      },
      shade(fill = 'rgba(37,99,235,.07)') { put('rect', { x: 0, y: 0, width: W, height: H, fill }); },
      poly(pts, { fill = 'rgba(37,99,235,.10)', stroke = 'none' } = {}) {
        put('polygon', { points: pts.map(p => px(p).join(',')).join(' '), fill, stroke });
      },
    };

    function redraw() {
      svg.textContent = '';
      o.draw(g, state);
      if (!locked) for (const h of o.handles || []) {
        const [cx, cy] = px(state[h.key]);
        put('circle', { cx, cy, r: 8, fill: h.color || C.ink, stroke: '#fff', 'stroke-width': 2.5 });
      }
    }

    let grab = null, locked = false;
    const toMath = e => {
      const r = svg.getBoundingClientRect();
      return [xr[0] + (e.clientX - r.left) * W / r.width / U, yr[1] - (e.clientY - r.top) * H / r.height / U];
    };
    const snap = (p, s = 1) => [Math.max(xr[0], Math.min(xr[1], Math.round(p[0] / s) * s)) + 0,
      Math.max(yr[0], Math.min(yr[1], Math.round(p[1] / s) * s)) + 0];
    svg.addEventListener('pointerdown', e => {
      if (locked) return;
      const p = toMath(e), r = svg.getBoundingClientRect(), reach = 24 * W / r.width / U;
      let best = null, bd = reach;
      for (const h of o.handles || []) {
        const d = Math.hypot(p[0] - state[h.key][0], p[1] - state[h.key][1]);
        if (d <= bd) { bd = d; best = h; }   // on a tie, the handle drawn on top wins
      }
      if (best) grab = best; else if (o.tap) grab = 'tap'; else return;
      svg.setPointerCapture(e.pointerId);
      e.preventDefault();
    });
    svg.addEventListener('pointermove', e => {
      if (!grab || grab === 'tap') return;
      const p = snap(toMath(e), grab.snap);
      const old = state[grab.key];
      if (old[0] === p[0] && old[1] === p[1]) return;
      state[grab.key] = p;
      redraw();
      if (o.onChange) o.onChange(state);
    });
    const release = e => {
      if (grab === 'tap') o.tap(snap(toMath(e), o.tapSnap));
      grab = null;
    };
    svg.addEventListener('pointerup', release);
    svg.addEventListener('pointercancel', () => { grab = null; });

    redraw();
    return { svg, state, redraw, lock() { locked = true; svg.classList.remove('live'); redraw(); } };
  }
  make.C = C;
  make.mul = mul;
  return make;
})();
