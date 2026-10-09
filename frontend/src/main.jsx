import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

// Feed the cursor position to the panel under it, for the hover light in
// index.css (.panel::before). One passive listener for the whole app.
document.addEventListener(
  "pointermove",
  (e) => {
    const panel = e.target.closest?.(".panel");
    if (!panel) return;
    const r = panel.getBoundingClientRect();
    panel.style.setProperty("--mx", `${e.clientX - r.left}px`);
    panel.style.setProperty("--my", `${e.clientY - r.top}px`);
  },
  { passive: true },
);

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
