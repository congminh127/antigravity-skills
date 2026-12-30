# Antigravity Global Skills Collection

Personal collection of **169 Agent Skills** (`skills/`) for **Google Antigravity** (and compatible Agent Skills clients like Claude Code, Codex, Cursor).

Includes:
- **Superpowers** (`obra/superpowers` — 15 workflow/TDD/debugging skills)
- **Expo & EAS Skills** (`expo/skills` — 23 React Native / Expo skills)
- **Anthropic Official Skills** (`frontend-design`, `skill-creator`, `mcp-builder`, `webapp-testing`)
- **Playwright** (`lackeyjb/playwright-skill`)
- **Blender Image to 3D** (`majidmanzarpour/blender-game-skills`)
- **Blender Full Suite** (`EL4CTEO/blender-skills` — 28 skills: Geometry Nodes, Rigging, PBR Materials, Sculpting, Animation, Simulation, NPR, Baking, Export, etc.)
- **Claude Drawing** (`cloveric/claude-drawing-skill` — 83 procedural styles)
- **iOS Simulator** (`conorluddy/ios-simulator-skill`)
- Plus 99+ full-stack, backend, database, cloud, DevOps, AI/RAG, and UI/UX skills.

## Quick Install on a New Machine

Tell Antigravity: *"Install all skills from this GitHub repo into my global skills directory"* — or run manually:

### Windows (PowerShell)
```powershell
git clone --depth 1 https://github.com/congminh127/antigravity-skills.git $env:TEMP\antigravity-skills
New-Item -ItemType Directory -Path "$HOME\.gemini\config\skills" -Force | Out-Null
Copy-Item -Recurse -Force "$env:TEMP\antigravity-skills\skills\*" "$HOME\.gemini\config\skills\"
```

### macOS / Linux
```bash
git clone --depth 1 https://github.com/congminh127/antigravity-skills.git /tmp/antigravity-skills
mkdir -p ~/.gemini/config/skills
cp -R /tmp/antigravity-skills/skills/* ~/.gemini/config/skills/
```

## Optional Companion Setup

1. **Get Shit Done (GSD)** *(67 spec-driven workflow skills)*:
   ```bash
   npx get-shit-done-cc@latest --antigravity --global
   ```
2. **Claude Drawing** *(Python dependencies)*:
   ```bash
   pip install numpy pillow
   ```
3. **Blender Image to 3D**: Requires Blender 4.2+ installed on the machine.
