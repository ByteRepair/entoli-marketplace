# Web Artifacts Builder

Suite of tools for creating elaborate, multi-component Entoli HTML artifacts
using modern frontend web technologies (React, Tailwind CSS, shadcn/ui). Use
for complex artifacts requiring state management, routing, or shadcn/ui
components - not for simple single-file HTML/JSX artifacts.

The scripts need Node.js 18+ with npm/npx and network access; without them,
build a self-contained HTML file directly and publish it with the `artifact`
tool. Entoli's artifact viewer has no network, so the bundled page must inline
its scripts and styles.

Ported from `anthropics/skills` (`skills/web-artifacts-builder`, commit
`719bc4d`) and modified for Entoli. The upstream licence travels with it in
`LICENSE.txt` (Apache License 2.0).
