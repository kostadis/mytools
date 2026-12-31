# Secret Wars (2015) — Two-Reader Comic Tracker

A live web app for two readers (such as a parent and child) to track their progress through Marvel's complete **2015 *Secret Wars*** comic book event in chronological reading order (**346 issues** across 13 phases: the 109-issue Hickman *Avengers*, *New Avengers* (Illuminati), *Infinity*, *Avengers World*, and *Time Runs Out* prelude + all 237 event issues across *Main*, *Last Days*, *Battleworld*, *Warzones!*, and *Specials*).

- **Live App:** https://secret-wars-tracker.cloud.run

## Features

- **Full Chronological Checklist (346 issues)** split across 13 collapsible phases — starting from *New Avengers* #1 (Illuminati discovering the Incursions), *Avengers* #1–44, *Infinity* #1–6, *Avengers World* #1–21, and *Time Runs Out*, through all 9 *Secret Wars* phases (including exact mid-event splits for *Old Man Logan*, *Siege*, *Thors*, *Future Imperfect*, *A-Force*, *Ultimate End*, *Weirdworld*, and *Silver Surfer*).
- **Two-Reader Sync**: Separate checkmarks, progress bars, badge colors, and **Next Unread** jump buttons for Reader 1 and Reader 2, plus a **Both Finished (Spoiler-Safe)** tracker.
  - Works on **one shared device** (Owner can check off both columns) **or two separate devices in real time** by adding Reader 2's Google email in **Family Setup**.
- **Toggles & Filters**:
  - **Essentials Only** toggle (52 core/essential event issues, 136 with the Hickman Avengers / Illuminati prelude) with clickable ★ icons to customize the shared essentials list.
  - **Include Prelude (*Avengers / Illuminati*)** toggle.
  - **Hide Completed**, banner filter chips, and instant search.
- **One-Tap Marvel App Copy**: Copy button on every issue row and next-unread card, normalized (e.g. `Secret Wars (2015) #1`, `Armor Wars (2015) #1/2`, `X-Men '92 #1`) for pasting into Marvel Unlimited search.
- **Per-Issue Ratings & Notes**: Rate issues 1–5 stars and share favorite moments synced between both readers.

## Tech Stack

- **Frontend:** React 19, Vite, Tailwind CSS v4, Lucide Icons, Firebase Web SDK (Google Sign-In + Firestore realtime listeners)
- **Server:** Express (`server.js`) serving the built Vite SPA on `$PORT` (default `8080`)
- **Cloud:** Google Cloud Run (`secret-wars-tracker`, `us-east1`) + Firestore Enterprise (`secret-wars-tracker-db`) with least-privilege security rules in `firestore.rules`

## Local Development

```bash
npm install
npm run dev
```

## Production Build & Run

```bash
npm install
npm run build
npm start
```
