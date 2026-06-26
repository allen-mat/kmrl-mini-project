# Frontend (skeleton)

React + Vite + Tailwind UI for the KMRL document intelligence backend.
Kept as a stub for now — we build this out in Week 4 once the pipeline works.

## Scaffold it when ready

```bash
cd frontend
npm create vite@latest . -- --template react
npm install
npm install -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
npm run dev          # http://localhost:5173
```

## Planned screens

1. **Upload** — drag a file, watch it convert → classify → summarize live.
2. **Search** — natural-language query box, ranked results with doc metadata.
3. **Archive organizer** — point at a folder, preview the rename/sort plan,
   apply it.
4. **Document view** — Markdown render + summary + tags side by side.

The backend runs at `http://localhost:8000` (FastAPI). CORS is already open
for the Vite dev server (`localhost:5173`).
