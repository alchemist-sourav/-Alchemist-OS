# Alchemist OS frontend

This directory contains the Next.js App Router user interface for Alchemist OS.

## Stack

- Next.js 16
- React 19
- TypeScript
- Tailwind CSS 4
- Three.js / React Three Fiber
- Framer Motion

## Run locally

Use Node.js 20.9 or newer. From this directory:

```powershell
npm ci
npm run dev
```

Open http://localhost:3000.

The UI connects to the backend WebSocket at `ws://localhost:8000/ws`. Start the backend from the repository root using the instructions in [the root README](../README.md) and [the setup guide](../docs/07_SETUP_GUIDE.md).

## Main source locations

- `src/app/`: application routes and root layout.
- `src/components/`: HUD, panels and visual components.
- `src/lib/WebSocketProvider.tsx`: WebSocket connection and shared frontend state.

This UI is an experimental control interface. Some panels currently expect backend events that are not yet emitted consistently; see [the functionality gap analysis](../docs/06_FUNCTIONALITY_GAP_ANALYSIS.md).
