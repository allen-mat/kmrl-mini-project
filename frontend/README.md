# Frontend

React + Vite + Tailwind v4 UI for the KMRL document intelligence backend.
Scaffolded in Week 2; the actual screens get built out in Week 4 once the
pipeline works.

## Run it

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

The backend runs at `http://localhost:8000` (FastAPI). CORS is already open
for the Vite dev server (`localhost:5173`).

## Styling

Tailwind v4 via `@tailwindcss/vite` (no PostCSS config). Tokens live in
`src/index.css` and every colour utility reads them, so light and dark mode
come from one set of names:

- `bg-paper` page, `bg-surface` panels, `bg-raised` hovers and wells
- `text-ink` text (use `/60` style opacity for secondary text)
- `brand` Kochi Metro teal: the current page, primary buttons, departments, citations
- `accent` amber: only for things that need attention (deadlines, low confidence)
- `danger` for failures

Light is the default; the sidebar button switches to dark, and the first
visit follows the OS setting. One radius scale: 8px controls, 12px panels.
Icons come from `@phosphor-icons/react`; fonts are IBM Plex Sans and Plex Mono,
bundled so the app works offline. Shared pieces (page header, panels, badges,
empty states, the document drawer) are in `src/screens/ui.jsx`.

## Planned screens

1. **Upload** — drag a file, watch it convert → classify → summarize live.
2. **Search** — natural-language query box, ranked results with doc metadata.
3. **Archive organizer** — point at a folder, preview the rename/sort plan,
   apply it.
4. **Document view** — Markdown render + summary + tags side by side.
