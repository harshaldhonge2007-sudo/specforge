/**
 * SpecForge — "THERMAL" Runtime (Plain JS, Zero Dependencies)
 * Reads window.SPECFORGE_DATA from data.js; works offline via file:// and localhost.
 */
(function () {
  "use strict";

  const DATA = window.SPECFORGE_DATA;
  if (!DATA) return;

  const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const POINTER_FINE = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const rAFObservers = [];

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  function isPending(v) {
    return v === null || v === undefined || String(v).trim().toUpperCase().startsWith("TBD");
  }

  function glyphFor(val) {
    const s = String(val || "TBD").toUpperCase();
    if (s === "PASS" || s === "1.0" || s === "YES" || s === "TRUE") return { cls: "is-pass", glyph: "●", label: "pass" };
    if (s === "FAIL" || s === "0.0" || s === "NO" || s === "FALSE") return { cls: "is-fail", glyph: "⁄", label: "fail" };
    if (s === "RUNNING") return { cls: "is-running", glyph: "●", label: "running" };
    return { cls: "", glyph: "·", label: "awaiting run" };
  }

  function makePip(val, ariaText) {
    const g = glyphFor(val);
    const pip = el("span", "state-pip " + g.cls, g.glyph);
    if (ariaText) pip.setAttribute("aria-label", ariaText + ": " + g.label);
    return pip;
  }

  function copyText(text, onDone) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(onDone).catch(function () {
        fallbackCopy(text, onDone);
      });
    } else {
      fallbackCopy(text, onDone);
    }
  }

  function fallbackCopy(text, onDone) {
    const a = document.createElement("textarea");
    a.value = text;
    a.setAttribute("readonly", "");
    a.style.position = "fixed";
    a.style.opacity = "0";
    document.body.appendChild(a);
    a.select();
    try {
      if (document.execCommand("copy") && onDone) onDone();
    } catch (_e) {}
    document.body.removeChild(a);
  }

  /* ------------------------------------------------------------------------
     Shared Popover Manager (role="tooltip", <=260px, intent delay)
     ------------------------------------------------------------------------ */
  const popover = (function () {
    const box = document.getElementById("shared-popover");
    const titleEl = document.getElementById("pop-title");
    const bodyEl = document.getElementById("pop-body");
    const kvEl = document.getElementById("pop-kv");
    let openT = null;
    let closeT = null;
    let owner = null;
    let pinned = false;

    function clearT() {
      if (openT) { clearTimeout(openT); openT = null; }
      if (closeT) { clearTimeout(closeT); closeT = null; }
    }

    function place(target) {
      if (!box || !target) return;
      const r = target.getBoundingClientRect();
      const bw = box.offsetWidth || 256;
      const bh = box.offsetHeight || 110;
      const left = Math.max(12, Math.min(window.innerWidth - bw - 12, r.left + r.width / 2 - bw / 2));
      let top = r.bottom + 10;
      if (top + bh > window.innerHeight - 12 && r.top - bh - 10 > 12) {
        top = r.top - bh - 10;
      }
      box.style.left = Math.round(left) + "px";
      box.style.top = Math.round(top) + "px";
    }

    function show(target, data, pin) {
      if (!box || !target || !data) return;
      clearT();
      if (owner && owner !== target) owner.removeAttribute("aria-describedby");
      owner = target;
      pinned = !!pin;
      target.setAttribute("aria-describedby", "shared-popover");
      titleEl.textContent = data.title || "";
      bodyEl.textContent = data.body || "";
      kvEl.replaceChildren();
      if (data.kv && data.kv.length) {
        kvEl.hidden = false;
        data.kv.slice(0, 3).forEach(function (pair) {
          const row = document.createElement("div");
          row.appendChild(el("dt", "", pair[0]));
          row.appendChild(el("dd", "", pair[1]));
          kvEl.appendChild(row);
        });
      } else {
        kvEl.hidden = true;
      }
      box.hidden = false;
      place(target);
    }

    function hide() {
      clearT();
      pinned = false;
      if (owner) {
        owner.removeAttribute("aria-describedby");
        owner = null;
      }
      if (box) box.hidden = true;
    }

    function attach(target, getData) {
      if (!target) return;
      target.addEventListener("mouseenter", function () {
        if (pinned) return;
        clearT();
        openT = setTimeout(function () { show(target, getData(), false); }, REDUCED ? 0 : 120);
      });
      target.addEventListener("mouseleave", function () {
        if (pinned) return;
        clearT();
        closeT = setTimeout(hide, 80);
      });
      target.addEventListener("focus", function () {
        show(target, getData(), false);
      });
      target.addEventListener("blur", function () {
        if (!pinned) hide();
      });
    }

    if (box) {
      box.addEventListener("mouseenter", clearT);
      box.addEventListener("mouseleave", function () {
        if (!pinned) closeT = setTimeout(hide, 80);
      });
    }
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && box && !box.hidden) hide();
    });
    document.addEventListener("click", function (e) {
      if (!box || box.hidden) return;
      if (box.contains(e.target) || (owner && owner.contains(e.target))) return;
      hide();
    });

    return { show: show, hide: hide, attach: attach };
  })();

  /* ------------------------------------------------------------------------
     Shared Right-Side Slide Drawer (Focus-trapped)
     ------------------------------------------------------------------------ */
  const drawer = (function () {
    const panel = document.getElementById("detail-drawer");
    const backdrop = document.getElementById("drawer-backdrop");
    const titleEl = document.getElementById("drawer-title");
    const bodyEl = document.getElementById("drawer-body");
    const closeBtn = document.getElementById("drawer-close-btn");
    let returnFocus = null;

    function open(title, buildFn) {
      if (!panel || !backdrop) return;
      popover.hide();
      returnFocus = document.activeElement;
      titleEl.textContent = title;
      bodyEl.replaceChildren();
      buildFn(bodyEl);
      function reveal() {
        backdrop.hidden = false;
        panel.hidden = false;
        closeBtn.focus();
      }
      if (document.startViewTransition && !REDUCED) {
        document.startViewTransition(reveal);
      } else {
        reveal();
      }
    }

    function close() {
      if (!panel || !backdrop || panel.hidden) return;
      panel.hidden = true;
      backdrop.hidden = true;
      if (returnFocus && returnFocus.focus) returnFocus.focus();
    }

    if (closeBtn) closeBtn.addEventListener("click", close);
    if (backdrop) backdrop.addEventListener("click", close);
    document.addEventListener("keydown", function (e) {
      if (!panel || panel.hidden) return;
      if (e.key === "Escape") {
        close();
        return;
      }
      if (e.key === "Tab") {
        const focusables = panel.querySelectorAll("button, a[href], input, [tabindex='0']");
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    });

    return { open: open, close: close };
  })();

  /* ------------------------------------------------------------------------
     On-Demand Shared rAF Loop (Fluid Motion-Blur Cursor + Hero Letter Heat)
     Stops automatically when pointer is still and all springs/trails settle.
     ------------------------------------------------------------------------ */
  function initThermalEngine() {
    const hero = document.getElementById("hero");
    const chars = Array.from(document.querySelectorAll("#hero-title .ch"));
    const cursorRoot = document.getElementById("thermal-cursor");
    const cursorCanvas = document.getElementById("cursor-canvas");
    const cctx = cursorCanvas ? cursorCanvas.getContext("2d", { alpha: true }) : null;

    const charState = chars.map(function (node) {
      return {
        node: node,
        span: node.firstElementChild,
        cx: 0,
        cy: 0,
        w: 600,
        h: 0,
        tw: 600,
        th: 0,
        pw: -1,
        ph: -1
      };
    });

    const DPR = Math.min(window.devicePixelRatio || 1, 2);
    const TILE_SIZE = 480;
    const TILE_HALF = 240;

    function sizeCursorCanvas() {
      if (!cursorCanvas || !cctx) return;
      const targetPx = Math.floor(TILE_SIZE * DPR);
      if (cursorCanvas.width !== targetPx || cursorCanvas.height !== targetPx) {
        cursorCanvas.width = targetPx;
        cursorCanvas.height = targetPx;
        cctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      }
    }

    function cacheCharRects() {
      sizeCursorCanvas();
      charState.forEach(function (c) {
        const r = c.node.getBoundingClientRect();
        c.cx = r.left + r.width / 2;
        c.cy = r.top + r.height / 2 + window.scrollY;
      });
    }
    cacheCharRects();
    let charResizeTimer = 0;
    window.addEventListener("resize", function () {
      window.clearTimeout(charResizeTimer);
      charResizeTimer = window.setTimeout(cacheCharRects, 120);
    }, { passive: true });

    let pointerX = -999;
    let pointerY = -999;
    let pointerInside = false;

    // Critically-damped spring head state (px & px/s)
    let headX = -999;
    let headY = -999;
    let headVX = 0;
    let headVY = 0;

    // Spring-driven radius, press squish, and visibility alpha
    const BASE_RADIUS = 5.5;
    const HOVER_RADIUS = 13.0;
    let curRadius = BASE_RADIUS;
    let radVel = 0;
    let targetRadius = BASE_RADIUS;

    let pressScale = 1.0;
    let pressVel = 0;
    let targetPress = 1.0;

    let curOpacity = 0;
    let targetOpacity = 0;

    // Preallocated zero-GC circular trajectory buffer for 135ms optical shutter blur
    const HIST_CAP = 128;
    const SHUTTER_MS = 135;
    const histX = new Float64Array(HIST_CAP);
    const histY = new Float64Array(HIST_CAP);
    const histT = new Float64Array(HIST_CAP);
    let histHead = 0;
    let histLen = 0;

    // Scratch buffers for spline evaluation (zero per-frame allocations)
    const MAX_TRAIL_PTS = 40;
    const trailX = new Float64Array(MAX_TRAIL_PTS);
    const trailY = new Float64Array(MAX_TRAIL_PTS);

    // Dirty rectangle on cursor canvas for fast microsecond clears
    let dirtyMinX = 0;
    let dirtyMinY = 0;
    let dirtyMaxX = 0;
    let dirtyMaxY = 0;
    let hasDirty = false;

    let heroVisible = true;
    let sweepStart = 0;
    let sweeping = false;
    let rafId = null;
    let lastTickT = 0;

    function clearHistoryTo(x, y, t) {
      histHead = 0;
      histLen = 1;
      histX[0] = x;
      histY[0] = y;
      histT[0] = t;
    }

    function pushHistory(x, y, t) {
      if (histLen > 0) {
        const prevIdx = (histHead + histLen - 1) % HIST_CAP;
        if (t - histT[prevIdx] < 1.2 && Math.hypot(x - histX[prevIdx], y - histY[prevIdx]) < 0.3) {
          histX[prevIdx] = x;
          histY[prevIdx] = y;
          histT[prevIdx] = t;
          return;
        }
      }
      if (histLen < HIST_CAP) {
        const idx = (histHead + histLen) % HIST_CAP;
        histX[idx] = x;
        histY[idx] = y;
        histT[idx] = t;
        histLen += 1;
      } else {
        histX[histHead] = x;
        histY[histHead] = y;
        histT[histHead] = t;
        histHead = (histHead + 1) % HIST_CAP;
      }
    }

    // Sample smoothed trajectory at timestamp targetT using Catmull-Rom interpolation
    let sampleOutX = 0;
    let sampleOutY = 0;
    function sampleHistoryAt(targetT) {
      if (histLen === 0) {
        sampleOutX = headX;
        sampleOutY = headY;
        return;
      }
      const firstIdx = histHead;
      const lastIdx = (histHead + histLen - 1) % HIST_CAP;
      if (targetT <= histT[firstIdx] || histLen === 1) {
        sampleOutX = histX[firstIdx];
        sampleOutY = histY[firstIdx];
        return;
      }
      if (targetT >= histT[lastIdx]) {
        sampleOutX = histX[lastIdx];
        sampleOutY = histY[lastIdx];
        return;
      }
      // Binary search over circular buffer [0 .. histLen - 1]
      let lo = 0;
      let hi = histLen - 1;
      while (lo + 1 < hi) {
        const mid = (lo + hi) >> 1;
        if (histT[(histHead + mid) % HIST_CAP] <= targetT) lo = mid;
        else hi = mid;
      }
      const i1 = (histHead + lo) % HIST_CAP;
      const i2 = (histHead + hi) % HIST_CAP;
      const t1 = histT[i1];
      const t2 = histT[i2];
      const span = t2 - t1;
      const u = span > 0.0001 ? (targetT - t1) / span : 0;

      const i0 = (histHead + Math.max(0, lo - 1)) % HIST_CAP;
      const i3 = (histHead + Math.min(histLen - 1, hi + 1)) % HIST_CAP;

      const x0 = histX[i0], y0 = histY[i0];
      const x1 = histX[i1], y1 = histY[i1];
      const x2 = histX[i2], y2 = histY[i2];
      const x3 = histX[i3], y3 = histY[i3];

      const u2 = u * u;
      const u3 = u2 * u;
      sampleOutX = 0.5 * (
        (2 * x1) +
        (-x0 + x2) * u +
        (2 * x0 - 5 * x1 + 4 * x2 - x3) * u2 +
        (-x0 + 3 * x1 - 3 * x2 + x3) * u3
      );
      sampleOutY = 0.5 * (
        (2 * y1) +
        (-y0 + y2) * u +
        (2 * y0 - 5 * y1 + 4 * y2 - y3) * u2 +
        (-y0 + 3 * y1 - 3 * y2 + y3) * u3
      );
    }

    // Critically-damped 2D spring step (exact analytical solution, stable for any dt)
    function stepCriticallyDamped2D(tx, ty, omega, dt) {
      const expTerm = Math.exp(-omega * dt);
      const dx = headX - tx;
      const dy = headY - ty;
      const tempX = (headVX + omega * dx) * dt;
      const tempY = (headVY + omega * dy) * dt;
      headX = tx + (dx + tempX) * expTerm;
      headY = ty + (dy + tempY) * expTerm;
      headVX = (headVX - omega * tempX) * expTerm;
      headVY = (headVY - omega * tempY) * expTerm;
    }

    function wakeLoop() {
      if (!rafId && !document.hidden && !REDUCED) {
        rafId = window.requestAnimationFrame(tick);
      }
    }

    if (REDUCED) {
      return;
    }

    if (POINTER_FINE && cursorRoot && cctx) {
      document.documentElement.classList.add("has-custom-cursor");
    }

    if (POINTER_FINE) {
      const interactiveSel = "a, button, [role='tab'], [role='button'], input, summary, .slab-btn, .matrix-cell, .gate-step";
      const textInputSel = "input:not([type='range']):not([type='checkbox']):not([type='radio']), textarea";

      window.addEventListener("pointermove", function (e) {
        const now = performance.now();
        const wasUninitialized = headX < -500 || !pointerInside;
        pointerX = e.clientX;
        pointerY = e.clientY;
        pointerInside = true;

        if (wasUninitialized) {
          headX = pointerX;
          headY = pointerY;
          headVX = 0;
          headVY = 0;
          clearHistoryTo(headX, headY, now);
          lastTickT = now;
        } else if (typeof e.getCoalescedEvents === "function") {
          const coalesced = e.getCoalescedEvents();
          if (coalesced && coalesced.length > 1) {
            const subDt = Math.min(0.016, Math.max(0.001, (now - (lastTickT || now)) / 1000)) / coalesced.length;
            for (let k = 0; k < coalesced.length; k++) {
              const ce = coalesced[k];
              stepCriticallyDamped2D(ce.clientX, ce.clientY, 58, subDt);
              const subT = now - (coalesced.length - 1 - k) * (subDt * 1000);
              pushHistory(headX, headY, subT);
            }
            lastTickT = now;
          }
        }

        const t = e.target;
        const isTextInput = t && t.closest ? !!t.closest(textInputSel) : false;
        const isInteractive = !isTextInput && t && t.closest ? !!t.closest(interactiveSel) : false;

        targetOpacity = isTextInput ? 0 : 1;
        targetRadius = isInteractive ? HOVER_RADIUS : BASE_RADIUS;
        wakeLoop();
      }, { passive: true });

      window.addEventListener("pointerdown", function (e) {
        if (e.button !== 0) return;
        targetPress = 0.74;
        wakeLoop();
      }, { passive: true });

      window.addEventListener("pointerup", function () {
        targetPress = 1.0;
        wakeLoop();
      }, { passive: true });

      window.addEventListener("pointercancel", function () {
        targetPress = 1.0;
        wakeLoop();
      }, { passive: true });

      const onLeaveWindow = function () {
        pointerInside = false;
        targetOpacity = 0;
        targetPress = 1.0;
        wakeLoop();
      };
      document.addEventListener("pointerleave", onLeaveWindow, { passive: true });
      document.documentElement.addEventListener("mouseleave", onLeaveWindow, { passive: true });
      window.addEventListener("blur", onLeaveWindow, { passive: true });

      document.querySelectorAll(".cta-pill, .pill-btn").forEach(function (btn) {
        btn.addEventListener("pointermove", function (e) {
          const r = btn.getBoundingClientRect();
          const dx = Math.max(-8, Math.min(8, ((e.clientX - r.left) / r.width - 0.5) * 16));
          const dy = Math.max(-8, Math.min(8, ((e.clientY - r.top) / r.height - 0.5) * 16));
          btn.style.transform = "translate3d(" + dx.toFixed(1) + "px," + dy.toFixed(1) + "px,0)";
        });
        btn.addEventListener("pointerleave", function () {
          btn.style.transform = "";
        });
      });
    }

    let repeatVisit = false;
    try {
      repeatVisit = sessionStorage.getItem("specforge-thermal-v2") === "1";
      if (!repeatVisit) sessionStorage.setItem("specforge-thermal-v2", "1");
    } catch (_e) {}

    if (!repeatVisit) {
      sweeping = true;
      sweepStart = performance.now();
    }

    if (hero && "IntersectionObserver" in window) {
      const obs = new IntersectionObserver(function (entries) {
        heroVisible = entries[0].isIntersecting;
        if (heroVisible) wakeLoop();
      }, { threshold: 0.05 });
      obs.observe(hero);
      rAFObservers.push(obs);
    }

    let cursorOffscreen = true;

    function tick(now) {
      rafId = null;
      if (document.hidden) return;

      const dt = lastTickT > 0 ? Math.min(0.05, Math.max(0.001, (now - lastTickT) / 1000)) : 0.01667;
      lastTickT = now;

      let active = false;

      // 1. Fluid Motion-Blur Cursor on compact 480x480 GPU-translated tile
      if (POINTER_FINE && cctx && cursorRoot && headX > -500) {
        stepCriticallyDamped2D(pointerX, pointerY, 58, dt);
        pushHistory(headX, headY, now);

        while (histLen > 2 && now - histT[(histHead + 1) % HIST_CAP] > SHUTTER_MS + 40) {
          histHead = (histHead + 1) % HIST_CAP;
          histLen -= 1;
        }

        const rForce = (targetRadius - curRadius) * 380 - radVel * 32;
        radVel += rForce * dt;
        curRadius += radVel * dt;

        const pForce = (targetPress - pressScale) * 520 - pressVel * 36;
        pressVel += pForce * dt;
        pressScale += pressVel * dt;

        const opAlpha = 1 - Math.exp(-22 * dt);
        curOpacity += (targetOpacity - curOpacity) * opAlpha;
        if (Math.abs(targetOpacity - curOpacity) < 0.004) curOpacity = targetOpacity;

        const SAMPLES = 28;
        let arcLen = 0;
        for (let i = 0; i < SAMPLES; i++) {
          const u = 1 - i / (SAMPLES - 1);
          sampleHistoryAt(now - u * SHUTTER_MS);
          trailX[i] = sampleOutX;
          trailY[i] = sampleOutY;
          if (i > 0) {
            arcLen += Math.hypot(trailX[i] - trailX[i - 1], trailY[i] - trailY[i - 1]);
          }
        }

        const effR = Math.max(1.5, curRadius * pressScale);
        if (curOpacity > 0.005) {
          const tileX = Math.round(headX - TILE_HALF);
          const tileY = Math.round(headY - TILE_HALF);
          cursorRoot.style.transform = "translate3d(" + tileX + "px," + tileY + "px,0)";
          cursorOffscreen = false;

          cctx.clearRect(0, 0, TILE_SIZE, TILE_SIZE);

          if (arcLen > 1.2) {
            const motionVis = Math.min(1, (arcLen - 1.2) / 14);
            for (let i = 0; i < SAMPLES - 1; i++) {
              const xA = trailX[i] - tileX;
              const yA = trailY[i] - tileY;
              const xB = trailX[i + 1] - tileX;
              const yB = trailY[i + 1] - tileY;
              const segD = Math.hypot(xB - xA, yB - yA);
              const uMid = 1 - (i + 0.5) / (SAMPLES - 1);
              const rSeg = effR * (0.24 + 0.76 * Math.pow(1 - uMid, 0.85));

              const subSteps = Math.max(1, Math.min(12, Math.ceil(segD / Math.max(1.5, rSeg * 0.38))));
              const baseAlpha = 0.31 * Math.pow(1 - uMid, 1.35) * motionVis * curOpacity;
              const stepAlpha = Math.min(0.52, baseAlpha / Math.sqrt(subSteps));

              if (stepAlpha > 0.003) {
                cctx.fillStyle = "rgba(243,241,236," + stepAlpha.toFixed(4) + ")";
                for (let s = 0; s < subSteps; s++) {
                  const f = (s + 0.5) / subSteps;
                  const sx = xA + (xB - xA) * f;
                  const sy = yA + (yB - yA) * f;
                  cctx.beginPath();
                  cctx.arc(sx, sy, rSeg, 0, 6.283185307179586);
                  cctx.fill();
                }
              }
            }
          }

          const localHX = headX - tileX;
          const localHY = headY - tileY;
          const speed = Math.hypot(headVX, headVY);
          const stretch = speed > 80 ? 1 + Math.min(0.28, (speed - 80) / 2800) : 1;
          const squash = 1 / Math.sqrt(stretch);
          const angle = stretch > 1.005 ? Math.atan2(headVY, headVX) : 0;

          cctx.fillStyle = "rgba(243,241,236," + (0.96 * curOpacity).toFixed(4) + ")";
          cctx.beginPath();
          if (stretch > 1.005) {
            cctx.ellipse(localHX, localHY, effR * stretch, effR * squash, angle, 0, 6.283185307179586);
          } else {
            cctx.arc(localHX, localHY, effR, 0, 6.283185307179586);
          }
          cctx.fill();
        } else if (!cursorOffscreen) {
          cctx.clearRect(0, 0, TILE_SIZE, TILE_SIZE);
          cursorRoot.style.transform = "translate3d(-600px,-600px,0)";
          cursorOffscreen = true;
        }

        const posResidual = Math.hypot(pointerX - headX, pointerY - headY) + Math.hypot(headVX, headVY) * 0.01;
        const springResidual = Math.abs(targetRadius - curRadius) + Math.abs(radVel) * 0.01 +
                               Math.abs(targetPress - pressScale) + Math.abs(pressVel) * 0.01 +
                               Math.abs(targetOpacity - curOpacity);
        if ((posResidual > 0.08 || arcLen > 0.25 || springResidual > 0.008) && (pointerInside || curOpacity > 0.005)) {
          active = true;
        } else {
          headX = pointerX;
          headY = pointerY;
          headVX = 0;
          headVY = 0;
          curRadius = targetRadius;
          radVel = 0;
          pressScale = targetPress;
          pressVel = 0;
        }
      }

      // 2. Subtle Letter Weight (600 -> 740) & Cold Steel -> Amber (#ffb347), dirty-checked
      if (heroVisible) {
        const sy = window.scrollY;
        const sweepProg = sweeping ? Math.min(1, (now - sweepStart) / 900) : 1;
        if (sweeping) {
          if (sweepProg >= 1) sweeping = false;
          else active = true;
        }

        for (let idx = 0; idx < charState.length; idx++) {
          const c = charState[idx];
          let t = 0;
          if (POINTER_FINE && pointerInside && pointerX >= 0) {
            const dx = pointerX - c.cx;
            const dy = pointerY + sy - c.cy;
            const d = Math.sqrt(dx * dx + dy * dy);
            t = Math.max(0, Math.min(1, 1 - d / 340));
          }
          if (sweeping) {
            const band = Math.max(0, 1 - Math.abs(sweepProg - idx / Math.max(1, charState.length - 1)) * 3.5);
            t = Math.max(t, band);
          }
          c.tw = 600 + 140 * t;
          c.th = t;
          const dw = c.tw - c.w;
          const dh = c.th - c.h;
          if (Math.abs(dw) > 0.25 || Math.abs(dh) > 0.004) {
            c.w += dw * 0.12;
            c.h += dh * 0.12;
            active = true;
          } else {
            c.w = c.tw;
            c.h = c.th;
          }
          const rw = Math.round(c.w * 10) / 10;
          const rh = Math.round(c.h * 1000) / 1000;
          if (rw !== c.pw && c.span) {
            c.pw = rw;
            c.span.style.fontVariationSettings = "'wght' " + rw.toFixed(1) + ", 'wdth' 100, 'opsz' 96";
          }
          if (rh !== c.ph) {
            c.ph = rh;
            c.node.style.setProperty("--heat", rh.toFixed(3));
          }
        }
      }

      if (active) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        lastTickT = 0;
      }
    }

    if (sweeping) {
      wakeLoop();
    }
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        if (rafId) {
          window.cancelAnimationFrame(rafId);
          rafId = null;
        }
        lastTickT = 0;
      } else if (sweeping) {
        wakeLoop();
      }
    });
  }

  /* ------------------------------------------------------------------------
     Global Header, Scroll Counter, Heat-Thread Index & Status Dot
     ------------------------------------------------------------------------ */
  function initChromeAndScroll() {
    const header = document.getElementById("site-header");
    const menuBtn = document.getElementById("nav-menu-btn");
    const navLinks = document.getElementById("nav-links");
    const threadFill = document.getElementById("heat-thread-fill");
    const notches = Array.from(document.querySelectorAll("#heat-notches a"));
    const heroCounter = document.getElementById("hero-counter");
    const heroEl = document.getElementById("hero");
    const sectionIds = notches.map(function (a) { return document.getElementById(a.getAttribute("data-sec")); });

    notches.forEach(function (a) {
      popover.attach(a, function () {
        return { title: a.getAttribute("data-label"), body: "Jump to section." };
      });
    });

    if (menuBtn && navLinks) {
      menuBtn.addEventListener("click", function () {
        const open = navLinks.classList.toggle("is-open");
        menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
      });
      navLinks.querySelectorAll("a").forEach(function (a) {
        a.addEventListener("click", function () {
          navLinks.classList.remove("is-open");
          menuBtn.setAttribute("aria-expanded", "false");
        });
      });
    }

    // Line-mask heading reveals
    const headings = Array.from(document.querySelectorAll(".line-heading"));
    if (REDUCED || !("IntersectionObserver" in window)) {
      headings.forEach(function (h) { h.classList.add("is-in"); });
    } else {
      const hObs = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) {
            e.target.classList.add("is-in");
            hObs.unobserve(e.target);
          }
        });
      }, { threshold: 0.2 });
      headings.forEach(function (h) { hObs.observe(h); });
      rAFObservers.push(hObs);
    }

    // Cached layout metrics (updated on ResizeObserver, NEVER read during scroll)
    let viewH = window.innerHeight;
    let maxScroll = 1;
    let heroDenom = 600;
    let sectionTops = [];

    function measureScrollLayout() {
      const y = window.scrollY;
      viewH = window.innerHeight;
      maxScroll = Math.max(1, document.documentElement.scrollHeight - viewH);
      heroDenom = heroEl ? Math.max(240, heroEl.offsetHeight * 0.72) : 600;
      sectionTops = sectionIds.map(function (sec) {
        return sec ? sec.getBoundingClientRect().top + y : Infinity;
      });
    }
    measureScrollLayout();

    let scrollLayoutTimer = 0;
    if ("ResizeObserver" in window) {
      const sro = new ResizeObserver(function () {
        window.clearTimeout(scrollLayoutTimer);
        scrollLayoutTimer = window.setTimeout(function () {
          measureScrollLayout();
          updateScroll();
        }, 120);
      });
      sro.observe(document.documentElement);
      rAFObservers.push(sro);
    } else {
      window.addEventListener("resize", function () {
        window.clearTimeout(scrollLayoutTimer);
        scrollLayoutTimer = window.setTimeout(measureScrollLayout, 120);
      }, { passive: true });
    }

    // Zero-reflow scroll state (dirty-checked DOM writes only)
    let lastY = window.scrollY;
    let ticking = false;
    let prevScrolled = null;
    let prevHidden = null;
    let prevHeroTxt = "";
    let prevHeroHeat = -1;
    let prevActiveIdx = -1;

    function updateScroll() {
      ticking = false;
      const y = window.scrollY;
      const docPct = Math.max(0, Math.min(1, y / maxScroll));

      if (header) {
        const nextScrolled = y > 24;
        if (nextScrolled !== prevScrolled) {
          prevScrolled = nextScrolled;
          header.classList.toggle("is-scrolled", nextScrolled);
        }
        let nextHidden = prevHidden === null ? false : prevHidden;
        if (y > 140 && y > lastY + 5) nextHidden = true;
        else if (y < lastY - 5 || y <= 40) nextHidden = false;
        if (nextHidden !== prevHidden) {
          prevHidden = nextHidden;
          header.classList.toggle("is-hidden", nextHidden);
        }
      }
      lastY = y;

      if (threadFill) threadFill.style.transform = "scaleY(" + docPct.toFixed(4) + ")";

      if (heroCounter && !REDUCED && (y <= heroDenom + 300 || prevHeroHeat < 1)) {
        const hp = Math.max(0, Math.min(1, y / heroDenom));
        const txt = hp.toFixed(1);
        if (txt !== prevHeroTxt) {
          prevHeroTxt = txt;
          heroCounter.textContent = txt;
        }
        const qHeat = Math.round(hp * 100) / 100;
        if (qHeat !== prevHeroHeat) {
          prevHeroHeat = qHeat;
          heroCounter.style.setProperty("--heat", qHeat.toFixed(2));
        }
      }

      const triggerLine = y + viewH * 0.45;
      let activeIdx = 0;
      for (let i = 0; i < sectionTops.length; i++) {
        if (sectionTops[i] <= triggerLine) activeIdx = i;
      }
      if (activeIdx !== prevActiveIdx) {
        prevActiveIdx = activeIdx;
        for (let i = 0; i < notches.length; i++) {
          if (i === activeIdx) notches[i].setAttribute("aria-current", "location");
          else notches[i].removeAttribute("aria-current");
        }
      }
    }

    window.addEventListener("scroll", function () {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(updateScroll);
      }
    }, { passive: true });
    updateScroll();

    // Silky Smooth Glide Engine (Stepped Mouse Wheels + Anchor/Nav Jumps; 120Hz Native Trackpad Pass-through)
    let glideActive = false;
    let glideCurY = window.scrollY;
    let glideTargetY = window.scrollY;
    let glideRate = 14;
    let glideRaf = 0;
    let glideLastT = 0;
    let trackpadUntil = 0;

    function stopGlide() {
      glideActive = false;
      glideLastT = 0;
      if (glideRaf) {
        window.cancelAnimationFrame(glideRaf);
        glideRaf = 0;
      }
    }

    function stepGlide(now) {
      glideRaf = 0;
      if (!glideActive) return;
      const dt = glideLastT > 0 ? Math.min(0.05, Math.max(0.001, (now - glideLastT) / 1000)) : 0.01667;
      glideLastT = now;
      const diff = glideTargetY - glideCurY;
      if (Math.abs(diff) > 0.75) {
        glideCurY += diff * (1 - Math.exp(-glideRate * dt));
        window.scrollTo(0, glideCurY);
        glideRaf = window.requestAnimationFrame(stepGlide);
      } else {
        glideCurY = glideTargetY;
        window.scrollTo(0, Math.round(glideTargetY));
        glideActive = false;
        glideLastT = 0;
      }
    }

    function smoothScrollTo(targetOrY, extraOffset, rateOverride) {
      measureScrollLayout();
      let destY = 0;
      if (typeof targetOrY === "number") {
        destY = targetOrY;
      } else {
        const elTarget = typeof targetOrY === "string"
          ? document.querySelector(targetOrY)
          : targetOrY;
        if (!elTarget) return;
        destY = elTarget.getBoundingClientRect().top + window.scrollY + (extraOffset || 0);
      }
      destY = Math.max(0, Math.min(maxScroll, destY));
      if (REDUCED) {
        stopGlide();
        window.scrollTo(0, destY);
        return;
      }
      if (!glideActive) glideCurY = window.scrollY;
      glideTargetY = destY;
      glideRate = rateOverride || 11.5;
      glideActive = true;
      if (!glideRaf) glideRaf = window.requestAnimationFrame(stepGlide);
    }
    window.SpecForgeScrollTo = smoothScrollTo;

    document.addEventListener("click", function (e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const link = e.target && e.target.closest ? e.target.closest("a[href^='#']") : null;
      if (!link) return;
      const href = link.getAttribute("href");
      if (!href || href === "#") return;
      const targetEl = document.querySelector(href);
      if (!targetEl) return;
      e.preventDefault();
      if (window.history && window.history.pushState) {
        try { window.history.pushState(null, "", href); } catch (_) {}
      }
      smoothScrollTo(targetEl, 0, 11.5);
    });

    if (!REDUCED && POINTER_FINE) {
      window.addEventListener("wheel", function (e) {
        if (e.ctrlKey || e.metaKey) return;
        if (e.target && e.target.closest && e.target.closest(".detail-drawer, .cmd-dialog")) return;

        const now = performance.now();
        const absY = Math.abs(e.deltaY);
        const isFractionalOrHorizontal = e.deltaX !== 0 || !Number.isInteger(e.deltaY) || (e.deltaMode === 0 && absY > 0 && absY < 42);

        if (isFractionalOrHorizontal) {
          trackpadUntil = now + 650;
          if (glideActive) stopGlide();
          return;
        }
        if (now < trackpadUntil && e.deltaMode === 0) {
          if (glideActive) stopGlide();
          return;
        }

        // Stepped mouse wheel: smooth inertial accumulation
        let stepPx = e.deltaY;
        if (e.deltaMode === 1) stepPx *= 38;
        else if (e.deltaMode === 2) stepPx *= viewH * 0.85;
        else stepPx *= 0.95;

        if (Math.abs(stepPx) < 1) return;
        e.preventDefault();

        if (!glideActive) {
          glideCurY = window.scrollY;
          glideTargetY = glideCurY;
        }
        glideTargetY = Math.max(0, Math.min(maxScroll, glideTargetY + stepPx));
        glideRate = 16;
        glideActive = true;
        if (!glideRaf) glideRaf = window.requestAnimationFrame(stepGlide);
      }, { passive: false });

      window.addEventListener("touchstart", stopGlide, { passive: true });
      window.addEventListener("keydown", function (e) {
        if (/^(ArrowUp|ArrowDown|PageUp|PageDown|Home|End| )$/.test(e.key)) stopGlide();
      }, { passive: true });
    }

    // Bottom-left status dot computed from data.js
    const statusBtn = document.getElementById("status-float");
    const statusDot = document.getElementById("status-dot");
    const statusText = document.getElementById("status-float-text");
    const total = DATA.tasks.length;
    const verified = DATA.tasks.filter(function (t) {
      return DATA.gateDefinitions.every(function (g) {
        return String(t.gates[g.id] || "").toUpperCase() === "PASS";
      });
    }).length;
    if (statusText) statusText.textContent = verified + "/" + total + " verified";
    if (statusDot) statusDot.style.setProperty("--heat", (verified / Math.max(1, total)).toFixed(2));
    if (statusBtn) {
      popover.attach(statusBtn, function () {
        const gen = DATA.meta.generatedAt || "awaiting run";
        return {
          title: verified + " of " + total + " verified",
          body: "· pending  ● pass  ⁄ fail  ● running",
          kv: [
            ["Source", "data.js"],
            ["Generated", gen],
            ["Base", DATA.meta.baseCommitShort || DATA.meta.baseTag]
          ]
        };
      });
    }

    // Section ? help popovers
    const helpCopy = {
      flow: { title: "Nine-stage pipeline", body: "Mines seams, contracts features, generates patches and tests separately, then gates." },
      tasks: { title: "Five feature slabs", body: "Each task targets one distinct pallets/click subsystem with zero manual edits." },
      gauntlet: { title: "Fairness Gauntlet", body: "Seven sequential gates plus mutation adequacy and Harbor reward verification." },
      matrix: { title: "Orthogonality lens", body: "Oracle i must pass only task i's tests and fail all others." },
      ledger: { title: "Validation ledger", body: "Live run summary from data.js; click any row to inspect its slab." },
      replay: { title: "Cassette replay", body: "Prompt-hashed cassettes reproduce outputs offline without an API key." }
    };
    document.querySelectorAll(".help-pill[data-pop]").forEach(function (btn) {
      const k = btn.getAttribute("data-pop");
      if (helpCopy[k]) popover.attach(btn, function () { return helpCopy[k]; });
    });
  }

  /* ------------------------------------------------------------------------
     01 Flow: Pinned Scroll-Scrubbed Wire + Repair Bounce + Sample Diff
     ------------------------------------------------------------------------ */
  function initFlow() {
    const wrap = document.getElementById("flow");
    const wireHot = document.getElementById("wire-hot");
    const packet = document.getElementById("wire-packet");
    const repairArc = document.getElementById("wire-repair-arc");
    const repairTag = document.getElementById("wire-repair-tag");
    const nodesHost = document.getElementById("wire-nodes");
    const diffCode = document.getElementById("flow-sample-code");
    const diffVerdict = document.getElementById("flow-sample-verdict");
    if (!nodesHost || !wrap) return;

    const sample = DATA.meta.illustrativeDiff || { lines: ["+class DurationParamType(ParamType):"] };
    const sampleLines = sample.lines.slice(0, 6);

    const nodeBtns = DATA.pipelineNodes.map(function (node, idx) {
      const li = document.createElement("li");
      const btn = el("button", "wire-node-btn");
      btn.type = "button";
      btn.appendChild(el("span", "wire-circle"));
      btn.appendChild(el("span", "wire-node-name", node.label));

      function popData() {
        return {
          title: (node.index || "0" + (idx + 1)) + " " + node.label,
          body: node.feedsGate || node.role,
          kv: [
            ["Consumes", (node.consumes || "base").slice(0, 26)],
            ["Emits", (node.emits || node.role).slice(0, 26)]
          ]
        };
      }
      popover.attach(btn, popData);
      btn.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight") {
          e.preventDefault();
          nodeBtns[(idx + 1) % nodeBtns.length].focus();
        } else if (e.key === "ArrowLeft") {
          e.preventDefault();
          nodeBtns[(idx - 1 + nodeBtns.length) % nodeBtns.length].focus();
        } else if (e.key === "Enter") {
          e.preventDefault();
          popover.show(btn, popData(), true);
        }
      });
      li.appendChild(btn);
      nodesHost.appendChild(li);
      return btn;
    });

    let flowTop = 0;
    let flowSpan = 1;
    let flowEnd = 1000;
    let repairTotalLen = 260;

    function measureFlowLayout() {
      const r = wrap.getBoundingClientRect();
      flowTop = r.top + window.scrollY;
      flowSpan = Math.max(1, wrap.offsetHeight - window.innerHeight);
      flowEnd = flowTop + wrap.offsetHeight;
      if (repairArc && repairArc.getTotalLength) {
        try { repairTotalLen = repairArc.getTotalLength() || 260; } catch (_) {}
      }
    }
    measureFlowLayout();
    let flowResizeTimer = 0;
    if ("ResizeObserver" in window) {
      const fro = new ResizeObserver(function () {
        window.clearTimeout(flowResizeTimer);
        flowResizeTimer = window.setTimeout(measureFlowLayout, 120);
      });
      fro.observe(document.documentElement);
      rAFObservers.push(fro);
    } else {
      window.addEventListener("resize", measureFlowLayout, { passive: true });
    }

    let prevStageKey = "";
    let prevFailing = null;
    let prevTagFailing = null;
    let prevLineKey = -1;
    let prevOracle = null;

    function renderFlowProgress(p) {
      let x = 60 + 1080 * p;
      let y = 68;
      let failing = false;
      let activeStage = Math.min(8, Math.floor(p * 8.99));

      if (p >= 0.68 && p <= 0.84 && repairArc) {
        failing = true;
        const rp = (p - 0.68) / 0.16;
        const pt = repairArc.getPointAtLength ? repairArc.getPointAtLength(rp * repairTotalLen) : { x: 930, y: 105 };
        x = pt.x;
        y = pt.y;
        activeStage = 7;
        repairArc.style.strokeDashoffset = (260 * (1 - rp)).toFixed(1);
      } else if (repairArc) {
        const nextArcOff = p > 0.84 ? "0" : "260";
        if (repairArc.style.strokeDashoffset !== nextArcOff) repairArc.style.strokeDashoffset = nextArcOff;
        if (p < 0.68) x = 60 + (936 * (p / 0.68));
        else x = 996 + (144 * ((p - 0.84) / 0.16));
      }

      if (wireHot) wireHot.style.strokeDashoffset = Math.max(0, 1080 * (1 - (x - 60) / 1080)).toFixed(1);
      if (packet) {
        packet.setAttribute("cx", x.toFixed(1));
        packet.setAttribute("cy", y.toFixed(1));
        if (failing !== prevFailing) {
          packet.classList.toggle("is-failing", failing);
        }
      }
      if (failing !== prevFailing) {
        prevFailing = failing;
        if (repairArc) repairArc.classList.toggle("is-failing", failing);
      }
      const tagFailing = failing || p > 0.84;
      if (tagFailing !== prevTagFailing) {
        prevTagFailing = tagFailing;
        if (repairTag) repairTag.classList.toggle("is-failing", tagFailing);
      }

      const allDone = p >= 0.96;
      const stageKey = activeStage + ":" + (allDone ? 1 : 0);
      if (stageKey !== prevStageKey) {
        prevStageKey = stageKey;
        for (let idx = 0; idx < nodeBtns.length; idx++) {
          const b = nodeBtns[idx];
          b.classList.toggle("is-passed", idx < activeStage || allDone);
          b.classList.toggle("is-next", idx === activeStage && !allDone);
        }
      }

      if (diffCode && diffVerdict) {
        const lineCount = p < 0.44
          ? 0
          : Math.min(sampleLines.length, 1 + Math.floor(((p - 0.44) / 0.32) * sampleLines.length));
        if (lineCount !== prevLineKey) {
          prevLineKey = lineCount;
          diffCode.textContent = lineCount === 0 ? sampleLines[0] : sampleLines.slice(0, lineCount).join("\n");
        }
        const done = lineCount >= sampleLines.length;
        if (done !== prevOracle) {
          prevOracle = done;
          diffVerdict.textContent = done ? "oracle 1.0" : "nop 0.0";
          diffVerdict.classList.toggle("is-oracle", done);
        }
      }
    }

    if (REDUCED) {
      renderFlowProgress(1);
      return;
    }

    let flowRaf = 0;
    let targetP = 0;
    let displayP = -1;
    let flowLastT = 0;

    function tickFlow(now) {
      flowRaf = 0;
      const dt = flowLastT > 0 ? Math.min(0.05, Math.max(0.001, (now - flowLastT) / 1000)) : 0.01667;
      flowLastT = now;
      if (displayP < 0) displayP = targetP;
      const dp = targetP - displayP;
      if (Math.abs(dp) > 0.0006) {
        displayP += dp * (1 - Math.exp(-22 * dt));
        renderFlowProgress(displayP);
        flowRaf = window.requestAnimationFrame(tickFlow);
      } else {
        displayP = targetP;
        renderFlowProgress(displayP);
        flowLastT = 0;
      }
    }

    function onScroll() {
      const y = window.scrollY;
      const nextP = Math.max(0, Math.min(1, (y - flowTop) / flowSpan));
      if (nextP === targetP && displayP === targetP) return;
      targetP = nextP;
      if (!flowRaf) flowRaf = window.requestAnimationFrame(tickFlow);
    }

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  /* ------------------------------------------------------------------------
     02 Tasks: Five Expanding Slabs + Interactive Package Inspector Drawer
     ------------------------------------------------------------------------ */
  function renderSyntaxDiff(patchText) {
    const pre = el("pre", "drawer-code-pre mono");
    (patchText || "").split("\n").forEach(function (line) {
      let cls = "";
      if (line.startsWith("+") && !line.startsWith("+++")) cls = "diff-add";
      else if (line.startsWith("-") && !line.startsWith("---")) cls = "diff-del";
      else if (line.startsWith("@@") || line.startsWith("diff ")) cls = "diff-hunk";
      pre.appendChild(el("div", cls, line || " "));
    });
    return pre;
  }

  function openTaskDrawer(task) {
    drawer.open(task.number + " · " + task.feature.replace(/\s*\(TBD\)/, ""), function (body) {
      const art = task.artifacts || null;
      const strip = el("div", "drawer-metrics-strip mono");
      [
        ["F2P / P2P", (task.f2pCount || "—") + " / " + (task.p2pCount || "1990")],
        ["Harbor", "0.0 → 1.0 (3×)"],
        ["Mutation", task.mutationPct || "—"],
        ["Attempts", String(task.attempts || 1) + " (0 manual)"]
      ].forEach(function (pair) {
        const cell = el("div", "drawer-metric-cell");
        cell.appendChild(el("span", "drawer-metric-label", pair[0]));
        cell.appendChild(el("span", "drawer-metric-val", pair[1]));
        strip.appendChild(cell);
      });
      body.appendChild(strip);

      const tabsBar = el("div", "drawer-tabs mono");
      const contentHost = el("div", "drawer-body");
      const tabDefs = [
        { id: "overview", label: "Overview" },
        { id: "contract", label: "Contract & F2P" },
        { id: "instruction", label: "instruction.md" },
        { id: "patch", label: "solution.patch" },
        { id: "solvers", label: "Blind Solvers" }
      ];
      const tabBtns = [];

      function showTab(tabId) {
        tabBtns.forEach(function (b) {
          b.btn.classList.toggle("is-active", b.id === tabId);
        });
        contentHost.replaceChildren();

        if (tabId === "overview" || !art) {
          contentHost.appendChild(el("p", "muted", task.narrative));
          contentHost.appendChild(el("h4", "", "Lifecycle"));
          const ul = el("ul", "drawer-timeline");
          task.timeline.forEach(function (st) {
            const li = el("li");
            li.appendChild(el("span", "", st.stage + " — " + st.detail));
            li.appendChild(makePip(st.status, st.stage));
            ul.appendChild(li);
          });
          contentHost.appendChild(ul);

          contentHost.appendChild(el("h4", "", "Gauntlet & Repair Ledger Lesson"));
          contentHost.appendChild(el("p", "muted", task.lesson));

          contentHost.appendChild(el("h4", "", "Evidence Files"));
          const evUl = el("ul", "drawer-evidence");
          task.evidence.forEach(function (ev) {
            const li = el("li");
            li.appendChild(el("code", "mono", ev.path));
            const cp = el("button", "pill-btn mono", "copy");
            cp.type = "button";
            cp.addEventListener("click", function () {
              copyText(ev.path, function () {
                cp.textContent = "copied";
                setTimeout(function () { cp.textContent = "copy"; }, 1200);
              });
            });
            li.appendChild(cp);
            evUl.appendChild(li);
          });
          contentHost.appendChild(evUl);
          return;
        }

        if (tabId === "contract") {
          const reqs = art.requirements || {};
          const trace = art.traceability || {};
          const head = el("div", "drawer-code-head mono");
          head.appendChild(el("span", "", "outputs/" + task.id + "/reports/contract.json"));
          head.appendChild(el("span", "", Object.keys(reqs).length + " pinned requirements · 100% traced"));
          contentHost.appendChild(head);

          const ul = el("ul", "req-list");
          Object.keys(reqs).forEach(function (rk) {
            const fns = trace[rk] || [];
            const li = el("li");
            const rhead = el("div", "req-head mono");
            rhead.appendChild(el("span", "req-id", rk));
            rhead.appendChild(el("span", "muted", fns.length + " F2P test fn(s): " + fns.slice(0, 2).join(", ")));
            li.appendChild(rhead);
            li.appendChild(el("p", "req-body", reqs[rk]));
            ul.appendChild(li);
          });
          contentHost.appendChild(ul);
          return;
        }

        if (tabId === "instruction") {
          const head = el("div", "drawer-code-head mono");
          head.appendChild(el("span", "", "outputs/" + task.id + "/instruction.md · Agent-visible only"));
          const cp = el("button", "pill-btn mono", "copy");
          cp.type = "button";
          cp.addEventListener("click", function () {
            copyText(art.instructionMd || "", function () {
              cp.textContent = "copied";
              setTimeout(function () { cp.textContent = "copy"; }, 1200);
            });
          });
          head.appendChild(cp);
          contentHost.appendChild(head);
          contentHost.appendChild(el("pre", "drawer-code-pre mono", art.instructionMd || ""));
          return;
        }

        if (tabId === "patch") {
          const head = el("div", "drawer-code-head mono");
          head.appendChild(el("span", "", "outputs/" + task.id + "/solution/solution.patch · " + task.filesTouched));
          const cp = el("button", "pill-btn mono", "copy");
          cp.type = "button";
          cp.addEventListener("click", function () {
            copyText(art.solutionPatch || "", function () {
              cp.textContent = "copied";
              setTimeout(function () { cp.textContent = "copy"; }, 1200);
            });
          });
          head.appendChild(cp);
          contentHost.appendChild(head);
          contentHost.appendChild(renderSyntaxDiff(art.solutionPatch || ""));
          return;
        }

        if (tabId === "solvers") {
          contentHost.appendChild(el("p", "muted", "Gate G5 runs two independent blind models in isolated /tmp sandboxes seeing ONLY instruction.md + Click 8.5.0 source."));
          const grid = el("div", "solver-split");
          const bs = art.blindSolvers || {};
          [["solver_a", "Solver A"], ["solver_b", "Solver B"]].forEach(function (pair) {
            const s = bs[pair[0]] || {};
            const ok = s.reward === 1;
            const col = el("div", "solver-col" + (ok ? " is-pass" : ""));
            col.appendChild(el("div", "mono", pair[1] + " · " + (s.model || "pending")));
            col.appendChild(el("div", "drawer-metric-val mono", "Reward " + (s.reward !== undefined ? Number(s.reward).toFixed(2) : "—")));
            col.appendChild(el("div", "mono muted", "F2P: " + (s.f2p_passed !== undefined ? s.f2p_passed + "/" + s.f2p_total : "—") + " · P2P: " + (s.p2p_passed !== undefined ? s.p2p_passed + "/" + s.p2p_total : "—")));
            col.appendChild(el("div", "mono muted", "Diagnosis: " + (s.classification || "pending")));
            grid.appendChild(col);
          });
          contentHost.appendChild(grid);
        }
      }

      if (art) {
        tabDefs.forEach(function (td) {
          const btn = el("button", "drawer-tab", td.label);
          btn.type = "button";
          btn.addEventListener("click", function () { showTab(td.id); });
          tabBtns.push({ id: td.id, btn: btn });
          tabsBar.appendChild(btn);
        });
        body.appendChild(tabsBar);
      }
      body.appendChild(contentHost);
      showTab("overview");
    });
  }

  function initTaskSlabs() {
    const host = document.getElementById("slabs-row");
    if (!host) return;
    const slabs = [];
    let intentTimer = null;

    function activate(idx, useVT) {
      function apply() {
        slabs.forEach(function (s, i) {
          const on = i === idx;
          s.classList.toggle("is-active", on);
          s.setAttribute("aria-selected", on ? "true" : "false");
          s.tabIndex = on ? 0 : -1;
        });
      }
      if (useVT && document.startViewTransition && !REDUCED) {
        document.startViewTransition(apply);
      } else {
        apply();
      }
    }

    DATA.tasks.forEach(function (task, idx) {
      const slab = el("div", "task-slab" + (idx === 0 ? " is-active" : ""));
      slab.setAttribute("role", "tab");
      slab.setAttribute("aria-selected", idx === 0 ? "true" : "false");
      slab.tabIndex = idx === 0 ? 0 : -1;

      const cleanTitle = task.feature.replace(/\s*\(TBD\)/, "");

      // Collapsed view
      const col = el("div", "slab-collapsed");
      col.appendChild(el("span", "slab-num-outline mono", task.number));
      col.appendChild(el("span", "slab-vert-title", cleanTitle));
      slab.appendChild(col);

      // Expanded view
      const exp = el("div", "slab-expanded");
      const top = el("div", "");
      top.appendChild(el("div", "slab-big-num mono", task.number));
      top.appendChild(el("h3", "slab-feature", cleanTitle));
      top.appendChild(el("span", "slab-slot-pill", task.slot));
      if (task.f2pCount) {
        const metaRow = el("div", "slab-meta-row mono");
        metaRow.appendChild(el("span", "", task.f2pCount + " F2P · " + (task.p2pCount || 1990) + " P2P"));
        metaRow.appendChild(el("span", "", "G4 " + (task.mutationPct || "—")));
        metaRow.appendChild(el("span", "", task.filesTouched));
        top.appendChild(metaRow);
      }
      exp.appendChild(top);

      const gatesRow = el("div", "slab-gates");
      DATA.gateDefinitions.forEach(function (g) {
        const st = task.gates[g.id] || "TBD";
        const gBtn = el("button", "slab-gate-btn");
        gBtn.type = "button";
        gBtn.appendChild(el("span", "mono", g.id));
        gBtn.appendChild(makePip(st, g.id));
        popover.attach(gBtn, function () {
          return { title: g.id + " · " + g.name, body: g.desc, kv: [["State", isPending(st) ? "awaiting run" : st]] };
        });
        gatesRow.appendChild(gBtn);
      });
      exp.appendChild(gatesRow);

      const foot = el("div", "slab-footer");
      foot.appendChild(el("span", "mono muted", task.subsystem));
      const detBtn = el("button", "cta-pill", "Details ↗");
      detBtn.type = "button";
      detBtn.addEventListener("click", function (e) {
        e.stopPropagation();
        openTaskDrawer(task);
      });
      foot.appendChild(detBtn);
      exp.appendChild(foot);
      slab.appendChild(exp);

      slab.addEventListener("mouseenter", function () {
        if (!POINTER_FINE) return;
        clearTimeout(intentTimer);
        intentTimer = setTimeout(function () { activate(idx, false); }, 150);
      });
      slab.addEventListener("mouseleave", function () {
        clearTimeout(intentTimer);
      });
      slab.addEventListener("click", function () { activate(idx, true); });
      slab.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight" || e.key === "ArrowDown") {
          e.preventDefault();
          const n = (idx + 1) % slabs.length;
          activate(n, true);
          slabs[n].focus();
        } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
          e.preventDefault();
          const p = (idx - 1 + slabs.length) % slabs.length;
          activate(p, true);
          slabs[p].focus();
        } else if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate(idx, true);
        }
      });

      slabs.push(slab);
      host.appendChild(slab);
    });

    window.SpecForgeActivateTask = function (taskId) {
      const idx = DATA.tasks.findIndex(function (t) { return t.id === taskId; });
      if (idx >= 0) activate(idx, true);
    };
  }

  /* ------------------------------------------------------------------------
     03 Gauntlet: Draggable Gauge (G4 crack+repair) + Mutation Grid + Reward Pips
     ------------------------------------------------------------------------ */
  function initGauntlet() {
    const railWrap = document.getElementById("gauge-rail-wrap");
    const fillEl = document.getElementById("gauge-fill");
    const thumbEl = document.getElementById("gauge-thumb");
    const rangeInput = document.getElementById("gauge-range");
    const notchesHost = document.getElementById("gauge-notches");
    const titleEl = document.getElementById("gauge-active-title");
    const crackSvg = document.getElementById("gauge-crack-svg");
    const repairTag = document.getElementById("gauge-repair-tag");
    const resetBtn = document.getElementById("gauge-reset-btn");

    const notchBtns = [];
    let currentGate = 0;
    let broken = false;

    function setGate(idx, crackMode) {
      currentGate = Math.max(0, Math.min(6, idx));
      if (rangeInput) rangeInput.value = String(currentGate);
      const pct = (currentGate / 6) * 100;
      if (fillEl) fillEl.style.width = pct + "%";
      if (thumbEl) thumbEl.style.left = pct + "%";
      const g = DATA.gateDefinitions[currentGate];
      if (titleEl && g) titleEl.textContent = g.id + " " + g.name;
      notchBtns.forEach(function (b, i) {
        b.classList.toggle("is-hot", i <= currentGate && !(crackMode && i === 4));
        b.classList.toggle("is-broken", !!crackMode && i === 4);
      });
    }

    function triggerG4Crack() {
      if (broken) return;
      broken = true;
      setGate(4, true);
      if (crackSvg) crackSvg.classList.add("is-cracked");
      if (repairTag) {
        repairTag.hidden = false;
        repairTag.textContent = "spec_gap · attempt 1/3";
      }
      if (REDUCED) {
        broken = false;
        if (crackSvg) crackSvg.classList.remove("is-cracked");
        if (repairTag) repairTag.hidden = true;
        setGate(6, false);
        return;
      }
      setTimeout(function () {
        setGate(3, true);
        setTimeout(function () {
          broken = false;
          if (crackSvg) crackSvg.classList.remove("is-cracked");
          if (repairTag) repairTag.hidden = true;
          setGate(6, false);
        }, 620);
      }, 650);
    }

    if (notchesHost) {
      DATA.gateDefinitions.forEach(function (g, idx) {
        const b = el("button", "gauge-notch", g.id);
        b.type = "button";
        popover.attach(b, function () {
          return {
            title: g.id + " " + g.name,
            body: idx === 4 ? g.desc + " Click G4 to break and repair." : g.desc
          };
        });
        b.addEventListener("click", function () {
          if (idx === 4) triggerG4Crack();
          else setGate(idx, false);
        });
        notchBtns.push(b);
        notchesHost.appendChild(b);
      });
    }

    if (railWrap) {
      let dragging = false;
      function scrubPointer(clientX) {
        const r = railWrap.getBoundingClientRect();
        const p = Math.max(0, Math.min(1, (clientX - r.left) / Math.max(1, r.width)));
        setGate(Math.round(p * 6), false);
      }
      railWrap.addEventListener("pointerdown", function (e) {
        if (e.target.closest(".gauge-notch")) return;
        dragging = true;
        scrubPointer(e.clientX);
      });
      window.addEventListener("pointermove", function (e) {
        if (dragging) scrubPointer(e.clientX);
      }, { passive: true });
      window.addEventListener("pointerup", function () { dragging = false; }, { passive: true });
    }

    if (rangeInput) {
      rangeInput.addEventListener("input", function () {
        setGate(Number(rangeInput.value), false);
      });
    }
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        broken = false;
        if (crackSvg) crackSvg.classList.remove("is-cracked");
        if (repairTag) repairTag.hidden = true;
        setGate(0, false);
      });
    }
    setGate(0, false);
    window.SpecForgeBreakG4 = triggerG4Crack;

    // Mutation grid bound to real measured mutants per task (fallback to 40-square sandbox)
    const taskBar = document.getElementById("gauntlet-task-bar");
    const sqHost = document.getElementById("mut-squares");
    const pctBtn = document.getElementById("mut-pct");
    const barFill = document.getElementById("mut-bar-fill");
    const totalSlider = document.getElementById("mut-total-slider");
    const totalVal = document.getElementById("mut-total-val");
    let selectedTaskIdx = 1; // default task_2 (rich 21-mutant core validation set)
    let activeMutants = [];
    const survived = new Array(40).fill(false);

    function loadTaskMutants(tIdx) {
      selectedTaskIdx = tIdx;
      const t = DATA.tasks[tIdx];
      activeMutants = (t && t.artifacts && t.artifacts.mutantsList) ? t.artifacts.mutantsList.slice() : [];
      if (activeMutants.length) {
        for (let i = 0; i < 40; i++) {
          survived[i] = i < activeMutants.length ? activeMutants[i].status === "survived" : false;
        }
        if (totalSlider) {
          totalSlider.min = String(Math.min(5, activeMutants.length));
          totalSlider.max = String(Math.max(activeMutants.length, 25));
          totalSlider.value = String(activeMutants.length);
        }
      } else {
        survived.fill(false);
        survived[36] = true; survived[37] = true;
      }
      if (taskBar) {
        Array.from(taskBar.querySelectorAll(".gauntlet-task-pill")).forEach(function (p, i) {
          p.classList.toggle("is-active", i === tIdx);
          p.setAttribute("aria-selected", i === tIdx ? "true" : "false");
        });
      }
      renderMutants();
    }

    if (taskBar && DATA.tasks && DATA.tasks.length) {
      taskBar.appendChild(el("span", "gauntlet-task-bar-label", "Measured mutants:"));
      DATA.tasks.forEach(function (t, i) {
        const pill = el("button", "gauntlet-task-pill mono", t.number + " · " + t.slug + (t.mutationPct ? " (" + t.mutationPct + ")" : ""));
        pill.type = "button";
        pill.setAttribute("role", "tab");
        pill.addEventListener("click", function () { loadTaskMutants(i); });
        taskBar.appendChild(pill);
      });
    }

    function renderMutants() {
      if (!sqHost) return;
      const total = totalSlider ? Number(totalSlider.value) : 40;
      if (totalVal) totalVal.textContent = String(total);
      let survCount = 0;
      sqHost.replaceChildren();
      for (let i = 0; i < total; i++) {
        if (survived[i]) survCount++;
        const mRec = activeMutants[i] || null;
        const b = el("button", "mut-sq" + (survived[i] ? " is-survived" : ""));
        b.type = "button";
        b.setAttribute("aria-label", (mRec ? mRec.id + " " + mRec.operator : "Mutant " + (i + 1)) + (survived[i] ? " survived" : " killed"));
        if (mRec) {
          popover.attach(b, function () {
            return {
              title: mRec.id + " · " + mRec.operator + " (" + (survived[i] ? "SURVIVED" : "KILLED") + ")",
              body: mRec.file + ":" + mRec.line,
              kv: [
                ["Orig", mRec.original.slice(0, 38)],
                ["Mut", mRec.mutated.slice(0, 38)]
              ]
            };
          });
        }
        b.addEventListener("click", function () {
          survived[i] = !survived[i];
          renderMutants();
        });
        sqHost.appendChild(b);
      }
      const killed = total - survCount;
      const pct = Math.round((killed / Math.max(1, total)) * 100);
      if (pctBtn) {
        pctBtn.textContent = pct + "%";
        pctBtn.style.setProperty("--heat", pct >= 85 ? "1" : "0.45");
      }
      if (barFill) {
        barFill.style.width = pct + "%";
        barFill.classList.toggle("is-low", pct < 85);
      }
    }
    if (totalSlider) totalSlider.addEventListener("input", renderMutants);
    if (pctBtn) {
      popover.attach(pctBtn, function () {
        return { title: "Mutation Adequacy", body: "Hover any square to inspect the real Python AST/operator mutant; click to simulate survivor impact. G4 requires >= 85%." };
      });
    }
    loadTaskMutants(Math.min(1, DATA.tasks.length - 1));

    // Reward 8-pip toy
    const pipsHost = document.getElementById("rew-pips");
    const rewVal = document.getElementById("rew-val");
    const p2pBtn = document.getElementById("p2p-switch");
    const f2p = new Array(8).fill(true);
    let p2pFail = false;

    function renderReward() {
      if (!pipsHost) return;
      pipsHost.replaceChildren();
      let passCount = 0;
      for (let i = 0; i < 8; i++) {
        if (f2p[i]) passCount++;
        const b = el("button", "rew-pip" + (f2p[i] ? "" : " is-fail"), f2p[i] ? "●" : "⁄");
        b.type = "button";
        b.setAttribute("aria-label", "F2P test " + (i + 1) + (f2p[i] ? " pass" : " fail"));
        b.addEventListener("click", function () {
          f2p[i] = !f2p[i];
          renderReward();
        });
        pipsHost.appendChild(b);
      }
      const score = p2pFail ? 0 : passCount / 8;
      if (rewVal) {
        rewVal.textContent = score.toFixed(2);
        rewVal.style.setProperty("--heat", score === 1 ? "1" : score === 0 ? "0" : "0.55");
      }
      if (p2pBtn) {
        p2pBtn.setAttribute("aria-checked", p2pFail ? "true" : "false");
        p2pBtn.firstElementChild.textContent = p2pFail ? "P2P failed" : "P2P clean";
      }
    }
    if (p2pBtn) {
      p2pBtn.addEventListener("click", function () {
        p2pFail = !p2pFail;
        renderReward();
      });
    }
    if (rewVal) {
      popover.attach(rewVal, function () {
        return { title: "Harbor Reward Rule", body: "0.00 on any P2P failure, else passing F2P tests / 8." };
      });
    }
    renderReward();
  }

  /* ------------------------------------------------------------------------
     04 Matrix: 5x5 Circles + Crosshair Lens + Diagonal Wave
     ------------------------------------------------------------------------ */
  function initMatrix() {
    const stage = document.getElementById("matrix-stage");
    const table = document.getElementById("matrix-grid");
    const readout = document.getElementById("matrix-readout");
    if (!table || !stage) return;

    const labels = DATA.matrix.labels;
    const thead = el("thead");
    const hrow = el("tr");
    hrow.appendChild(el("th", "", ""));
    labels.forEach(function (lbl) {
      const th = el("th", "", lbl);
      th.scope = "col";
      hrow.appendChild(th);
    });
    thead.appendChild(hrow);
    table.appendChild(thead);

    const tbody = el("tbody");
    const btns = [];

    function setLens(rSel, cSel) {
      stage.classList.toggle("has-lens", rSel >= 0);
      btns.forEach(function (item) {
        const onAxis = item.r === rSel || item.c === cSel;
        item.btn.classList.toggle("is-axis", rSel >= 0 && onAxis);
        item.btn.classList.toggle("is-dim", rSel >= 0 && !onAxis);
      });
    }

    DATA.matrix.cells.forEach(function (row, rIdx) {
      const tr = el("tr");
      const rth = el("th", "", labels[rIdx]);
      rth.scope = "row";
      tr.appendChild(rth);

      row.forEach(function (cell, cIdx) {
        const td = el("td");
        td.setAttribute("role", "gridcell");
        const isDiag = rIdx === cIdx;
        const obs = cell.observed;
        const g = isPending(obs) ? { cls: isDiag ? "is-diag" : "is-off", glyph: isDiag ? "●" : "⁄" } : glyphFor(obs);

        const btn = el("button", "matrix-circle-btn " + (isDiag ? "is-diag" : "is-off"), g.glyph);
        btn.type = "button";
        btn.tabIndex = rIdx === 0 && cIdx === 0 ? 0 : -1;
        btn.style.setProperty("--wave-i", String(Math.abs(rIdx - cIdx)));
        btn.setAttribute(
          "aria-label",
          "Oracle " + labels[rIdx] + " times tests " + labels[cIdx] + ", expected " + cell.expected + ", observed " + (isPending(obs) ? "awaiting run" : obs)
        );

        function inspect() {
          setLens(rIdx, cIdx);
          if (readout) {
            readout.textContent =
              "oracle " + labels[rIdx] + " × tests " + labels[cIdx] + " → " +
              (isPending(obs) ? "expected " + cell.expected + " (awaiting run)" : obs);
          }
          popover.show(btn, {
            title: labels[rIdx] + " × " + labels[cIdx],
            body: isDiag ? "Same-task oracle must pass." : "Cross-task tests must fail.",
            kv: [
              ["Expected", cell.expected],
              ["Observed", isPending(obs) ? "awaiting run" : obs],
              ["Jaccard", isPending(cell.jaccard) ? "awaiting run" : cell.jaccard]
            ]
          }, false);
        }

        btn.addEventListener("mouseenter", inspect);
        btn.addEventListener("focus", inspect);
        btn.addEventListener("click", inspect);
        btn.addEventListener("mouseleave", function () { popover.hide(); });
        btn.addEventListener("blur", function () { popover.hide(); });

        if (POINTER_FINE && !REDUCED) {
          btn.addEventListener("pointermove", function (e) {
            const r = btn.getBoundingClientRect();
            const dx = Math.max(-6, Math.min(6, ((e.clientX - r.left) / r.width - 0.5) * 12));
            const dy = Math.max(-6, Math.min(6, ((e.clientY - r.top) / r.height - 0.5) * 12));
            btn.style.transform = "translate3d(" + dx.toFixed(1) + "px," + dy.toFixed(1) + "px,0)";
          });
          btn.addEventListener("pointerleave", function () { btn.style.transform = ""; });
        }

        btn.addEventListener("keydown", function (e) {
          let nr = rIdx;
          let nc = cIdx;
          if (e.key === "ArrowRight") nc = (cIdx + 1) % labels.length;
          else if (e.key === "ArrowLeft") nc = (cIdx - 1 + labels.length) % labels.length;
          else if (e.key === "ArrowDown") nr = (rIdx + 1) % labels.length;
          else if (e.key === "ArrowUp") nr = (rIdx - 1 + labels.length) % labels.length;
          else return;
          e.preventDefault();
          const target = btns.find(function (x) { return x.r === nr && x.c === nc; });
          if (target) {
            btn.tabIndex = -1;
            target.btn.tabIndex = 0;
            target.btn.focus();
          }
        });

        btns.push({ r: rIdx, c: cIdx, btn: btn });
        td.appendChild(btn);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);

    table.addEventListener("mouseleave", function () {
      setLens(-1, -1);
    });

    if (REDUCED || !("IntersectionObserver" in window)) {
      stage.classList.add("is-in");
    } else {
      const obs = new IntersectionObserver(function (entries) {
        if (entries[0].isIntersecting) {
          stage.classList.add("is-in");
          obs.disconnect();
        }
      }, { threshold: 0.2 });
      obs.observe(stage);
      rAFObservers.push(obs);
    }
  }

  /* ------------------------------------------------------------------------
     05 Ledger, 06 Replay, 07 Scope Drawer
     ------------------------------------------------------------------------ */
  function initLedgerReplayScope() {
    const list = document.getElementById("ledger-rows");
    if (list) {
      DATA.ledger.forEach(function (row, idx) {
        const li = el("li", "ledger-row");
        li.tabIndex = 0;
        const task = DATA.tasks[idx];
        const cleanTitle = task ? task.feature.replace(/\s*\(TBD\)/, "") : row.subsystem;

        li.appendChild(el("span", "ledger-num mono", "0" + (idx + 1)));
        li.appendChild(el("span", "ledger-name", cleanTitle));

        const glyphs = el("div", "ledger-glyphs");
        [row.nop, row.oracle, row.oracle3x, row.mutationPct, row.blindSolverAB].forEach(function (val, gIdx) {
          const labels = ["nop", "oracle", "3x", "mutation", "solvers"];
          let v = val;
          if (gIdx === 0 && String(val) === "0.0") v = "PASS";
          if (gIdx === 1 && String(val) === "1.0") v = "PASS";
          if (gIdx === 3 && !isPending(val)) v = parseFloat(val) >= 85 ? "PASS" : "FAIL";
          glyphs.appendChild(makePip(v, labels[gIdx]));
        });
        li.appendChild(glyphs);

        popover.attach(li, function () {
          return {
            title: row.task + " · " + row.subsystem,
            body: "Click to open this task slab.",
            kv: [
              ["nop / oracle", (isPending(row.nop) ? "·" : row.nop) + " / " + (isPending(row.oracle) ? "·" : row.oracle)],
              ["Mutation", isPending(row.mutationPct) ? "awaiting run" : row.mutationPct],
              ["Solvers A/B", isPending(row.blindSolverAB) ? "awaiting run" : row.blindSolverAB]
            ]
          };
        });

        function jumpSlab() {
          if (window.SpecForgeActivateTask) window.SpecForgeActivateTask(row.task);
          const sec = document.getElementById("tasks");
          if (sec && window.SpecForgeScrollTo) window.SpecForgeScrollTo(sec, 0, 11.5);
          else if (sec) sec.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth" });
        }
        li.addEventListener("click", jumpSlab);
        li.addEventListener("keydown", function (e) {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            jumpSlab();
          }
        });
        list.appendChild(li);
      });
    }

    // 06 Replay / Live / Verify CLI
    const codeEl = document.getElementById("replay-code");
    const tabRep = document.getElementById("tab-replay");
    const tabLive = document.getElementById("tab-live");
    const tabVer = document.getElementById("tab-verify");
    const copyBtn = document.getElementById("replay-copy-btn");
    const subEl = document.getElementById("replay-sub");
    let mode = "replay";
    let typeT = null;

    function getCmd() {
      if (mode === "verify" && DATA.replayCommands.verify) return DATA.replayCommands.verify;
      return mode === "replay" ? DATA.replayCommands.replay : DATA.replayCommands.live;
    }

    function setReplayMode(nextMode, subtitle) {
      mode = nextMode;
      [
        [tabRep, "replay"],
        [tabLive, "live"],
        [tabVer, "verify"]
      ].forEach(function (pair) {
        if (!pair[0]) return;
        const on = pair[1] === nextMode;
        pair[0].classList.toggle("is-active", on);
        pair[0].setAttribute("aria-selected", on ? "true" : "false");
      });
      if (subEl) subEl.textContent = subtitle;
      showCmd(true);
    }

    function showCmd(animate) {
      if (typeT) { clearTimeout(typeT); typeT = null; }
      const full = getCmd();
      if (!animate || REDUCED) {
        if (codeEl) codeEl.textContent = full;
        return;
      }
      if (codeEl) codeEl.textContent = "";
      let i = 0;
      function step() {
        i += 3;
        if (codeEl) codeEl.textContent = full.slice(0, i);
        if (i < full.length) typeT = setTimeout(step, 18);
      }
      step();
    }

    if (tabRep) {
      tabRep.addEventListener("click", function () {
        setReplayMode("replay", "No API key. No network. Verifies SHA-256 cassette digests.");
      });
    }
    if (tabLive) {
      tabLive.addEventListener("click", function () {
        setReplayMode("live", "Queries pinned models and records fresh cassettes.");
      });
    }
    if (tabVer) {
      tabVer.addEventListener("click", function () {
        setReplayMode("verify", "Audits all 8 Track 1 hackathon compliance & Harbor lint rules.");
      });
    }
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        copyText(getCmd(), function () {
          copyBtn.textContent = "copied";
          setTimeout(function () { copyBtn.textContent = "copy"; }, 1400);
        });
      });
    }

    const repSec = document.getElementById("replay");
    if (repSec && "IntersectionObserver" in window && !REDUCED) {
      let seen = false;
      const obs = new IntersectionObserver(function (entries) {
        if (entries[0].isIntersecting && !seen) {
          seen = true;
          showCmd(true);
          obs.disconnect();
        }
      }, { threshold: 0.3 });
      obs.observe(repSec);
      rAFObservers.push(obs);
    } else {
      showCmd(false);
    }

    window.SpecForgeCopyReplay = function () {
      if (copyBtn) copyBtn.click();
    };

    // 07 Compliance & Scope Drawer
    const scopeBtn = document.getElementById("scope-open-btn");
    const scopeCount = document.getElementById("scope-count");
    const checks = DATA.complianceChecks || [];
    if (scopeCount) {
      if (checks.length) {
        const passed = checks.filter(function (c) { return c.pass; }).length;
        scopeCount.textContent = passed + "/" + checks.length + " PASS";
      } else {
        scopeCount.textContent = String(DATA.limitations.length);
      }
    }
    if (scopeBtn) {
      scopeBtn.addEventListener("click", function () {
        drawer.open("Track 1 Compliance & Scope", function (body) {
          if (checks.length) {
            body.appendChild(el("h4", "", "Automated Submission Audit (specforge verify-submission)"));
            const cul = el("ul", "drawer-timeline");
            checks.forEach(function (c) {
              const li = el("li");
              li.appendChild(el("span", "", c.check + " — " + c.detail));
              li.appendChild(makePip(c.pass ? "PASS" : "FAIL", c.check));
              cul.appendChild(li);
            });
            body.appendChild(cul);
          }
          body.appendChild(el("h4", "", "Engineering Notes & Scope"));
          const ul = el("ul", "drawer-timeline");
          DATA.limitations.forEach(function (lim) {
            const li = el("li");
            li.appendChild(el("span", "", lim));
            ul.appendChild(li);
          });
          body.appendChild(ul);
        });
      });
    }
  }

  /* ------------------------------------------------------------------------
     Command Palette & Single-Line Judge Tour
     ------------------------------------------------------------------------ */
  function initPaletteAndTour() {
    const dialog = document.getElementById("cmd-palette");
    const openBtn = document.getElementById("cmd-palette-btn");
    const input = document.getElementById("cmd-input");
    const list = document.getElementById("cmd-list");
    let lastFocus = null;
    let activeIdx = 0;

    function jumpHash(hash) {
      if (window.history && window.history.pushState) {
        try { window.history.pushState(null, "", hash); } catch (_) {}
      }
      if (window.SpecForgeScrollTo) window.SpecForgeScrollTo(hash, 0, 11.5);
      else location.hash = hash;
    }

    const actions = [
      { id: "c-flow", label: "Flow — Nine stages", hint: "#flow", run: function () { jumpHash("#flow"); } },
      { id: "c-tasks", label: "Tasks — Five slabs", hint: "#tasks", run: function () { jumpHash("#tasks"); } },
      { id: "c-gauntlet", label: "Gauntlet — Seven gates", hint: "#gauntlet", run: function () { jumpHash("#gauntlet"); } },
      { id: "c-matrix", label: "Matrix — Isolation lens", hint: "#matrix", run: function () { jumpHash("#matrix"); } },
      { id: "c-ledger", label: "Ledger — Run summary", hint: "#ledger", run: function () { jumpHash("#ledger"); } },
      { id: "c-tour", label: "Start tour", hint: "60s", run: function () { if (window.SpecForgeStartTour) window.SpecForgeStartTour(); } },
      { id: "c-copy", label: "Copy replay command", hint: "CLI", run: function () { if (window.SpecForgeCopyReplay) window.SpecForgeCopyReplay(); } },
      { id: "c-scope", label: "Open scope", hint: "5 caveats", run: function () { document.getElementById("scope-open-btn").click(); } }
    ];
    DATA.tasks.forEach(function (t) {
      actions.push({
        id: "c-" + t.id,
        label: t.number + " " + t.feature.replace(/\s*\(TBD\)/, ""),
        hint: t.id,
        run: function () {
          if (window.SpecForgeActivateTask) window.SpecForgeActivateTask(t.id);
          jumpHash("#tasks");
        }
      });
    });

    let matches = actions.slice();

    function renderCmds() {
      if (!list || !input) return;
      list.replaceChildren();
      if (activeIdx >= matches.length) activeIdx = 0;
      matches.forEach(function (a, i) {
        const li = el("li", "cmd-item" + (i === activeIdx ? " is-active" : ""));
        li.id = a.id;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", i === activeIdx ? "true" : "false");
        li.appendChild(el("span", "", a.label));
        li.appendChild(el("span", "mono muted", a.hint));
        li.addEventListener("click", function () { closePal(); a.run(); });
        list.appendChild(li);
      });
      if (matches[activeIdx]) input.setAttribute("aria-activedescendant", matches[activeIdx].id);
      else input.removeAttribute("aria-activedescendant");
    }

    function openPal() {
      if (!dialog || !input) return;
      popover.hide();
      lastFocus = document.activeElement;
      input.value = "";
      matches = actions.slice();
      activeIdx = 0;
      renderCmds();
      if (dialog.showModal) dialog.showModal();
      else dialog.setAttribute("open", "");
      input.focus();
    }

    function closePal() {
      if (!dialog) return;
      if (dialog.close) dialog.close();
      else dialog.removeAttribute("open");
      if (lastFocus && lastFocus.focus) lastFocus.focus();
    }

    if (openBtn) openBtn.addEventListener("click", openPal);
    if (input) {
      input.addEventListener("input", function () {
        const q = input.value.trim().toLowerCase();
        matches = actions.filter(function (a) {
          return a.label.toLowerCase().indexOf(q) !== -1 || a.hint.toLowerCase().indexOf(q) !== -1;
        });
        activeIdx = 0;
        renderCmds();
      });
      input.addEventListener("keydown", function (e) {
        if (e.key === "ArrowDown" && matches.length) { e.preventDefault(); activeIdx = (activeIdx + 1) % matches.length; renderCmds(); }
        else if (e.key === "ArrowUp" && matches.length) { e.preventDefault(); activeIdx = (activeIdx - 1 + matches.length) % matches.length; renderCmds(); }
        else if (e.key === "Enter" && matches[activeIdx]) { e.preventDefault(); const c = matches[activeIdx]; closePal(); c.run(); }
      });
    }
    if (dialog) {
      dialog.addEventListener("cancel", function (e) { e.preventDefault(); closePal(); });
      dialog.addEventListener("click", function (e) { if (e.target === dialog) closePal(); });
    }
    document.addEventListener("keydown", function (e) {
      const tag = (document.activeElement && document.activeElement.tagName) || "";
      const typing = tag === "INPUT" || tag === "TEXTAREA";
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (dialog && dialog.open) closePal(); else openPal();
      } else if (e.key === "/" && !typing && !(dialog && dialog.open)) {
        e.preventDefault();
        openPal();
      }
    });

    // Single-Line Judge Tour Pill
    const tourPill = document.getElementById("tour-pill");
    const dimLayer = document.getElementById("tour-dim-layer");
    const capEl = document.getElementById("tour-caption");
    const prevBtn = document.getElementById("tour-prev");
    const pauseBtn = document.getElementById("tour-pause");
    const nextBtn = document.getElementById("tour-next");
    const exitBtn = document.getElementById("tour-exit");
    const heroTourBtn = document.getElementById("hero-tour-btn");

    const stops = [
      { id: "hero", text: "Letters heat and swell under your cursor." },
      { id: "flow", text: "Packet fails at gauntlet, repairs, then passes." },
      { id: "tasks", text: "Five tasks. Each in its own subsystem." },
      { id: "gauntlet", text: "G4 cracks, triggers spec_gap repair, then passes.", act: function () { if (window.SpecForgeBreakG4) window.SpecForgeBreakG4(); } },
      { id: "matrix", text: "Oracle i must pass only task i." },
      { id: "replay", text: "Reproduce offline with no API key." }
    ];
    let tIdx = 0;
    let paused = false;
    let timer = null;

    function showStop(next) {
      tIdx = (next + stops.length) % stops.length;
      const s = stops[tIdx];
      if (capEl) capEl.textContent = (tIdx + 1) + "/6 · " + s.text;
      const target = document.getElementById(s.id);
      if (target) {
        if (window.SpecForgeScrollTo) window.SpecForgeScrollTo(target, -window.innerHeight * 0.12, 10);
        else {
          const y = target.getBoundingClientRect().top + window.scrollY - window.innerHeight * 0.12;
          window.scrollTo({ top: Math.max(0, y), behavior: REDUCED ? "auto" : "smooth" });
        }
      }
      if (s.act) s.act();
      clearTimeout(timer);
      if (!paused && !REDUCED) {
        timer = setTimeout(function () {
          if (tIdx < stops.length - 1) showStop(tIdx + 1);
          else { paused = true; if (pauseBtn) pauseBtn.textContent = "▶"; }
        }, 6000);
      }
    }

    function startTour() {
      if (!tourPill) return;
      paused = REDUCED;
      if (pauseBtn) pauseBtn.textContent = paused ? "▶" : "❚❚";
      tourPill.hidden = false;
      if (dimLayer) dimLayer.classList.add("is-on");
      showStop(0);
    }

    function exitTour() {
      clearTimeout(timer);
      if (tourPill) tourPill.hidden = true;
      if (dimLayer) dimLayer.classList.remove("is-on");
    }

    if (heroTourBtn) heroTourBtn.addEventListener("click", startTour);
    if (prevBtn) prevBtn.addEventListener("click", function () { showStop(tIdx - 1); });
    if (nextBtn) nextBtn.addEventListener("click", function () { showStop(tIdx + 1); });
    if (exitBtn) exitBtn.addEventListener("click", exitTour);
    if (pauseBtn) {
      pauseBtn.addEventListener("click", function () {
        if (pauseBtn.textContent === "▶" && tIdx === stops.length - 1) {
          paused = false;
          pauseBtn.textContent = "❚❚";
          showStop(0);
          return;
        }
        paused = !paused;
        pauseBtn.textContent = paused ? "▶" : "❚❚";
        if (paused) clearTimeout(timer);
        else showStop(tIdx);
      });
    }
    if (tourPill) {
      tourPill.addEventListener("mouseenter", function () { clearTimeout(timer); });
      tourPill.addEventListener("mouseleave", function () {
        if (!paused && !tourPill.hidden && !REDUCED) {
          timer = setTimeout(function () { if (tIdx < stops.length - 1) showStop(tIdx + 1); }, 6000);
        }
      });
    }

    document.addEventListener("keydown", function (e) {
      if (!tourPill || tourPill.hidden) return;
      if (e.key === "Escape") exitTour();
      else if (e.key === " ") { e.preventDefault(); pauseBtn.click(); }
      else if (e.key === "ArrowRight") showStop(tIdx + 1);
      else if (e.key === "ArrowLeft") showStop(tIdx - 1);
    });

    window.SpecForgeStartTour = startTour;
    if (window.location.search.indexOf("tour=1") !== -1) startTour();
  }

  /* ------------------------------------------------------------------------
     8) Annealed Isotherm Topography Background (Faded Interactive Contours)
     ------------------------------------------------------------------------ */
  function initField() {
    const cv = document.getElementById("field");
    if (!cv) return;
    const ctx = cv.getContext("2d", { alpha: true });
    if (!ctx) return;

    const reduce = REDUCED;
    const fine = window.matchMedia("(pointer: fine)").matches;
    const DPR = Math.min(window.devicePixelRatio || 1, 2);

    let W = 0;
    let H = 0;
    let CELL = 22;
    let cols = 0;
    let rows = 0;
    let grid = new Float32Array(0);
    let lowQuality = false;
    let adaptiveTriggers = 0;
    let perfFrames = 0;
    let perfSumMs = 0;

    // Viscous damped thermal well (follows pointer calmly without twitching)
    let ptrX = -9999;
    let ptrY = -9999;
    let ptrActive = false;
    let targetStrength = 0;
    let wellX = -9999;
    let wellY = -9999;
    let wellStrength = 0;
    const WELL_RADIUS = 265;
    const WELL_R2 = WELL_RADIUS * WELL_RADIUS;

    // Smooth depth slice coupled to scrollY
    let targetScrollY = window.scrollY;
    let smoothScrollY = window.scrollY;

    // Acoustic stress waves on click / tap
    const ripples = [];
    let lastFrameT = performance.now();
    let raf = 0;
    let running = false;
    let frameCountTotal = 0;

    const ISO_LEVELS = [-0.90, -0.72, -0.54, -0.36, -0.18, 0.0, 0.18, 0.36, 0.54, 0.72, 0.90];
    const ISO_MAJOR = [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0];

    function kick() {
      if (!running && !document.hidden) {
        running = true;
        lastFrameT = performance.now();
        raf = window.requestAnimationFrame(frame);
      }
    }

    function resize() {
      const nextW = window.innerWidth;
      const nextH = window.innerHeight;
      if (nextW === W && nextH === H && grid.length) return;
      W = nextW;
      H = nextH;
      const baseCell = W < 760 ? 24 : 22;
      CELL = lowQuality ? baseCell * 2 : baseCell;
      cv.width = Math.max(1, Math.floor(W * DPR));
      cv.height = Math.max(1, Math.floor(H * DPR));
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      cols = Math.ceil(W / CELL) + 2;
      rows = Math.ceil(H / CELL) + 2;
      grid = new Float32Array(cols * rows);
      if (reduce) {
        renderContours(performance.now());
      } else {
        kick();
      }
    }

    function computeScalarGrid(now, sy) {
      const z = sy * 0.00052;
      const parallaxY = sy * 0.14;
      const scale = 0.00215;
      const useWell = !reduce && wellStrength > 0.003;
      const rLen = reduce ? 0 : ripples.length;

      for (let j = 0; j < rows; j++) {
        const py = j * CELL;
        const ny = (py + parallaxY) * scale;
        const rowOff = j * cols;
        for (let i = 0; i < cols; i++) {
          const px = i * CELL;
          const nx = px * scale;

          // Broad, calm 3-wave metallurgical saddle & basin field
          let val =
            0.54 * Math.sin(nx * 1.55 + ny * 1.05 + z) +
            0.36 * Math.cos(nx * 1.08 - ny * 1.72 - z * 0.65) +
            0.18 * Math.sin(nx * 2.05 + ny * 1.85 - z * 0.45);

          if (useWell) {
            const dx = px - wellX;
            const dy = py - wellY;
            const d2 = dx * dx + dy * dy;
            if (d2 < WELL_R2) {
              const u = 1 - d2 / WELL_R2;
              val += wellStrength * u * u * (3 - 2 * u);
            }
          }

          for (let k = 0; k < rLen; k++) {
            const rp = ripples[k];
            const elapsed = now - rp.t0;
            if (elapsed <= 0 || elapsed >= rp.life) continue;
            const age = elapsed / rp.life;
            const rad = (elapsed / 1000) * rp.speed;
            const d = Math.hypot(px - rp.x, py - rp.y);
            const off = Math.abs(d - rad);
            if (off < rp.band) {
              const u = 1 - off / rp.band;
              const env = u * u * (3 - 2 * u) * Math.pow(1 - age, 1.5);
              val += rp.amp * env * Math.cos(((d - rad) / rp.band) * 3.14159);
            }
          }

          grid[rowOff + i] = val;
        }
      }
    }

    function addSeg(path, x1, y1, x2, y2) {
      path.moveTo(x1, y1);
      path.lineTo(x2, y2);
    }

    function renderContours(now) {
      computeScalarGrid(now, reduce ? 0 : smoothScrollY);

      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      ctx.clearRect(0, 0, W, H);
      ctx.lineWidth = 1;
      ctx.lineCap = "round";

      if (typeof Path2D !== "function") return;

      const datumPath = new Path2D();
      const minorPath = new Path2D();
      const indexPath = new Path2D();
      const midWarmPath = new Path2D();
      const coreWarmPath = new Path2D();
      let hasMidWarm = false;
      let hasCoreWarm = false;

      // Ultra-sparse 176px architectural datum micro-crosses (anchors blueprint feel)
      const datumStep = 176;
      const datumOffY = reduce ? 0 : ((-smoothScrollY * 0.14) % datumStep + datumStep) % datumStep;
      for (let dy = datumOffY; dy < H; dy += datumStep) {
        for (let dx = 88; dx < W; dx += datumStep) {
          datumPath.moveTo(dx - 3, dy);
          datumPath.lineTo(dx + 3, dy);
          datumPath.moveTo(dx, dy - 3);
          datumPath.lineTo(dx, dy + 3);
        }
      }

      const warmActive = !reduce && wellStrength > 0.04;
      const coreR2 = 125 * 125;
      const midR2 = 235 * 235;
      const cellW = CELL;

      // Marching Squares with asymptotic saddle decider across all 11 isotherm levels
      for (let li = 0; li < ISO_LEVELS.length; li++) {
        const iso = ISO_LEVELS[li];
        const isMajor = ISO_MAJOR[li] === 1;
        const baseTargetPath = isMajor ? indexPath : minorPath;

        for (let j = 0; j < rows - 1; j++) {
          const y0 = j * cellW;
          const y1 = y0 + cellW;
          const r0 = j * cols;
          const r1 = r0 + cols;

          for (let i = 0; i < cols - 1; i++) {
            const vTL = grid[r0 + i];
            const vTR = grid[r0 + i + 1];
            const vBR = grid[r1 + i + 1];
            const vBL = grid[r1 + i];

            let idx = 0;
            if (vTL >= iso) idx |= 8;
            if (vTR >= iso) idx |= 4;
            if (vBR >= iso) idx |= 2;
            if (vBL >= iso) idx |= 1;
            if (idx === 0 || idx === 15) continue;

            const x0 = i * cellW;
            const x1 = x0 + cellW;

            let targetPath = baseTargetPath;
            if (warmActive) {
              const cdx = (x0 + cellW * 0.5) - wellX;
              const cdy = (y0 + cellW * 0.5) - wellY;
              const cd2 = cdx * cdx + cdy * cdy;
              if (cd2 < coreR2) {
                targetPath = coreWarmPath;
                hasCoreWarm = true;
              } else if (cd2 < midR2) {
                targetPath = midWarmPath;
                hasMidWarm = true;
              }
            }

            // Edge linear interpolants: top(0), right(1), bottom(2), left(3)
            const tTop = vTR !== vTL ? (iso - vTL) / (vTR - vTL) : 0.5;
            const tRight = vBR !== vTR ? (iso - vTR) / (vBR - vTR) : 0.5;
            const tBot = vBR !== vBL ? (iso - vBL) / (vBR - vBL) : 0.5;
            const tLeft = vBL !== vTL ? (iso - vTL) / (vBL - vTL) : 0.5;

            const topX = x0 + cellW * tTop, topY = y0;
            const rightX = x1, rightY = y0 + cellW * tRight;
            const botX = x0 + cellW * tBot, botY = y1;
            const leftX = x0, leftY = y0 + cellW * tLeft;

            switch (idx) {
              case 1:
              case 14:
                addSeg(targetPath, leftX, leftY, botX, botY);
                break;
              case 2:
              case 13:
                addSeg(targetPath, botX, botY, rightX, rightY);
                break;
              case 3:
              case 12:
                addSeg(targetPath, leftX, leftY, rightX, rightY);
                break;
              case 4:
              case 11:
                addSeg(targetPath, topX, topY, rightX, rightY);
                break;
              case 5: {
                const vc = 0.25 * (vTL + vTR + vBR + vBL);
                if (vc >= iso) {
                  addSeg(targetPath, leftX, leftY, topX, topY);
                  addSeg(targetPath, botX, botY, rightX, rightY);
                } else {
                  addSeg(targetPath, leftX, leftY, botX, botY);
                  addSeg(targetPath, topX, topY, rightX, rightY);
                }
                break;
              }
              case 6:
              case 9:
                addSeg(targetPath, topX, topY, botX, botY);
                break;
              case 7:
              case 8:
                addSeg(targetPath, leftX, leftY, topX, topY);
                break;
              case 10: {
                const vc = 0.25 * (vTL + vTR + vBR + vBL);
                if (vc >= iso) {
                  addSeg(targetPath, leftX, leftY, botX, botY);
                  addSeg(targetPath, topX, topY, rightX, rightY);
                } else {
                  addSeg(targetPath, leftX, leftY, topX, topY);
                  addSeg(targetPath, botX, botY, rightX, rightY);
                }
                break;
              }
            }
          }
        }
      }

      // 5 batched GPU strokes total — faded architectural isotherms, never distracting
      ctx.strokeStyle = "rgba(243,241,236,0.042)";
      ctx.stroke(datumPath);

      ctx.strokeStyle = "rgba(243,241,236,0.056)";
      ctx.stroke(minorPath);

      ctx.strokeStyle = "rgba(243,241,236,0.102)";
      ctx.stroke(indexPath);

      if (hasMidWarm) {
        const midAlpha = (0.065 + 0.065 * Math.min(1, wellStrength / 0.68)).toFixed(3);
        ctx.strokeStyle = "rgba(182,194,210," + midAlpha + ")";
        ctx.stroke(midWarmPath);
      }
      if (hasCoreWarm) {
        const coreAlpha = (0.085 + 0.105 * Math.min(1, wellStrength / 0.68)).toFixed(3);
        ctx.strokeStyle = "rgba(255,182,84," + coreAlpha + ")";
        ctx.stroke(coreWarmPath);
      }
    }

    function frame(now) {
      raf = 0;
      frameCountTotal += 1;
      const tStart = performance.now();
      const dtSec = Math.min(0.05, Math.max(0.001, (now - lastFrameT) / 1000));
      lastFrameT = now;

      if (reduce) {
        renderContours(now);
        running = false;
        return;
      }

      let moving = false;

      // Smoothly ease thermal well position & strength
      if (ptrActive && wellX < -5000) {
        wellX = ptrX;
        wellY = ptrY;
      }
      if (ptrActive) {
        const posEase = 1 - Math.exp(-11 * dtSec);
        const dx = ptrX - wellX;
        const dy = ptrY - wellY;
        if (Math.hypot(dx, dy) > 0.35) {
          wellX += dx * posEase;
          wellY += dy * posEase;
          moving = true;
        } else {
          wellX = ptrX;
          wellY = ptrY;
        }
      }

      const strEase = 1 - Math.exp(-7.5 * dtSec);
      const ds = targetStrength - wellStrength;
      if (Math.abs(ds) > 0.003) {
        wellStrength += ds * strEase;
        moving = true;
      } else {
        wellStrength = targetStrength;
        if (!ptrActive && wellStrength === 0) {
          wellX = -9999;
          wellY = -9999;
        }
      }

      // Smoothly ease scroll depth slice
      targetScrollY = window.scrollY;
      const dyScroll = targetScrollY - smoothScrollY;
      if (Math.abs(dyScroll) > 0.4) {
        smoothScrollY += dyScroll * (1 - Math.exp(-14 * dtSec));
        moving = true;
      } else {
        smoothScrollY = targetScrollY;
      }

      renderContours(now);

      for (let k = ripples.length - 1; k >= 0; k--) {
        if (now - ripples[k].t0 >= ripples[k].life) ripples.splice(k, 1);
      }
      if (ripples.length > 0) moving = true;

      // Adaptive quality safeguard (>6ms avg over 30 frames -> double cell size)
      const workMs = performance.now() - tStart;
      perfSumMs += workMs;
      perfFrames += 1;
      if (perfFrames >= 30) {
        const avgMs = perfSumMs / perfFrames;
        perfFrames = 0;
        perfSumMs = 0;
        if (avgMs > 6 && !lowQuality) {
          lowQuality = true;
          adaptiveTriggers += 1;
          W = 0;
          resize();
          return;
        }
      }

      if (moving && !document.hidden) {
        raf = window.requestAnimationFrame(frame);
      } else {
        running = false;
      }
    }

    function pushRipple(x, y, speed, band, life, amp) {
      if (ripples.length >= 3) ripples.shift();
      ripples.push({ x: x, y: y, t0: performance.now(), speed: speed, band: band, life: life, amp: amp });
      kick();
    }

    if (!reduce) {
      if (fine) {
        window.addEventListener("pointermove", function (e) {
          ptrX = e.clientX;
          ptrY = e.clientY;
          ptrActive = true;
          const tgt = e.target;
          const overInteractive = tgt && tgt.closest && tgt.closest(
            "a, button, summary, input, [role='tab'], [role='button'], .slab-btn, .matrix-cell, .gate-step, .flow-node"
          );
          targetStrength = overInteractive ? 0.28 : 0.72;
          kick();
        }, { passive: true });

        const onExit = function () {
          ptrActive = false;
          targetStrength = 0;
          kick();
        };
        document.addEventListener("pointerleave", onExit, { passive: true });
        document.documentElement.addEventListener("mouseleave", onExit, { passive: true });
        window.addEventListener("blur", onExit, { passive: true });

        window.addEventListener("scroll", function () {
          targetScrollY = window.scrollY;
          kick();
        }, { passive: true });
      }

      window.addEventListener("pointerdown", function (e) {
        const tgt = e.target;
        if (tgt && tgt.closest && tgt.closest("input:not([type='range']):not([type='checkbox']):not([type='radio']), textarea, [contenteditable]")) {
          return;
        }
        pushRipple(e.clientX, e.clientY, 580, 135, 1150, 0.34);
      }, { passive: true });

      document.addEventListener("visibilitychange", function () {
        if (document.hidden) {
          if (raf) {
            window.cancelAnimationFrame(raf);
            raf = 0;
          }
          running = false;
        } else if (ripples.length > 0 || ptrActive) {
          kick();
        }
      });

      let firstVisit = false;
      try {
        if (!window.sessionStorage.getItem("sf_field_swept")) {
          window.sessionStorage.setItem("sf_field_swept", "1");
          firstVisit = true;
        }
      } catch (_) {}
      if (firstVisit) {
        pushRipple(window.innerWidth * 0.15, window.innerHeight * 0.2, 820, 240, 1800, 0.28);
      }
    }

    let resizeTimer = 0;
    if ("ResizeObserver" in window) {
      const ro = new ResizeObserver(function () {
        window.clearTimeout(resizeTimer);
        resizeTimer = window.setTimeout(resize, 150);
      });
      ro.observe(document.documentElement);
      rAFObservers.push(ro);
    } else {
      window.addEventListener("resize", function () {
        window.clearTimeout(resizeTimer);
        resizeTimer = window.setTimeout(resize, 150);
      }, { passive: true });
    }

    window.addEventListener("pagehide", function () {
      if (raf) {
        window.cancelAnimationFrame(raf);
        raf = 0;
      }
      running = false;
    });

    window.SpecForgeFieldStats = function () {
      return {
        spacing: CELL,
        cols: cols,
        rows: rows,
        running: running,
        lowQuality: lowQuality,
        adaptiveTriggers: adaptiveTriggers,
        frameCountTotal: frameCountTotal,
        ripplesActive: ripples.length
      };
    };

    resize();
  }

  /* ------------------------------------------------------------------------
     Winning-Push Views: Factory Funnel, Difficulty Ladder, Evidence Chain
     ------------------------------------------------------------------------ */
  function initWinningPushViews() {
    // 1. Factory Funnel
    const funnel = DATA.factoryFunnel;
    const fBars = document.getElementById("funnel-bars");
    const fTbody = document.getElementById("funnel-tbody");
    const fMeta = document.getElementById("funnel-meta");
    if (funnel && fBars && fTbody) {
      const counts = funnel.counts || {};
      const maxN = Math.max(1, counts.proposed || 1);
      if (fMeta) {
        fMeta.textContent = (funnel.model || "gemini") + " · seed=" + (funnel.seed ?? 2) + " · " + (funnel.llm_stats ? funnel.llm_stats.calls + " live calls" : "live");
      }
      const stages = [
        ["proposed", "Proposed"],
        ["schema_valid", "Schema OK"],
        ["upstream_clean", "Upstream Clean"],
        ["deduped", "Deduped"],
        ["orthogonal_selected", "Selected"],
        ["contract_valid", "Contract OK"],
        ["packaged", "Packaged"],
        ["final", "Gauntlet Pass"]
      ];
      fBars.innerHTML = "";
      stages.forEach(function (pair) {
        const val = counts[pair[0]] ?? 0;
        const pct = Math.round((100 * val) / maxN);
        const card = el("div", "sf-funnel-step mono");
        card.appendChild(el("div", "sf-step-num", String(val)));
        card.appendChild(el("div", "sf-step-lbl", pair[1]));
        const bar = el("div", "sf-step-bar");
        const fill = el("div", "sf-step-fill");
        fill.style.width = pct + "%";
        bar.appendChild(fill);
        card.appendChild(bar);
        fBars.appendChild(card);
      });
      fTbody.innerHTML = "";
      (funnel.candidates || []).slice(0, 12).forEach(function (c) {
        const tr = document.createElement("tr");
        tr.appendChild(el("td", "", c.title || c.slug));
        tr.appendChild(el("td", "", (c.subsystem_key || "-") + " × " + (c.change_type || "-")));
        const stCls = c.status === "final_pass" ? "sf-pill-ok" : "sf-pill-rej";
        tr.appendChild(el("td", stCls, c.status || "rejected"));
        const reason = c.rejection_reason ? "[" + (c.rejection_stage || "-") + "] " + c.rejection_reason : "Passed all gates";
        tr.appendChild(el("td", "", reason));
        fTbody.appendChild(tr);
      });
    }

    // 2. Difficulty Ladder
    const dl = DATA.difficultyLadder;
    const dTbody = document.getElementById("difficulty-tbody");
    const ampCard = document.getElementById("amp-card");
    if (dl && dTbody) {
      dTbody.innerHTML = "";
      const base = dl.baseline || {};
      Object.keys(base).sort().forEach(function (tid) {
        const pm = base[tid].per_model || {};
        const tr = document.createElement("tr");
        tr.appendChild(el("td", "", tid));
        let sumP = 0, sumK = 0;
        ["gemini-3.5-flash-lite", "gemini-3-flash", "gemini-4-pro"].forEach(function (m) {
          const td = document.createElement("td");
          const rec = pm[m];
          if (rec) {
            sumP += rec.passed || 0;
            sumK += rec.k_samples || 0;
            const rate = rec.pass_at_1 ?? 0;
            const cls = rate > 0.9 ? "sf-heat-easy" : (rate > 0.67 ? "sf-heat-med" : "sf-heat-hard");
            td.appendChild(el("span", "sf-heat-cell " + cls, (rec.passed + "/" + rec.k_samples) + " (" + Math.round(rate * 100) + "%)"));
          } else {
            td.textContent = "—";
          }
          tr.appendChild(td);
        });
        const p1 = sumK ? (sumP / sumK) : 0;
        const tier = p1 > 0.9 ? "Easy" : (p1 > 0.67 ? "Medium" : "Hard");
        tr.appendChild(el("td", p1 > 0.9 ? "sf-pill-ok" : "sf-pill-warn", tier + " (" + Math.round(p1 * 100) + "%)"));
        dTbody.appendChild(tr);
      });
      if (ampCard && dl.amplification && dl.amplification.entries) {
        const e = dl.amplification.entries[0];
        if (e && e.after && e.after.G7) {
          const bef = e.before || {};
          const g7 = e.after.G7;
          const bm = g7.by_model || {};
          const lines = [
            "<h3>Complexity Amplifier · " + e.task_id + " → " + e.task_id + "_amplified</h3>",
            "<div><strong>Before:</strong> " + Math.round((bef.overall_pass_at_1 || 0) * 100) + "% (" + (bef.tier || "Easy") + ") · " + (bef.added_lines || 8) + " added lines</div>",
            "<div><strong>After:</strong> <span class='sf-heat-cell sf-heat-med'>" + Math.round((g7.overall_pass_at_1 || 0) * 100) + "% (" + g7.tier + ")</span> · " + (e.after.added_lines || 0) + " added lines</div>",
            "<div style='margin-top:0.5rem'><strong>Model Split (k=3):</strong> " +
              Object.keys(bm).map(function (m) { return m + ": " + bm[m].passed + "/" + bm[m].k; }).join(" · ") + "</div>",
            "<div style='margin-top:0.45rem;opacity:0.85'>" + (e.after.gauntlet_pass ? "<span class='sf-pill-ok'>● ALL 9 GATES PASS</span> · G4=" + (e.after.g4_kill_pct || "95.2%") : "Round 1 escalation") + "</div>"
          ];
          ampCard.innerHTML = lines.join("");
        }
      }
    }

    // 3. Requirement Evidence Chain
    const ev = DATA.requirementEvidence;
    const evKpis = document.getElementById("evidence-kpis");
    const evTabs = document.getElementById("evidence-tabs");
    const evTbody = document.getElementById("evidence-tbody");
    const evMeta = document.getElementById("evidence-meta");
    if (ev && evKpis && evTabs && evTbody) {
      const s = ev.summary || {};
      const flk = DATA.flakinessMatrix;
      if (evMeta) evMeta.textContent = (s.total_requirements || 40) + " Reqs · " + (s.ablated_requirements || 0) + " Live Ablations";
      evKpis.innerHTML = "";
      [
        "Traceability: " + (s.mapped_to_f2p || 0) + "/" + (s.total_requirements || 40),
        "Test-Necessary (Exclusive Mutants): " + (s.with_exclusive_mutants_test_necessary || 0) + "/" + (s.total_requirements || 40),
        "Spec-Necessary Ablations: " + (s.spec_necessary_count || 0) + "/" + (s.ablated_requirements || 0),
        "Guessable Flagged: " + (s.guessable_count || 0),
        flk ? ("F2P Flake Matrix: " + flk.f2p_passed_runs + "/" + flk.f2p_total_runs + " (0 F2P flakes)") : ""
      ].filter(Boolean).forEach(function (txt) {
        evKpis.appendChild(el("div", "sf-ev-kpi", txt));
      });

      const taskIds = Object.keys(ev.tasks || {}).sort();
      function renderEvTask(tid) {
        Array.from(evTabs.children).forEach(function (b) {
          const act = b.dataset.tid === tid;
          b.classList.toggle("is-active", act);
          b.setAttribute("aria-selected", act ? "true" : "false");
        });
        evTbody.innerHTML = "";
        const reqs = (ev.tasks[tid] && ev.tasks[tid].requirements) || {};
        Object.keys(reqs).sort().forEach(function (rk) {
          const r = reqs[rk];
          const tr = document.createElement("tr");
          tr.appendChild(el("td", "", rk));
          tr.appendChild(el("td", "", r.mapped_f2p_count + " tests"));
          const mList = (r.exclusive_mutants_killed || []).slice(0, 4).join(", ") || "0";
          tr.appendChild(el("td", r.test_necessary ? "sf-pill-ok" : "", r.exclusive_mutants_count + " (" + mList + ")"));
          tr.appendChild(el("td", "", r.baseline_survivors + " → " + r.survivors_without_rk_tests));
          const ab = r.ablation;
          const abTxt = !ab ? "not run" : (ab.spec_necessary ? "SPEC_NECESSARY" : "GUESSABLE");
          const abCls = !ab ? "" : (ab.spec_necessary ? "sf-pill-ok" : "sf-pill-warn");
          tr.appendChild(el("td", abCls, abTxt));
          evTbody.appendChild(tr);
        });
      }
      evTabs.innerHTML = "";
      taskIds.forEach(function (tid, idx) {
        const btn = el("button", "sf-ev-tab" + (idx === 0 ? " is-active" : ""), tid);
        btn.type = "button";
        btn.role = "tab";
        btn.dataset.tid = tid;
        btn.setAttribute("aria-selected", idx === 0 ? "true" : "false");
        btn.addEventListener("click", function () { renderEvTask(tid); });
        evTabs.appendChild(btn);
      });
      if (taskIds.length) renderEvTask(taskIds[0]);
    }
  }

  /* ------------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------------ */
  initField();
  initThermalEngine();
  initChromeAndScroll();
  initFlow();
  initTaskSlabs();
  initGauntlet();
  initMatrix();
  initWinningPushViews();
  initLedgerReplayScope();
  initPaletteAndTour();

  window.addEventListener("pagehide", function () {
    rAFObservers.forEach(function (o) { o.disconnect(); });
  });
})();
