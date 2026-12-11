# Analytics & Probabilities: React + Recharts version

The same tab that is built into the Command Center (Trade Log & Journal > Analytics), written with React and Recharts.

Backend: `GET /api/analytics2` in the Command Center (Pandas engine in `app/analytics.py`). Start the Command Center first (`start.bat`).

    cd analytics_react
    npm install
    npm run dev        # opens http://localhost:5173 (calls /api via the Vite proxy to port 8000)

To drop it into your own React app: copy `src/AnalyticsTab.jsx` and `src/Heatmap.jsx`, `npm i recharts`, and render `<AnalyticsTab apiBase="http://localhost:8000" />`
(if you call the backend from another origin, allow CORS in `app/main.py`).
