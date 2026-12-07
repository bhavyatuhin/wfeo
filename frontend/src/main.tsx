import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

// Fonts are bundled locally (no Google Fonts request, works offline)
import '@fontsource/ibm-plex-sans/400.css';
import '@fontsource/ibm-plex-sans/500.css';
import '@fontsource/ibm-plex-sans/600.css';
import '@fontsource/ibm-plex-mono/400.css';
import '@fontsource/ibm-plex-mono/500.css';

// Leaflet's own CSS first, so style.css can override it
import 'leaflet/dist/leaflet.css';
import './styles.css';

import App from './App';

/* ──────────────────────────────────────────────────────────────
   Motion preference
   One flag on <html> that CSS and the app can both read.
   ────────────────────────────────────────────────────────────── */
const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
const applyMotion = () => {
  document.documentElement.dataset.motion = motionQuery.matches ? 'reduced' : 'full';
};
applyMotion();
motionQuery.addEventListener('change', applyMotion);

/* ──────────────────────────────────────────────────────────────
   Boot sequence
   A staff gauge fills while the workspace mounts underneath, then
   the overlay lifts. Built here so index.html needs no changes.
   ────────────────────────────────────────────────────────────── */
const BOOT_MIN_MS = motionQuery.matches ? 0 : 1100;

const boot = document.createElement('div');
boot.className = 'boot';
boot.setAttribute('aria-hidden', 'true');
boot.innerHTML = `
  <div class="boot-core">
    <svg class="boot-gauge" viewBox="0 0 64 64" fill="none" stroke-width="2" stroke-linecap="round">
      <defs><clipPath id="boot-clip"><rect x="14" y="6" width="14" height="52" rx="3"/></clipPath></defs>
      <path d="M14 6v52M14 14h14M14 22h8M14 30h14M14 38h8M14 46h14M14 54h8" stroke="currentColor" opacity=".55"/>
      <g clip-path="url(#boot-clip)">
        <g class="boot-level"><path class="boot-wave" d="M-30 34q7-5 14 0t14 0 14 0 14 0 14 0 14 0 14 0V70H-30Z" fill="#5cc8e4" fill-opacity=".85" stroke="none"/></g>
      </g>
      <path d="M36 44c3-2.4 6-2.4 9 0s6 2.4 9 0" stroke="#5cc8e4"/>
      <path d="M36 36c3-2.4 6-2.4 9 0s6 2.4 9 0" stroke="#5cc8e4" opacity=".5"/>
    </svg>
    <p class="boot-title">Engineering workspace</p>
    <p class="boot-sub">Initialising flood analysis environment</p>
    <div class="boot-bar"><i></i></div>
  </div>`;
document.body.appendChild(boot);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

const lift = () => {
  boot.classList.add('is-done');
  const remove = () => boot.remove();
  boot.addEventListener('transitionend', remove, { once: true });
  window.setTimeout(remove, 1400); // safety net if transitionend never fires
};
window.setTimeout(lift, BOOT_MIN_MS);
