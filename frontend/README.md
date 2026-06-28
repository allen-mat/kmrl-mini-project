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

Tailwind v4 is wired in via `@tailwindcss/vite` (no PostCSS config needed).
The deck's brand palette is available as utilities, defined in `src/index.css`:

- `bg-brand` / `text-brand` — teal `#0e5a54`
- `bg-brand-dark` — deep teal `#073330`
- `text-accent` / `bg-accent` — amber `#e09a33`
- `text-ink`, `bg-paper`

## Planned screens

1. **Upload** — drag a file, watch it convert → classify → summarize live.
2. **Search** — natural-language query box, ranked results with doc metadata.
3. **Archive organizer** — point at a folder, preview the rename/sort plan,
   apply it.
4. **Document view** — Markdown render + summary + tags side by side.
