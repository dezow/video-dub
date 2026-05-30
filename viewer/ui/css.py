"""CSS for the storyboard viewer (extracted from storyboard_viewer.py 06/05)."""


def _css() -> str:
    return """
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #0d1117; color: #c9d1d9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }

/* ── Top bar / nav ─────────────────────────────────────── */
.top-bar { padding: 8px 16px; background: #161b22; border-bottom: 1px solid #30363d; display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }

/* ── Refactored top frame (storyboard) ──────────────────────────────── */
.tf-frame {
  background:#161b22; border-bottom:1px solid #30363d;
  padding:6px 16px;
}
.tf-row { display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
.tf-row-main { padding:6px 0; }
.tf-brand {
  font-weight:700; color:#FF6A00; font-size:0.85em;
  letter-spacing:0.04em;
}
.tf-divider { color:#444; }
.tf-title {
  font-size:1.1em; font-weight:600; color:#fff;
  margin:0; padding:0;
}
.tf-script {
  font-size:0.85em; color:#9ca3af; font-style:italic;
}
.tf-stats {
  font-size:0.72em; color:#6e7681;
  margin-left:auto;
}
.tf-nav { display:flex; gap:6px; }
.tf-nav-item {
  font-size:0.76em; color:#9ca3af;
  padding:3px 10px; border-radius:4px;
  text-decoration:none;
  transition:background 0.12s, color 0.12s;
}
.tf-nav-item:hover {
  background:#21262d; color:#fff;
}
.tf-thumbs {
  display:flex; align-items:center; gap:10px;
  padding:6px 0 4px; border-top:1px dashed #30363d;
  margin-top:4px;
}
.tf-label { font-size:0.78em; color:#9ca3af; }
.tf-thumbs select {
  background:#0d1117; color:#fff;
  border:1px solid #30363d; border-radius:4px;
  padding:3px 8px; font-size:0.8em; cursor:pointer;
  font-family:inherit;
}
.tf-thumbs select:focus { outline:none; border-color:#FF6A00; }
.tf-thumb-img {
  height:48px; aspect-ratio:16/9;
  object-fit:cover; border-radius:4px;
  border:1px solid #30363d;
  background:#0d1117;
}
.tf-thumb-link {
  font-size:0.72em; color:#FF6A00;
  text-decoration:none; padding:2px 8px;
  border:1px solid #FF6A00; border-radius:4px;
}
.tf-thumb-link:hover { background:#FF6A00; color:#fff; }
.top-bar a { color: #58a6ff; text-decoration: none; font-size: 0.85em; }
.top-bar h1 { font-size: 1.1em; color: #fff; flex: 1; }
.top-bar .stats { font-size: 0.75em; color: #6e7681; }
.top-bar select { background: #16213e; color: #e0e0e0; border: 1px solid #334155; padding: 6px 12px; border-radius: 6px; font-size: 0.85em; }

/* ── Layout: sidebar + main ────────────────────────────── */
.layout { display: flex; }
.sidebar { width: 220px; padding: 10px; background: #161b22; border-right: 1px solid #30363d; overflow-y: auto; transition: width 0.2s, padding 0.2s, opacity 0.2s; position: sticky; top: 0; height: 100vh; flex-shrink: 0; }
.sidebar.collapsed { width: 0; padding: 0; overflow: hidden; opacity: 0; border: none; }
/* Sidebar collapse toggle : fixed pour rester visible au scroll, top
   ajusté à 80px pour ne pas être recouvert par le top frame refactoré
   (brand+title+nav+stats ≈ 60px tall). */
.sidebar-toggle {
  position: fixed; left: 220px; top: 80px; z-index: 100;
  background: #21262d; border: 1px solid #30363d; color: #8b949e;
  cursor: pointer; padding: 8px 10px; border-radius: 0 6px 6px 0;
  font-size: 18px; transition: left 0.2s, top 0.2s;
  box-shadow: 2px 2px 8px rgba(0,0,0,0.4);
}
.sidebar-toggle:hover { background: #30363d; color: #fff; }
.sidebar.collapsed + .sidebar-toggle { left: 0; }
.sidebar h3 { font-size: 0.7em; color: #6e7681; text-transform: uppercase; margin-bottom: 6px; }
.snav-item { display: block; padding: 4px 8px; margin: 1px 0; border-radius: 4px; color: #c9d1d9; text-decoration: none; font-size: 0.75em; }
.snav-item:hover { background: #21262d; }
.snav-item.active { background: #1f6feb33; border-left: 3px solid #58a6ff; }
.main { flex: 1; padding: 12px 16px; overflow-y: auto; }

/* ── Voice refs bar ────────────────────────────────────── */
.vref-bar { background: #0d1117; border: 1px solid #30363d; border-radius: 8px; padding: 8px 14px; margin-bottom: 12px; display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
.vref-title { font-size: 0.7em; font-weight: 700; color: #6e7681; text-transform: uppercase; letter-spacing: 0.05em; margin-right: 8px; }
.vref-item { display: flex; align-items: center; gap: 6px; }
.vref-name { font-size: 0.8em; font-weight: 600; }
.vref-item audio { height: 28px; max-width: 180px; }
.vref-dur { font-size: 0.7em; color: #6e7681; }

/* ── Voice selector (microlearning) ────────────────────── */
.vsel-bar { padding: 8px 16px; background: #0d1117; border-bottom: 1px solid #21262d; display: flex; align-items: center; gap: 14px; flex-wrap: wrap; position: sticky; top: 0; z-index: 10; }
.vsel-group { display: flex; align-items: center; gap: 8px; }
.vsel-group.actions { gap: 6px; }
.vsel-divider { width: 1px; align-self: stretch; background: #30363d; margin: 2px 4px; }
.vsel-label { font-size: 0.7em; font-weight: 700; color: #6e7681; text-transform: uppercase; letter-spacing: 0.05em; }
.vsel-opt { font-size: 0.72em; color: #c9d1d9; cursor: pointer; padding: 3px 9px; border-radius: 5px; background: #21262d; }
.vsel-opt:has(input:checked) { background: #1f6feb; color: #fff; }
.vsel-opt input { display: none; }
.vsel-btn { background: #21262d; color: #ddd; border: 1px solid #444; border-radius: 4px; padding: 4px 12px; cursor: pointer; font-size: 0.78em; font-weight: 600; transition: background 0.15s, border-color 0.15s; }
.vsel-btn:hover:not(:disabled) { background: #30363d; }
.vsel-btn.play { color: #ddd; }
.vsel-btn.preview { background: #16213e; color: #4ecdc4; border-color: #4ecdc4; }
.vsel-btn.preview:hover:not(:disabled) { background: #1f3a5f; }
.vsel-btn.final { background: #1a3a1a; color: #4ade80; border-color: #4ade80; }
.vsel-btn.final:hover:not(:disabled) { background: #2a5a2a; }
.vsel-btn:disabled { opacity: 0.35; cursor: not-allowed; }
.vsel-player { flex: 1; min-width: 220px; max-width: 420px; display: flex; align-items: center; gap: 8px; }
.vsel-player audio { height: 28px; flex: 1; min-width: 200px; }

/* ── Final video overlay ───────────────────────────────── */
#finalVideoOverlay { display: none; position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: #000; z-index: 300; flex-direction: column; align-items: center; justify-content: center; }
#finalVideoOverlay.active { display: flex; }
#finalVideoOverlay .fv-header { position: absolute; top: 0; left: 0; right: 0; display: flex; justify-content: space-between; align-items: center; padding: 12px 20px; background: linear-gradient(rgba(0,0,0,0.85),transparent); z-index: 2; }
#finalVideoOverlay .fv-title { color: #ddd; font-size: 0.9em; }
#finalVideoOverlay .fv-title b { color: #4ade80; }
#finalVideoOverlay .fv-close { background: #333; color: #fff; border: none; width: 36px; height: 36px; border-radius: 50%; font-size: 1.2em; cursor: pointer; }
#finalVideoOverlay .fv-close:hover { background: #ef4444; }
#finalVideoOverlay video { max-width: 95vw; max-height: 92vh; background: #000; }

/* ── Mode toggle (episode projects) ────────────────────── */
.mode-toggle { display: flex; justify-content: center; gap: 0; margin-bottom: 15px; }
.mode-btn { padding: 8px 24px; border: 2px solid #6366f1; background: transparent; color: #6366f1; cursor: pointer; font-size: 0.9em; font-weight: 600; }
.mode-btn:first-child { border-radius: 8px 0 0 8px; }
.mode-btn:last-child { border-radius: 0 8px 8px 0; }
.mode-btn.active { background: #6366f1; color: #fff; }

/* ── Section divider ───────────────────────────────────── */
.section-divider { background: #1a1a3e; color: #a78bfa; padding: 6px 14px; border-radius: 6px; font-size: 0.8em; font-weight: 700; margin: 14px 0 6px; text-transform: uppercase; letter-spacing: 0.04em; }
.section-divider span { background: #6366f1; color: #fff; padding: 2px 8px; border-radius: 4px; margin-right: 8px; }

/* ── Shot panel (used for all types) ───────────────────── */
.shot-panel { background: #161b22; border: 1px solid #30363d; border-radius: 8px; margin-bottom: 10px; overflow: hidden; }
.shot-header { display: flex; align-items: center; gap: 10px; padding: 6px 12px; background: #21262d; }
.shot-num { font-weight: 700; color: #58a6ff; font-size: 0.9em; }
.shot-dur { font-size: 0.7em; color: #6e7681; background: #0d1117; padding: 1px 6px; border-radius: 4px; }
.shot-speaker { font-weight: 600; font-size: 0.85em; }
.badge { font-size: 0.6em; padding: 2px 6px; border-radius: 8px; }
.badge-ok { background: #065f46; color: #34d399; }
.reject-all-btn { margin-left: auto; padding: 2px 10px; border-radius: 4px; border: 1px solid #ef4444; background: rgba(239,68,68,0.15); color: #ef4444; cursor: pointer; font-size: 0.7em; font-weight: 600; }
.reject-all-btn:hover { background: #ef4444; color: #fff; }
.shot-text { padding: 8px 12px; font-size: 0.85em; line-height: 1.5; color: #e6edf3; border-bottom: 1px solid #21262d; }
.shot-prompt { padding: 4px 12px; font-size: 0.65em; font-family: monospace; color: #c9d1d9; border-bottom: 1px solid #21262d; max-height: 36px; overflow: hidden; cursor: pointer; }
.shot-prompt:hover { max-height: none; }
.shot-prompt.flux-prompt { color: #a78bfa; border-left: 2px solid #a78bfa; }
.prompt-prefix, .prompt-suffix { color: #484f58; }
.prompt-label-flux { color: #a78bfa; font-weight: 700; }

/* ── Variant cards (images/videos in a row) ────────────── */
.variants-row { display: flex; gap: 4px; padding: 6px; overflow-x: auto; }
body.microlearning .variant-card { width: 288px; }
body.episode .variant-card { width: 220px; }
.variant-card { flex: 0 0 auto; width: 180px; border-radius: 6px; overflow: hidden; transition: border 0.2s, box-shadow 0.2s, opacity 0.2s; position: relative; border: 3px solid transparent; display: flex; flex-direction: column; }
.variant-card.variant-new { border: 4px solid #d4a017; box-shadow: 0 0 8px rgba(212,160,23,0.4); }
.new-badge { position: absolute; top: 3px; right: 3px; background: #d4a017; color: #000; font-size: 0.55em; font-weight: 800; padding: 2px 6px; border-radius: 3px; z-index: 2; letter-spacing: 0.5px; }
.variant-card.variant-approved { border: 4px solid #22c55e; box-shadow: 0 0 10px rgba(34,197,94,0.5); }
.variant-card.variant-passable { border: 4px solid #f59e0b; box-shadow: 0 0 8px rgba(245,158,11,0.4); opacity: 0.7; }
.variant-card.variant-rejected { border: 4px solid #ef4444; box-shadow: 0 0 6px rgba(239,68,68,0.3); opacity: 0.35; }
.variant-label { position: absolute; top: 3px; left: 3px; background: rgba(0,0,0,0.7); color: #fff; font-size: 0.6em; font-weight: 700; padding: 1px 5px; border-radius: 3px; z-index: 1; }
.variant-card img { width: 100%; display: block; cursor: pointer; transform-origin: center center; transition: transform 0.15s ease-out; }
.zoom-badge { position: absolute; top: 3px; right: 3px; background: rgba(0,0,0,0.7); color: #fff; font-size: 0.55em; font-weight: 700; padding: 1px 5px; border-radius: 3px; z-index: 2; pointer-events: none; display: none; }

/* ── Free/Archives sidebar ────────────────────────────── */
#free-sidebar { position: fixed; right: 0; top: 40px; width: 50vw; max-width: 1100px; height: calc(100vh - 40px); background: #0d1117; border-left: 2px solid #30363d; z-index: 100; padding: 10px; display: none; overflow: hidden; }
#free-sidebar-inner { height: calc(100% - 80px); overflow-y: auto; }
body.has-free-sidebar #free-sidebar { display: flex; flex-direction: column; }
body.has-free-sidebar { margin-right: calc(50vw + 10px); }
#free-sidebar h3 { color: #58a6ff; font-size: 0.85em; margin: 0 0 6px 0; flex-shrink: 0; }
#free-sidebar .char-group { margin-bottom: 8px; }
#free-sidebar .char-group-title { color: #c9d1d9; font-size: 0.65em; font-weight: 700; padding: 3px 8px; background: #161b22; border-radius: 3px; display: inline-block; cursor: pointer; user-select: none; }
#free-sidebar .char-group-title:hover { background: #21262d; }
#free-sidebar .char-group-title::before { content: '▼ '; font-size: 0.7em; }
#free-sidebar .char-group.collapsed .char-group-title::before { content: '▶ '; }
#free-sidebar .char-group.collapsed .char-content { display: none; }
#free-sidebar .char-content { display: flex; gap: 8px; margin-top: 4px; }
#free-sidebar .char-col { display: flex; flex-wrap: wrap; gap: 3px; align-content: flex-start; }
#free-sidebar .char-col-current { flex: 3; }
#free-sidebar .char-col-other { flex: 2; border-left: 1px solid #30363d; padding-left: 8px; }
#free-sidebar .char-col-label { font-size: 0.5em; color: #484f58; width: 100%; margin-bottom: 2px; }
#free-sidebar .free-img { width: 112px; height: auto; border-radius: 4px; cursor: grab; border: 2px solid transparent; transition: border 0.2s; }
#free-sidebar .free-img:hover { border-color: #58a6ff; }
#free-sidebar .free-img.dragging { opacity: 0.4; }
#free-sidebar .char-col-other .free-img { width: 90px; opacity: 0.7; }
#free-sidebar .free-label { font-size: 0.4em; color: #6e7681; text-align: center; width: 112px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#free-trash { flex-shrink: 0; min-height: 70px; border: 2px dashed #484f58; border-radius: 8px; margin-top: 8px; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; color: #484f58; font-size: 0.7em; transition: border-color 0.2s, background 0.2s; gap: 3px; padding: 6px; overflow-y: auto; max-height: 120px; }
#free-trash.drag-over { border-color: #ef4444; background: rgba(239,68,68,0.1); color: #ef4444; }
#free-trash .free-img { width: 50px; opacity: 0.3; filter: grayscale(0.7); cursor: grab; }
.shot-panel.drop-target { outline: 3px dashed #58a6ff; outline-offset: -3px; background: rgba(88,166,255,0.05); }
.assign-confirm { display: none; position: absolute; bottom: 4px; right: 4px; background: #238636; color: #fff; border: none; padding: 4px 10px; border-radius: 4px; font-size: 0.65em; cursor: pointer; z-index: 5; }
.assign-confirm:hover { background: #2ea043; }
.shot-panel .assign-preview { position: absolute; top: 4px; right: 4px; max-width: 80px; border-radius: 4px; border: 2px solid #58a6ff; z-index: 5; display: none; }
.variant-card.has-locked-zoom .zoom-badge { display: block; background: rgba(34,197,94,0.8); }
.variant-card video { width: 100%; display: block; }
.variant-no-asset { width: 100%; height: 100px; background: #21262d; display: flex; align-items: center; justify-content: center; color: #484f58; font-size: 1.2em; font-weight: 700; }

/* ── Stock channels (G=Drawings, H=Pictogrammes, I=Emojis) ─────────────
   Visual contract : same card chrome as A-F so the grid stays uniform,
   but a subtle inner ring marks them as "stock" (not Klein/Flux-generated)
   plus rank/score badges and the source label below the image. */
.variant-card.stock-channel { background: #0a1622; border-color: rgba(88,166,255,0.25); }
.variant-card.stock-channel .variant-label { color: #58a6ff; }
.variant-card.stock-channel img { background: #fff; }
.variant-card.stock-channel.stock-empty { background: #1a1a1a; opacity: 0.4; }
/* Verdict overrides for stock channels — same specificity bump as A-F
   variants. Without these the .stock-channel rule above clobbers the
   green/amber/red border-color set by .variant-approved et al. */
.variant-card.stock-channel.variant-approved { border-color: #22c55e; box-shadow: 0 0 10px rgba(34,197,94,0.5); }
.variant-card.stock-channel.variant-passable { border-color: #f59e0b; box-shadow: 0 0 8px rgba(245,158,11,0.4); opacity: 0.7; }
.variant-card.stock-channel.variant-rejected { border-color: #ef4444; box-shadow: 0 0 6px rgba(239,68,68,0.3); opacity: 0.35; }
.stock-rank-badge { position: absolute; top: 6px; right: 6px; background: rgba(88,166,255,0.85); color: #fff; font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 3px; z-index: 3; pointer-events: none; }
.stock-score-badge { position: absolute; top: 6px; right: 60px; background: rgba(0,0,0,0.75); color: #ffd76a; font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 3px; z-index: 3; pointer-events: none; font-family: monospace; }
.stock-source-label { font-size: 10px; color: #888; padding: 3px 6px; background: #0d1117; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.variant-card.stock-channel .stock-img { cursor: ns-resize; }   /* hint that wheel scroll cycles */

/* ── Episode mode: wider cards, 9:16 aspect ────────────── */
.episode-card { width: auto; flex: 1; max-width: 33%; }
.episode-card img, .episode-card video { aspect-ratio: 9/16; object-fit: cover; }

/* ── Variant toolbar (version selector + verdict buttons) ─ */
.variant-toolbar { display: flex; align-items: center; justify-content: space-between; padding: 3px 6px; background: #0d1117; min-height: 28px; }
.variant-actions { display: flex; gap: 3px; }
.variant-btn { width: 22px; height: 22px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.3); cursor: pointer; font-size: 11px; font-weight: bold; display: flex; align-items: center; justify-content: center; transition: transform 0.15s; }
.variant-btn:hover { transform: scale(1.2); }
.variant-btn-approve { background: rgba(34,197,94,0.8); color: white; }
.variant-btn-approve:hover { background: #22c55e; }
.variant-btn-passable { background: rgba(245,158,11,0.8); color: white; }
.variant-btn-passable:hover { background: #f59e0b; }
.variant-btn-reject { background: rgba(239,68,68,0.8); color: white; }
.variant-btn-reject:hover { background: #ef4444; }
.version-selector { display: flex; gap: 2px; flex-wrap: wrap; }
.ver-btn { padding: 1px 5px; font-size: 0.55em; font-weight: 700; border: 1px solid rgba(255,255,255,0.3); border-radius: 3px; cursor: pointer; background: rgba(0,0,0,0.6); color: #aaa; }
.ver-btn:hover { background: rgba(99,102,241,0.8); color: #fff; }
.ver-btn.active { background: #6366f1; color: #fff; border-color: #6366f1; }

/* ── Cut segments (LinkedIn) ───────────────────────────── */
.cut-seg { margin: 8px 0; padding: 10px; background: #0d1117; border-radius: 6px; border: 1px solid #21262d; }
.cut-header { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.cut-text { font-size: 0.8em; color: #8b949e; flex: 1; line-height: 1.4; }
.cut-assets { display: flex; gap: 12px; }
.cut-col { flex: 1; padding: 8px; border-radius: 6px; border: 3px solid transparent; transition: border 0.2s, box-shadow 0.2s; }
.cut-col.variant-approved { border: 4px solid #22c55e; box-shadow: 0 0 10px rgba(34,197,94,0.4); }
.cut-col.variant-passable { border: 4px solid #f59e0b; box-shadow: 0 0 8px rgba(245,158,11,0.4); opacity: 0.7; }
.cut-col.variant-rejected { border: 4px solid #ef4444; box-shadow: 0 0 8px rgba(239,68,68,0.3); opacity: 0.4; }
.cut-col.variant-new { border: 4px solid #d4a017; box-shadow: 0 0 8px rgba(212,160,23,0.4); }
.cut-label { font-size: 0.7em; font-weight: 700; color: #6e7681; text-transform: uppercase; margin-bottom: 4px; }
.cut-video { width: 100%; max-width: 280px; border-radius: 4px; }
.cut-missing { font-size: 0.75em; color: #f85149; font-style: italic; }

/* ── LinkedIn sections ─────────────────────────────────── */
.li-section { margin: 16px 0; padding: 12px; background: #161b22; border-radius: 8px; border: 1px solid #30363d; max-width: 1100px; }
.li-section-title { font-size: 0.85em; font-weight: 700; color: #8b949e; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 10px; padding-bottom: 6px; border-bottom: 1px solid #21262d; }
.li-header { display: flex; gap: 20px; margin-bottom: 20px; align-items: flex-start; }
.li-selfies { display: flex; gap: 8px; flex-shrink: 0; }
.li-selfie { width: 160px; height: auto; border-radius: 8px; border: 2px solid #30363d; }
.li-info { flex: 1; }
.li-author { font-size: 1.4em; font-weight: 700; color: #fff; margin-bottom: 4px; }
.li-source { font-size: 0.75em; color: #58a6ff; word-break: break-all; }
.li-prompt { font-size: 0.7em; color: #6e7681; font-family: monospace; margin-top: 8px; padding: 6px 8px; background: #161b22; border-radius: 4px; max-height: 60px; overflow-y: auto; }
.li-segment { padding: 8px 12px; margin: 4px 0; background: #161b22; border-radius: 6px; font-size: 0.9em; line-height: 1.5; border-left: 3px solid #58a6ff; }
.li-seg-num { font-weight: 700; color: #58a6ff; margin-right: 6px; }
.li-emotion { font-size: 0.75em; color: #f59e0b; background: rgba(245,158,11,0.15); padding: 1px 6px; border-radius: 8px; margin-left: 6px; }
.li-asset-row { display: flex; align-items: center; gap: 10px; padding: 6px 0; border-bottom: 1px solid #21262d; }
.li-asset-row:last-child { border-bottom: none; }
.li-asset-name { font-family: monospace; font-size: 0.8em; color: #c9d1d9; min-width: 220px; }
.li-dur { font-size: 0.75em; color: #6e7681; }
.li-date { font-size: 0.7em; color: #484f58; font-family: monospace; margin-left: auto; }
audio { height: 32px; max-width: 300px; }

/* ── Per-shot inline audio preview (episodes) ────────── */
.shot-audio-inline { display: flex; align-items: center; gap: 10px; margin: 8px 0 4px; padding: 6px 10px;
                     background: rgba(88,166,255,0.08); border-left: 3px solid #58a6ff; border-radius: 4px; }
.shot-audio-inline.missing { background: rgba(248,81,73,0.08); border-left-color: #f85149; }
.shot-audio-inline audio { flex: 0 0 260px; height: 30px; max-width: 260px; }
.shot-audio-inline .audio-meta { font-size: 0.75em; color: #8b949e; font-family: monospace; line-height: 1.3; }
.shot-audio-inline .audio-badge { font-size: 0.7em; color: #4ade80; font-weight: 700; padding: 2px 6px;
                                   background: rgba(74,222,128,0.1); border-radius: 3px; }
.shot-audio-inline.missing .audio-badge { color: #f85149; background: rgba(248,81,73,0.1); }
.shot-audio-inline .audio-file { color: #6e7681; font-size: 0.7em; word-break: break-all; }
.shot-audio-inline .audio-dur { color: #58a6ff; font-weight: 700; }
.li-video-inline { max-width: 200px; max-height: 360px; border-radius: 4px; }
.li-video-row { align-items: flex-start; }

/* ── LinkedIn segment unified cards (lineage view) ────── */
.li-seg-card { margin: 10px 0; padding: 12px; background: #0d1117; border: 1px solid #30363d; border-radius: 8px; }
.li-seg-head { display: flex; gap: 12px; align-items: flex-start; margin-bottom: 10px; }
.li-seg-head-num { font-weight: 700; color: #58a6ff; font-size: 1em; min-width: 60px; }
.li-seg-head-text { flex: 1; color: #c9d1d9; font-size: 0.82em; line-height: 1.5; }
.li-seg-assets { display: grid; grid-template-columns: repeat(auto-fill, 220px); gap: 10px; justify-content: start; }
.li-seg-asset { background: #161b22; border-radius: 6px; padding: 8px; display: flex; flex-direction: column; gap: 5px; width: 220px; box-sizing: border-box; }
.li-seg-asset-label { font-size: 0.65em; color: #79c0ff; text-transform: uppercase; letter-spacing: 0.5px; font-weight: 700; }
.li-seg-asset-name { font-size: 0.65em; color: #6e7681; word-break: break-all; font-family: monospace; }
.li-seg-asset audio { width: 100%; height: 30px; max-width: none; }
.li-seg-asset video { width: 100%; max-height: 200px; border-radius: 4px; background: #000; }
.li-seg-asset img { width: 100%; max-height: 200px; object-fit: contain; border-radius: 4px; background: #000; }
.li-seg-asset-missing { font-size: 0.7em; color: #f85149; font-style: italic; padding: 6px 0; }
.li-seg-asset-archived-badge { font-size: 0.6em; color: #d29922; font-weight: 700; }
.li-seg-meta { margin-top: 8px; }
.li-seg-meta summary { font-size: 0.7em; color: #6e7681; cursor: pointer; padding: 4px 0; }
.li-seg-meta-body { font-size: 0.7em; color: #8b949e; padding: 6px 8px; background: #161b22; border-radius: 4px; font-family: monospace; white-space: pre-wrap; }

/* ── Lightbox ──────────────────────────────────────────── */
.lightbox { display: none; position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0,0,0,0.92); z-index: 200; justify-content: center; align-items: center; cursor: pointer; }
.lightbox img, .lightbox video { max-width: 95vw; max-height: 95vh; border-radius: 8px; }
.lightbox-close { position: fixed; top: 20px; right: 30px; color: #fff; font-size: 1.5em; cursor: pointer; z-index: 201; background: #333; width: 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }
.lightbox-close:hover { background: #ef4444; }

/* ── Preview overlay ───────────────────────────────────── */
#previewOverlay { display:none; position:fixed; top:0; left:0; width:100vw; height:100vh; background:#000; z-index:300; flex-direction:column; align-items:center; justify-content:center; }
#previewOverlay.active { display:flex; }
#previewOverlay .pv-header { position:absolute; top:0; left:0; right:0; display:flex; justify-content:space-between; align-items:center; padding:12px 20px; background:linear-gradient(rgba(0,0,0,0.8),transparent); z-index:2; }
#previewOverlay .pv-close { background:#333; color:#fff; border:none; width:36px; height:36px; border-radius:50%; font-size:1.2em; cursor:pointer; }
#previewOverlay .pv-close:hover { background:#ef4444; }
#previewOverlay .pv-counter { color:#aaa; font-size:0.9em; }
#previewOverlay .pv-img { max-width:92vw; max-height:70vh; object-fit:contain; border-radius:6px; transition:opacity 0.15s; }
#previewOverlay .pv-text { color:#ccc; font-size:1em; margin-top:16px; max-width:80vw; text-align:center; min-height:2em; }
#previewOverlay .pv-controls { position:absolute; bottom:0; left:0; right:0; padding:16px 24px 20px; background:linear-gradient(transparent,rgba(0,0,0,0.85)); display:flex; flex-direction:column; gap:8px; z-index:2; }
#previewOverlay .pv-timeline { width:100%; height:6px; background:#333; border-radius:3px; cursor:pointer; position:relative; }
#previewOverlay .pv-progress { height:100%; background:#4ecdc4; border-radius:3px; width:0%; transition:width 0.1s linear; }
#previewOverlay .pv-bar { display:flex; justify-content:space-between; align-items:center; color:#aaa; font-size:0.8em; }
#previewOverlay .pv-bar button { background:#222; color:#ddd; border:1px solid #444; border-radius:4px; padding:4px 14px; cursor:pointer; font-size:0.85em; }
#previewOverlay .pv-bar button:hover { background:#333; border-color:#4ecdc4; }
.shot-panel.pv-active { outline:3px solid #4ecdc4; outline-offset:-3px; }
#previewOverlay .pv-verdicts { display:flex; gap:8px; justify-content:center; margin-top:8px; }
#previewOverlay .pv-verdicts button { padding:6px 16px; border-radius:4px; cursor:pointer; font-size:0.85em; border:2px solid transparent; }
#previewOverlay .pv-verdict-approve { background:#1a3a1a; color:#4ade80; border-color:#4ade80; }
#previewOverlay .pv-verdict-passable { background:#3a2a0a; color:#fbbf24; border-color:#fbbf24; }
#previewOverlay .pv-verdict-reject { background:#3a1a1a; color:#ef4444; border-color:#ef4444; }
#previewOverlay .pv-verdict-approve:hover { background:#2a5a2a; }
#previewOverlay .pv-verdict-passable:hover { background:#5a4a1a; }
#previewOverlay .pv-verdict-reject:hover { background:#5a2a2a; }

/* ── Now-playing indicator ─────────────────────────────── */
.now-playing { position: fixed; bottom: 15px; right: 15px; background: #16213e; border: 2px solid #4ecdc4; border-radius: 8px; padding: 10px 16px; font-size: 0.85em; display: none; z-index: 100; }

/* ── Grid mode (episode prompts view) ──────────────────── */
.grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; max-width: 1200px; margin: 0 auto; }
.prompt-section { padding: 5px 10px; border-bottom: 1px solid #0d1117; }
.prompt-label { font-size: 0.65em; color: #666; text-transform: uppercase; }
.prompt-value.dialogue { font-size: 0.95em; font-style: italic; color: #fff; padding: 3px 0; }
.prompt-value.prompt-text { color: #8b8fa3; font-family: monospace; font-size: 0.68em; max-height: 60px; overflow-y: auto; line-height: 1.3; }

@media (max-width: 800px) { .grid { grid-template-columns: 1fr; } .sidebar { width: 140px; } }

/* ── Page section blocks (microlearning : thumbs / preview / scenes / lc / final) */
.po-block { margin: 8px 16px; padding: 8px 12px; background: #0d1117; border: 1px solid #30363d; border-radius: 8px; }
.po-block summary { cursor: pointer; list-style: none; }
.po-block summary::-webkit-details-marker { display: none; }
.po-block summary::before { content: '▸'; color: #6e7681; margin-right: 8px; transition: transform 0.15s; }
.po-block[open] summary::before { transform: rotate(90deg); }
.po-block-title { font-size: 0.85em; font-weight: 600; color: #fff; }
.po-block-meta { font-size: 0.78em; color: #9ca3af; font-weight: 400; }
.po-row {
  display: flex; gap: 6px; padding: 8px 0 4px;
  overflow-x: auto;
  scroll-snap-type: x proximity;
}
.po-tile {
  flex: 0 0 auto;
  position: relative;
  width: 140px; aspect-ratio: 16/9;
  background: #000; border-radius: 4px; overflow: hidden;
  border: 1px solid #30363d;
  scroll-snap-align: start;
  transition: transform 0.12s, box-shadow 0.12s;
}
.po-tile:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(255, 106, 0, 0.4); border-color: #FF6A00; }
.po-tile video,
.po-tile img {
  width: 100%; height: 100%;
  object-fit: cover; display: block;
  position: absolute; top: 0; left: 0;
}
.po-tile-label {
  position: absolute; bottom: 2px; left: 4px;
  font-size: 0.65em; color: #fff;
  background: rgba(0,0,0,0.65); padding: 1px 6px; border-radius: 2px;
}
.po-tile-lc { width: 200px; border-color: #FF6A00; }
.po-empty { color: #6e7681; font-size: 0.78em; }
.po-empty code { background: #161b22; padding: 1px 6px; border-radius: 3px; }
.po-final { padding: 8px 0 4px; }
.po-final-meta { color: #9ca3af; font-size: 0.78em; margin-top: 4px; }

/* DESCRIPTION panel — surfaces the YouTube upload pack (titre, description,
   tags, thumbnails picks, settings) from output/<ep>/UPLOAD_<ep>.md.
   Rendered as monospace pre to preserve markdown tables + lists exactly. */
.po-description { padding: 8px 0 4px; }
.po-description-meta {
  color: #9ca3af; font-size: 0.78em; margin: 0 0 8px;
}
.po-description-meta code { background: #161b22; padding: 1px 6px; border-radius: 3px; }
.po-description-meta a { color: #FF6A00; text-decoration: none; margin-left: 6px; }
.po-description-meta a:hover { text-decoration: underline; }
.po-description-md {
  font-family: 'JetBrains Mono', ui-monospace, 'SF Mono', Menlo, monospace;
  font-size: 12px; line-height: 1.55;
  color: #d1d5db;
  background: #0a0e14;
  border: 1px solid #30363d;
  border-radius: 6px;
  padding: 14px 18px;
  margin: 0;
  max-height: 720px;
  overflow: auto;
  white-space: pre-wrap;
  word-wrap: break-word;
}

.po-block-link {
  font-size: 0.72em; color: #FF6A00; text-decoration: none;
  margin-left: 8px; padding: 1px 8px; border: 1px solid #FF6A00; border-radius: 3px;
}
.po-block-link:hover { background: #FF6A00; color: #fff; }

/* ── THUMBNAILS section : A/B side-by-side, not dropdown ───────────── */
.po-thumb-row {
  display: flex; gap: 12px;
  padding: 10px 0 4px;
  align-items: flex-start; flex-wrap: wrap;
}
.po-thumb-tile {
  flex: 0 0 auto;
  display: flex; flex-direction: column;
  width: 280px;
  text-decoration: none;
  border-radius: 6px;
  overflow: hidden;
  background: #161b22; border: 2px solid #30363d;
  transition: transform 0.12s, box-shadow 0.12s, border-color 0.12s;
}
.po-thumb-tile:hover {
  transform: translateY(-3px);
  box-shadow: 0 6px 20px rgba(255,106,0,0.35);
  border-color: #FF6A00;
}
.po-thumb-tile.is-winner {
  border-color: #FF6A00; border-width: 3px;
  box-shadow: 0 0 0 1px rgba(255,106,0,0.25), 0 4px 14px rgba(255,106,0,0.25);
}
.po-thumb-tile.is-winner .po-thumb-label {
  background: #FF6A00; color: #fff;
}
.po-thumb-tile img {
  width: 100%; aspect-ratio: 16/9;
  object-fit: cover; display: block;
}
.po-thumb-label {
  padding: 6px 10px; font-size: 0.78em; color: #fff;
  background: #0d1117; font-weight: 600;
  text-transform: uppercase; letter-spacing: 0.04em;
  font-family: 'Poppins', sans-serif, system-ui;
}

/* ── PREVIEW section : voice player left + video right (compact) ──────
   Half-height vs initial design — the right column caps the video stage
   at 240px so the whole block stays under ~280px tall. */
.po-preview {
  display: grid;
  grid-template-columns: minmax(260px, 1fr) minmax(320px, 1.6fr);
  gap: 12px;
  padding: 6px 0 2px;
}
.po-preview-section-label {
  font-size: 0.66em; color: #FF6A00; font-weight: 700;
  letter-spacing: 0.06em; margin-bottom: 4px;
}
.po-preview-left, .po-preview-right {
  background: #161b22; border: 1px solid #30363d; border-radius: 6px;
  padding: 8px 10px;
  display: flex; flex-direction: column; gap: 6px;
}
.po-preview-audio { width: 100%; height: 32px; }
.po-preview-controls {
  display: flex; gap: 4px; flex-wrap: wrap;
}
.po-btn {
  background: #21262d; color: #fff; border: 1px solid #30363d;
  border-radius: 4px; padding: 3px 10px; cursor: pointer;
  font-size: 0.74em; font-family: inherit;
  transition: background 0.12s, border-color 0.12s;
}
.po-btn:hover { background: #30363d; border-color: #FF6A00; }
.po-btn-primary { background: #FF6A00; border-color: #FF6A00; font-weight: 600; }
.po-btn-primary:hover { background: #ff7a1a; border-color: #ff7a1a; }
.po-btn-ghost { background: transparent; border-color: #30363d; color: #9ca3af; }
.po-preview-status {
  padding: 5px 8px; border-radius: 4px; background: #0d1117;
  font-size: 0.74em; color: #9ca3af; min-height: 1.8em;
  display: flex; flex-direction: column; gap: 2px;
}
.po-preview-status .po-preview-shot-id {
  font-family: 'Courier New', monospace; color: #FF6A00; font-weight: 600;
  font-size: 0.95em;
}
.po-preview-status .po-preview-shot-text {
  color: #fff; font-style: italic;
}
.po-preview-stage {
  position: relative;
  width: 100%;
  max-width: 546px;            /* 420 × 1.3 */
  aspect-ratio: 16/9;
  background: #000; border-radius: 4px; overflow: hidden;
  border: 1px solid #30363d;
}
.po-preview-video, .po-preview-image {
  position: absolute; top: 0; left: 0;
  width: 100%; height: 100%; object-fit: cover;
}
.po-preview-asset-tag {
  font-size: 0.68em; color: #6e7681;
  font-family: 'Courier New', monospace;
}
@media (max-width: 980px) {
  .po-preview { grid-template-columns: 1fr; }
  .po-preview-stage { max-width: none; }
}

/* ── Per-shot thumbnail-candidate checkbox ─────────────────────────────── */
.thumb-cand-ctrl {
  display: flex; align-items: center;
  margin: 4px 0 0; padding: 4px 8px;
  font-size: 0.78em; color: #aaa;
  border-top: 1px solid #1f2937;
}
.thumb-cand-ctrl.tc-cand-active {
  background: linear-gradient(90deg, rgba(255,106,0,0.12) 0%, transparent 100%);
  border-top-color: #FF6A00;
}
.thumb-cand-ctrl .tc-cand-toggle {
  cursor: pointer; user-select: none;
  display: inline-flex; align-items: center; gap: 6px;
  padding: 2px 6px; border-radius: 4px;
  transition: background 0.15s;
}
.thumb-cand-ctrl .tc-cand-toggle:hover { background: #1f2937; }
.thumb-cand-ctrl input[type="checkbox"] { margin: 0; cursor: pointer; }
.thumb-cand-ctrl .tc-cand-icon { font-size: 0.95em; }
.thumb-cand-ctrl.tc-cand-active .tc-cand-label { color: #FF6A00; font-weight: 600; }

/* ── Per-shot segment audio (microlearning) ───────────────────────────── */
.shot-audio-inline.shot-audio-seg {
  display:flex; align-items:center; gap:10px;
  padding:6px 10px;
}
.shot-audio-seg .seg-audio { display:none; }
.shot-audio-seg .seg-play {
  flex:0 0 auto;
  background:#FF6A00; color:#fff;
  border:none; border-radius:50%;
  width:32px; height:32px;
  font-size:0.85em; cursor:pointer;
  display:flex; align-items:center; justify-content:center;
  transition:filter 0.15s, transform 0.1s;
}
.shot-audio-seg .seg-play:hover { filter:brightness(1.15); }
.shot-audio-seg .seg-play.playing { background:#22c55e; }
.shot-audio-seg .seg-play:active { transform:scale(0.92); }

/* ── List-card intro panel (replaces variants-row for technique_N intro) ─ */
.list-card-panel {
  display:flex; flex-direction:column; gap:6px;
  margin:8px 0; padding:10px 12px;
  background:linear-gradient(135deg, #1a1a1a 0%, #131312 100%);
  border:1px solid #FF6A00; border-radius:8px;
  position:relative;
}
.list-card-panel.missing {
  flex-direction:row; align-items:center; gap:10px;
  background:#1a1410; border-color:#7a3a00;
}
.list-card-panel .lcp-head {
  display:flex; align-items:center; gap:10px; flex-wrap:wrap;
}
.list-card-panel .lcp-tag {
  background:#FF6A00; color:#fff;
  font-size:0.72em; font-weight:700;
  padding:3px 8px; border-radius:4px;
  letter-spacing:0.05em;
}
.list-card-panel .lcp-label {
  color:#fff; font-size:0.95em; font-weight:600;
  font-family:'Poppins', sans-serif, system-ui;
}
.list-card-panel .lcp-note {
  color:#888; font-size:0.7em; font-style:italic;
  margin-left:auto;
}
.list-card-panel .lcp-warn {
  color:#fbbf24; font-size:0.78em;
}
.list-card-panel .lcp-warn code {
  background:#262626; padding:1px 6px; border-radius:3px;
  font-size:0.95em;
}
.list-card-panel .lcp-video {
  width:100%; max-width:680px;
  aspect-ratio:16/9;
  border-radius:6px;
  background:#000;
  border:1px solid #2d333b;
}

/* ── Word-image control (per-shot inline UI) ──────────────────────────── */
.word-image-ctrl {
  display:flex; align-items:center; gap:8px;
  margin:6px 0 0; padding:4px 8px;
  font-size:0.78em; color:#aaa;
  border-top:1px solid #1f2937;
}
.word-image-ctrl .wic-toggle {
  cursor:pointer; user-select:none;
  display:inline-flex; align-items:center; gap:4px;
  padding:2px 6px; border-radius:4px;
  transition:background 0.15s;
}
.word-image-ctrl .wic-toggle:hover { background:#1f2937; }
.word-image-ctrl .wic-cb { margin:0; cursor:pointer; }
.word-image-ctrl .wic-icon { font-size:0.95em; }
.word-image-ctrl .wic-input {
  flex:0 1 200px;
  background:#0d1117; color:#fff;
  border:1px solid #2d333b; border-radius:4px;
  padding:3px 8px; font-size:0.85em;
  font-family:'Courier New', monospace;
  text-transform:uppercase; letter-spacing:0.05em;
}
.word-image-ctrl .wic-input:disabled { opacity:0.4; cursor:not-allowed; }
.word-image-ctrl .wic-input:not(:disabled):focus {
  outline:none; border-color:#FF6A00;
}
.word-image-ctrl .wic-go {
  background:#FF6A00; color:#fff; border:none; border-radius:4px;
  padding:3px 12px; font-size:0.8em; cursor:pointer;
  font-weight:600; transition:filter 0.15s;
}
.word-image-ctrl .wic-go:disabled { background:#3a3a3a; cursor:not-allowed; }
.word-image-ctrl .wic-go:not(:disabled):hover { filter:brightness(1.1); }
.word-image-ctrl .wic-status {
  font-size:0.72em; color:#10b981;
  font-style:italic;
}
.word-image-ctrl .wic-status.err { color:#ef4444; }
"""


# ═══════════════════════════════════════════════════════════════════════
#  JS — verdict handler, audio player, reject-all, lightbox, versions
# ═══════════════════════════════════════════════════════════════════════

