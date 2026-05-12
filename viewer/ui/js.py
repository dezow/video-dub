"""JavaScript for the storyboard viewer (extracted 06/05).

The JS is template-substituted via .format() with project_id and script_name
placeholders, so the existing f-string-like {project_id} markers in the body
are preserved (they are .format() positional, not f-string).
"""

import re


def _js(project_id: str, script_name: str) -> str:
    """All JS for the unified viewer page."""
    # Extract tracking episode (base episode without version suffix)
    ep_match = re.match(r"(s\d+e\d+)", script_name)
    tracking_episode = ep_match.group(1) if ep_match else script_name

    return f"""
// ── Mode toggle (episode projects) ──────────────────────
const modes=['skeleton','preview_images','preview_videos'];
let modeIdx=0;
function setMode(m) {{
  modeIdx=modes.indexOf(m);
  document.querySelectorAll('.mode-btn').forEach((b,i)=>b.classList.toggle('active',i===modeIdx));
  document.querySelectorAll('[data-mode]').forEach(e=>{{
    e.style.display=e.dataset.mode===m?'block':'none';
    if(m==='preview_videos') e.querySelectorAll('video').forEach(v=>v.play());
    else e.querySelectorAll('video').forEach(v=>v.pause());
  }});
}}
// Middle-click cycles prompt display — ONLY for microlearning (shots without episode modes)
const isEpisodeProject=document.querySelector('[data-mode]')!==null;
const isMicrolearning=document.querySelector('.shot-panel[data-shot]')!==null&&!isEpisodeProject;
if(isMicrolearning) {{
  const promptModes=['text','all'];
  let promptModeIdx=0;
  function setPromptMode(mode) {{
    document.querySelectorAll('.shot-text').forEach(el=>el.style.display=(mode==='all'||mode==='text')?'':'none');
    document.querySelectorAll('.shot-prompt:not(.flux-prompt)').forEach(el=>el.style.display=(mode==='all')?'':'none');
    document.querySelectorAll('.flux-prompt').forEach(el=>el.style.display=(mode==='all')?'':'none');
    const ind=document.getElementById('prompt-mode-indicator');
    if(ind) ind.textContent=mode==='all'?'Complet':'Minimal';
  }}
  setPromptMode('text');
  document.addEventListener('mousedown',e=>{{
    if(e.button===1){{
      e.preventDefault();
      promptModeIdx=(promptModeIdx+1)%promptModes.length;
      setPromptMode(promptModes[promptModeIdx]);
    }}
  }});
  document.addEventListener('auxclick',e=>{{if(e.button===1)e.preventDefault();}});
}}
// Episode projects (bebe_animaux, fraise_vs_avocat): middle-click cycles modes
if(isEpisodeProject) {{
  document.addEventListener('mousedown',e=>{{
    if(e.button===1){{
      e.preventDefault();
      modeIdx=(modeIdx+1)%modes.length;
      setMode(modes[modeIdx]);
    }}
  }});
  document.addEventListener('auxclick',e=>{{if(e.button===1)e.preventDefault();}});
}}

// ── Version selector ────────────────────────────────────
function updateVerdictForVersion(container, variant, assetType, newVersion) {{
  const panel=container.closest('.shot-panel');
  if(!panel) return;
  const mapStr=panel.dataset.verdictMap;
  container.classList.remove('variant-approved','variant-passable','variant-rejected','variant-new');
  if(!mapStr) {{ if(container.querySelector('img,video')) container.classList.add('variant-new'); return; }}
  try {{
    const map=JSON.parse(mapStr.replace(/&quot;/g,'"'));
    const key=variant+'_'+assetType;
    const entry=map[key];
    if(entry && entry.version && entry.version===newVersion) {{
      const cls=entry.verdict==='approved'?'variant-approved':entry.verdict==='passable'?'variant-passable':entry.verdict==='rejected'?'variant-rejected':'';
      if(cls) container.classList.add(cls);
    }} else if(container.querySelector('img,video')) {{
      container.classList.add('variant-new');
    }}
  }} catch(e) {{}}
}}

document.addEventListener('click',e=>{{
  const btn=e.target.closest('.ver-btn');
  if(!btn) return;
  e.stopPropagation(); e.stopImmediatePropagation(); e.preventDefault();
  const container=btn.closest('.variant-card');
  if(!container) return;
  const variant=container.dataset.variant||'A';
  const newVersion=btn.textContent;
  if(btn.dataset.imgSrc) {{
    const img=container.querySelector('img');
    if(img) img.src='/'+btn.dataset.imgSrc;
    container.querySelectorAll('.img-ver-btn').forEach(b=>b.classList.remove('active'));
    btn.classList.add('active');
    updateVerdictForVersion(container, variant, 'image', newVersion);
    return;
  }}
  const video=container.querySelector('video');
  if(video) {{ video.src='/'+btn.dataset.src; video.play(); }}
  container.dataset.videoSrc=btn.dataset.src;
  container.querySelectorAll('.ver-btn:not(.img-ver-btn)').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
  updateVerdictForVersion(container, variant, 'video', newVersion);
}});

// ── Verdict buttons ─────────────────────────────────────
document.addEventListener('click',e=>{{
  const btn=e.target.closest('.variant-btn');
  if(!btn) return;
  e.stopPropagation(); e.stopImmediatePropagation(); e.preventDefault();
  const card=btn.closest('.variant-card,.cut-col');
  const panel=btn.closest('.shot-panel,.cut-seg');
  if(!card||!panel) return;
  const lineIdx=parseInt(card.dataset.line!==undefined?card.dataset.line:panel.dataset.line||panel.dataset.shot&&(parseInt(panel.dataset.shot)-1));
  const variant=card.dataset.variant||'A';
  // Detect asset type from context
  let assetType='image';
  const modeSection=card.closest('[data-mode]');
  if(modeSection && modeSection.dataset.mode==='preview_videos') assetType='video';
  if(card.dataset.assetType) assetType=card.dataset.assetType;
  if(card.classList.contains('cut-col') && card.dataset.asset==='video') assetType='video';

  const isA=btn.classList.contains('variant-btn-approve');
  const isP=btn.classList.contains('variant-btn-passable');
  const isR=btn.classList.contains('variant-btn-reject');
  let verdict=null;
  if(isA) verdict=card.classList.contains('variant-approved')?null:'approved';
  else if(isP) verdict=card.classList.contains('variant-passable')?null:'passable';
  else if(isR) verdict=card.classList.contains('variant-rejected')?null:'rejected';

  // Clear this card and maybe siblings
  const section=modeSection||card.closest('.cut-assets,.variants-row');
  if(section) {{
    section.querySelectorAll('.variant-card[data-variant="'+variant+'"],.cut-col[data-variant="'+variant+'"]').forEach(v=>{{
      v.classList.remove('variant-approved','variant-passable','variant-rejected','variant-new');
    }});
    if(verdict==='approved'||verdict==='passable') {{
      section.querySelectorAll('.variant-card,.cut-col').forEach(v=>{{
        if((v.dataset.variant||'')!==variant) v.classList.remove('variant-approved','variant-passable');
      }});
    }}
  }}
  if(verdict) {{
    const cls=verdict==='approved'?'variant-approved':verdict==='passable'?'variant-passable':'variant-rejected';
    card.classList.add(cls);
  }}

  // Detect active version
  let activeVerBtn, activeVersion='', activeFile='';
  if(assetType==='image') {{
    activeVerBtn=card.querySelector('.img-ver-btn.active');
    activeVersion=activeVerBtn?activeVerBtn.textContent:'';
    activeFile=activeVerBtn?activeVerBtn.dataset.imgSrc:'';
  }} else {{
    activeVerBtn=card.querySelector('.ver-btn.active:not(.img-ver-btn)');
    activeVersion=activeVerBtn?activeVerBtn.textContent:'';
    activeFile=activeVerBtn?activeVerBtn.dataset.src:'';
  }}

  // Persist (include zoom level if zoomed)
  const payload={{project:'{project_id}',episode:'{tracking_episode}',line:lineIdx,variant:variant,verdict:verdict,asset_type:assetType,version:activeVersion,version_file:activeFile}};
  const cardZoom=parseFloat(card.dataset.zoomLevel||'1.0');
  if(cardZoom>1.0) payload.zoom_level=cardZoom;
  if(verdict==='approved'||verdict==='passable') {{
    // Lock zoom on approval
    card.dataset.lockedZoom=card.dataset.zoomLevel||'1.0';
    if(cardZoom>1.0) {{ card.classList.add('has-locked-zoom'); const zb=card.querySelector('.zoom-badge'); if(zb){{zb.style.display='block';zb.textContent=cardZoom.toFixed(1)+'x';}} }}
  }}
  if(verdict==='rejected') {{
    const notes=prompt('Raison du rejet (optionnel):','');
    if(notes) {{ payload.notes=notes; const fix=prompt('Action corrective (optionnel):',''); if(fix) payload.fix_action=fix; }}
  }}
  fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(payload)}});
}});

// ── Reject-all button ───────────────────────────────────
document.addEventListener('click',e=>{{
  const rejectBtn=e.target.closest('.reject-all-btn');
  if(!rejectBtn) return;
  const panel=rejectBtn.closest('.shot-panel');
  if(!panel) return;
  const shotLine=parseInt(panel.dataset.shot)-1;
  panel.querySelectorAll('.variant-card').forEach(v=>{{
    v.classList.remove('variant-approved','variant-passable','variant-new');
    v.classList.add('variant-rejected');
    const variant=v.dataset.variant;
    fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
      body:JSON.stringify({{project:'{project_id}',episode:'{tracking_episode}',line:shotLine,variant:variant,verdict:'rejected',asset_type:'image'}})
    }});
  }});
}});

// ── Audio playback (click image = play per-shot audio) ──
let currentShotPlaying=-1;
const voicePlayer=document.getElementById('voicePlayer');
// Pre-build audio URL map from data attributes for reliability
const shotAudioMaps={{}};
document.querySelectorAll('.shot-panel[data-shot-audio]').forEach(p=>{{
  try {{ shotAudioMaps[p.dataset.shot]=JSON.parse(p.dataset.shotAudio); }} catch(e) {{}}
}});

document.addEventListener('click',e=>{{
  if(e.target.closest('.variant-btn,.ver-btn,.variant-toolbar,.reject-all-btn')) return;
  const img=e.target.closest('.variant-card img');
  if(!img) return;
  e.preventDefault();
  const panel=img.closest('.shot-panel');
  if(!panel) return;
  const shotId=panel.dataset.shot;

  // Toggle pause on same shot
  if(voicePlayer && !voicePlayer.paused && currentShotPlaying===shotId) {{ voicePlayer.pause(); return; }}
  if(voicePlayer && voicePlayer.paused && currentShotPlaying===shotId) {{ voicePlayer.play(); return; }}

  // Find audio URL for this shot
  const sel=document.querySelector('input[name=voice]:checked');
  const voiceName=sel?sel.dataset.voicename:'';
  let url='';
  // 1. Per-shot audio map
  const map=shotAudioMaps[shotId];
  if(map && voiceName && map[voiceName]) url=map[voiceName];
  // 2. Panel data-audio (episode projects)
  if(!url && panel.dataset.audio) url='/'+panel.dataset.audio;
  // 3. Global voice sample fallback
  if(!url && sel) url=sel.value;
  if(!url) return;

  // Play new shot
  if(!url.startsWith('/')) url='/'+url;
  voicePlayer.src=url;
  currentShotPlaying=shotId;
  voicePlayer.play();
  const np=document.getElementById('nowPlaying');
  if(np) np.textContent='Shot '+shotId+(voiceName?' · '+voiceName:'');
}});

// ── Play full audio (button in voice bar) ─────────────
function playFullAudio() {{
  const btn=document.getElementById('playFullBtn');
  if(!btn) return;
  const urls=JSON.parse(btn.dataset.fullUrls.replace(/&quot;/g,'"'));
  const sel=document.querySelector('input[name=voice]:checked');
  const voiceName=sel?sel.dataset.voicename:'';
  const url=urls[voiceName];
  if(!url) return;
  const vp=document.getElementById('voicePlayer');
  if(vp) {{
    vp.src=url;
    vp.play();
    const np=document.getElementById('nowPlaying');
    if(np) np.textContent='Full · '+voiceName;
    currentShotPlaying=-1;
  }}
}}

// ── Final video (assembled MP4) ────────────────────────
function playFinalVideo() {{
  const btn=document.getElementById('finalVideoBtn');
  if(!btn) return;
  const urls=JSON.parse(btn.dataset.finalUrls.replace(/&quot;/g,'"'));
  const sel=document.querySelector('input[name=voice]:checked');
  const voiceName=sel?sel.dataset.voicename:'';
  const url=urls[voiceName];
  if(!url) {{
    const avail=Object.keys(urls);
    alert('Aucun MP4 final pour '+voiceName+'.\\nVoix disponibles : '+(avail.length?avail.join(', '):'(aucune)'));
    return;
  }}
  // Pause audio player to avoid double playback
  const vp=document.getElementById('voicePlayer');
  if(vp) {{ vp.pause(); }}
  const ov=document.getElementById('finalVideoOverlay');
  const vid=document.getElementById('finalVideoEl');
  const lbl=document.getElementById('fvLabel');
  if(lbl) lbl.innerHTML='Final video · <b>'+voiceName+'</b>';
  if(vid) {{ vid.src=url; vid.play().catch(()=>{{}}); }}
  if(ov) ov.classList.add('active');
}}

function closeFinalVideo() {{
  const ov=document.getElementById('finalVideoOverlay');
  const vid=document.getElementById('finalVideoEl');
  if(vid) {{ vid.pause(); vid.removeAttribute('src'); vid.load(); }}
  if(ov) ov.classList.remove('active');
}}

// ── Preview mode (synchronized audio + images) ──────────
let pvData=null, pvIdx=0, pvActive=false;

function fmtTime(s) {{
  const m=Math.floor(s/60), sec=Math.floor(s%60);
  return m+':'+(sec<10?'0':'')+sec;
}}

async function startPreview() {{
  const sel=document.querySelector('input[name=voice]:checked');
  const voiceName=sel?sel.dataset.voicename:'deep600';
  const project='{project_id}';
  const episode='{script_name}';
  const resp=await fetch(`/api/timings?project=${{project}}&episode=${{episode}}&voice=${{voiceName}}`);
  if(!resp.ok) {{ alert('No timings for '+voiceName); return; }}
  pvData=await resp.json();
  if(!pvData.shots||!pvData.shots.length) {{ alert('No shots in timings'); return; }}

  pvIdx=0; pvActive=true;

  // Preload ALL images into browser cache before starting
  const preloadPromises=pvData.shots.map(s=>new Promise(resolve=>{{
    if(!s.image) {{ resolve(); return; }}
    const img=new Image();
    img.onload=resolve;
    img.onerror=resolve;
    img.src=s.image;
  }}));

  const ov=document.getElementById('previewOverlay');
  ov.classList.add('active');
  const pvText=document.getElementById('pvText');
  if(pvText) pvText.textContent='Loading images...';

  // Wait for all images to be cached, then start playback
  Promise.all(preloadPromises).then(()=>{{
    updatePreviewShot(0);
    const vp=document.getElementById('voicePlayer');
    const btn=document.getElementById('playFullBtn');
    const urls=JSON.parse(btn.dataset.fullUrls.replace(/&quot;/g,'"'));
    const url=urls[voiceName];
    if(url) {{
      vp.preload='auto';
      vp.src=url;
      vp.play();
    }}
  }});
}}

function updatePreviewShot(idx) {{
  if(!pvData||idx<0||idx>=pvData.shots.length) return;
  pvIdx=idx;
  const shot=pvData.shots[idx];
  const img=document.getElementById('pvImage');
  const vid=document.getElementById('pvVideo');
  // Preview asset priority : list_card_mp4 → scene_mp4 → static image
  // The audio (full_voice) remains the master clock; the video element is
  // played in sync (muted) and looped so its duration doesn't constrain.
  const useVideo = !!(shot.list_card_mp4 || shot.scene_mp4);
  if(useVideo && vid) {{
    const src = shot.list_card_mp4 || shot.scene_mp4;
    if(vid.src !== location.origin + src && vid.getAttribute('src') !== src) {{
      vid.src = src;
    }}
    vid.muted = true; vid.loop = true; vid.style.display = 'block';
    vid.play().catch(()=>{{}});
    if(img) img.style.display = 'none';
  }} else {{
    if(vid) {{ vid.pause(); vid.style.display = 'none'; vid.removeAttribute('src'); vid.load(); }}
    if(img) {{
      img.style.display = 'block';
      if(shot.image) img.src = shot.image;
    }}
  }}
  const txt=document.getElementById('pvText');
  if(txt) {{
    txt.textContent = shot.list_card_label || shot.text || '';
  }}
  const ctr=document.getElementById('pvCounter');
  // Show verdict + channel in counter
  const v=shot.verdict||'';
  const ch=shot.channel||'';
  const vColors={{approved:'#4ade80',passable:'#fbbf24',rejected:'#ef4444'}};
  const vIcon={{approved:'Approved',passable:'Passable',rejected:'Rejected'}};
  let label=`Shot ${{shot.id}} / ${{pvData.shots.length}}`;
  if(ch) label+=` [${{ch}}]`;
  if(ctr) {{
    ctr.textContent=label;
    ctr.style.color=vColors[v]||'#aaa';
  }}
  // Update verdict display
  const vd=document.getElementById('pvVerdictDisplay');
  if(vd) {{
    vd.textContent=vIcon[v]||'No verdict';
    vd.style.color=vColors[v]||'#666';
  }}
  // Border color on image based on verdict
  if(img) {{
    img.style.border=v?`3px solid ${{vColors[v]}}`:'3px solid transparent';
  }}
}}

function closePreview() {{
  pvActive=false;
  const ov=document.getElementById('previewOverlay');
  ov.classList.remove('active');
  const vp=document.getElementById('voicePlayer');
  if(vp) {{ vp.pause(); vp.preload='none'; }}
}}

function pvVerdict(verdict) {{
  if(!pvActive||!pvData||!pvData.shots[pvIdx]) return;
  const shot=pvData.shots[pvIdx];
  const lineIdx=shot.id-1;
  // Determine channel from image path
  const imgPath=shot.image||'';
  let variant='F';
  const chMatch=imgPath.match(/_flux_([A-F])/);
  if(chMatch) variant=chMatch[1];

  fetch('/api/verdict',{{
    method:'POST',
    headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{
      project:'{project_id}',
      episode:'{script_name}',
      line:lineIdx,
      variant:variant,
      verdict:verdict,
      asset_type:'image'
    }})
  }});

  // Update local data so display reflects immediately
  shot.verdict=verdict;
  updatePreviewShot(pvIdx);
}}

// timeupdate → find current shot
(function() {{
  const vp=document.getElementById('voicePlayer');
  if(!vp) return;
  vp.addEventListener('timeupdate',()=>{{
    if(!pvActive||!pvData) return;
    const t=vp.currentTime;
    // Binary search for current shot
    let lo=0, hi=pvData.shots.length-1, best=0;
    while(lo<=hi) {{
      const mid=(lo+hi)>>1;
      if(pvData.shots[mid].start<=t) {{ best=mid; lo=mid+1; }}
      else hi=mid-1;
    }}
    if(best!==pvIdx) updatePreviewShot(best);
    // Update progress bar
    const dur=pvData.total_duration||1;
    const pct=(t/dur)*100;
    const bar=document.getElementById('pvProgress');
    if(bar) bar.style.width=pct+'%';
    const timeEl=document.getElementById('pvTime');
    if(timeEl) timeEl.textContent=fmtTime(t)+' / '+fmtTime(dur);
  }});
  vp.addEventListener('ended',()=>{{ if(pvActive) closePreview(); }});
  vp.addEventListener('waiting',()=>{{
    if(pvActive) {{ const t=document.getElementById('pvText'); if(t) t.textContent='Buffering...'; }}
  }});
  vp.addEventListener('playing',()=>{{
    if(pvActive&&pvData&&pvData.shots[pvIdx]) {{
      const t=document.getElementById('pvText'); if(t) t.textContent=pvData.shots[pvIdx].text||'';
    }}
  }});
}})();

// Timeline click → seek
document.addEventListener('click',e=>{{
  const tl=e.target.closest('.pv-timeline');
  if(!tl||!pvActive||!pvData) return;
  const rect=tl.getBoundingClientRect();
  const pct=(e.clientX-rect.left)/rect.width;
  const vp=document.getElementById('voicePlayer');
  if(vp) vp.currentTime=pct*(pvData.total_duration||vp.duration||1);
}});

// Keyboard: Escape closes overlays, left/right to skip shots in preview
document.addEventListener('keydown',e=>{{
  if(e.key==='Escape') {{
    const fv=document.getElementById('finalVideoOverlay');
    if(fv && fv.classList.contains('active')) {{ closeFinalVideo(); return; }}
  }}
  if(!pvActive) return;
  if(e.key==='Escape') closePreview();
  else if(e.key==='ArrowRight'&&pvIdx<pvData.shots.length-1) {{
    const vp=document.getElementById('voicePlayer');
    if(vp) vp.currentTime=pvData.shots[pvIdx+1].start;
  }} else if(e.key==='ArrowLeft'&&pvIdx>0) {{
    const vp=document.getElementById('voicePlayer');
    if(vp) vp.currentTime=pvData.shots[pvIdx-1].start;
  }} else if(e.key===' ') {{
    e.preventDefault();
    const vp=document.getElementById('voicePlayer');
    if(vp) {{ if(vp.paused) vp.play(); else vp.pause(); }}
  }} else if(e.key==='a'||e.key==='A') {{ pvVerdict('approved'); }}
  else if(e.key==='p'||e.key==='P') {{ pvVerdict('passable'); }}
  else if(e.key==='r'||e.key==='R') {{ pvVerdict('rejected'); }}
}});

// ── Lightbox (double-click) ─────────────────────────────
document.addEventListener('dblclick',e=>{{
  const img=e.target.closest('.variant-card img');
  if(img) {{
    const lb=document.getElementById('lightbox');
    const lbImg=document.getElementById('lightboxImg');
    if(lb&&lbImg) {{ lbImg.src=img.src; lb.style.display='flex'; }}
  }}
}});
const lb=document.getElementById('lightbox');
if(lb) lb.addEventListener('click',e=>{{if(e.target===lb)lb.style.display='none';}});
const lbClose=document.querySelector('.lightbox-close');
if(lbClose) lbClose.addEventListener('click',()=>{{if(lb)lb.style.display='none';}});

// ── Right-click = play video in lightbox ────────────────
document.addEventListener('contextmenu',e=>{{
  const card=e.target.closest('.variant-card');
  if(card) {{
    const src=card.dataset.videoSrc;
    if(!src) return;
    e.preventDefault();
    const lb=document.getElementById('lightbox');
    const lbImg=document.getElementById('lightboxImg');
    if(lb) {{
      // Replace lightbox img with video temporarily
      lb.innerHTML='<video id="lightboxVid" controls autoplay style="max-width:90vw;max-height:80vh;border-radius:10px;" src="/'+src+'"></video><div class="lightbox-close">X</div>';
      lb.style.display='flex';
      lb.querySelector('.lightbox-close').addEventListener('click',()=>{{lb.style.display='none';lb.innerHTML='<img id="lightboxImg"><div class="lightbox-close">X</div>';}});
      lb.addEventListener('click',function handler(ev){{if(ev.target===lb){{lb.style.display='none';lb.innerHTML='<img id="lightboxImg"><div class="lightbox-close">X</div>';lb.removeEventListener('click',handler);}}}});
    }}
  }}
}});

// ── Apply initial verdicts from data attributes ─────────
document.querySelectorAll('.variant-card[data-initial-verdict]').forEach(c=>{{
  const v=c.dataset.initialVerdict;
  if(v==='approved') c.classList.add('variant-approved');
  else if(v==='passable') c.classList.add('variant-passable');
  else if(v==='rejected') c.classList.add('variant-rejected');
  else if(c.querySelector('img,video')) c.classList.add('variant-new');
}});
document.querySelectorAll('.variant-card:not([data-initial-verdict])').forEach(c=>{{
  if(c.querySelector('img,video')) c.classList.add('variant-new');
}});
// Cut segment initial verdicts
document.querySelectorAll('.cut-col[data-initial-verdict]').forEach(c=>{{
  const v=c.dataset.initialVerdict;
  if(v) c.classList.add('variant-'+v);
  else if(c.querySelector('audio,video')) c.classList.add('variant-new');
}});
document.querySelectorAll('.cut-col:not([data-initial-verdict])').forEach(c=>{{
  if(c.querySelector('audio,video')) c.classList.add('variant-new');
}});

// Mousewheel zoom on variant cards REMOVED 2026-05-10 (user found it
// unergonomic). Image variants now use plain hover/click — see lightbox
// for full-size view.

// ── Stock channels G/H/I : mousewheel cycles candidates ────────────────
// Each `.variant-card.stock-channel` carries data-stock-candidates (JSON
// array of {{id, lp, sc, src}}) + data-stock-rank (current 0-based index).
// Wheel-up : rank-- (better score) / Wheel-down : rank++ (worse score).
// Click swaps the global preview pane via the existing click handler
// (uses data-asset-id of the inner <img>).
(function() {{
  function _swapStockTo(card, newRank) {{
    let cands;
    try {{ cands = JSON.parse(card.dataset.stockCandidates || '[]'); }}
    catch (e) {{ return; }}
    if (!cands.length) return;
    const max = cands.length - 1;
    const rank = Math.max(0, Math.min(max, newRank));
    card.dataset.stockRank = String(rank);
    const c = cands[rank];
    const img = card.querySelector('img.stock-img');
    if (!img) return;
    // Prefer thumb (pre-rasterized 224×224 PNG) for speed ; fallback to raw asset path
    img.src = '/workspace/.cache/stock_thumbs/' + c.id + '.png';
    img.dataset.relPath = c.lp || '';
    img.dataset.assetId = String(c.id);
    img.dataset.source = c.src || '';
    img.setAttribute('onerror', "this.onerror=null;this.src='/' + this.dataset.relPath;");
    // Update badges
    const rankBadge = card.querySelector('.stock-rank-badge');
    const scoreBadge = card.querySelector('.stock-score-badge');
    const srcLabel = card.querySelector('.stock-source-label');
    if (rankBadge) rankBadge.textContent = (rank + 1) + '/' + cands.length;
    if (scoreBadge) scoreBadge.textContent = (c.sc || 0).toFixed(2);
    if (srcLabel) srcLabel.textContent = c.src || '?';
    // Toggle the "approved" green border when the displayed rank matches
    // (or no longer matches) the user-selected path stored on the card.
    // Without this, scrolling past the chosen image would keep painting
    // green on something the user didn't pick.
    const selPath = card.dataset.stockSelectedPath || '';
    if (selPath && (c.lp || '') === selPath) {{
      card.classList.add('variant-approved');
    }} else {{
      card.classList.remove('variant-approved');
    }}
  }}
  document.addEventListener('wheel', function(ev) {{
    const card = ev.target.closest && ev.target.closest('.variant-card.stock-channel');
    if (!card) return;
    if (card.classList.contains('stock-empty')) return;
    ev.preventDefault();
    const cur = parseInt(card.dataset.stockRank || '0', 10);
    _swapStockTo(card, cur + (ev.deltaY > 0 ? 1 : -1));
  }}, {{passive: false}});
  // Click on stock-channel image = save selection to tracking.json
  document.addEventListener('click', function(ev) {{
    const img = ev.target;
    if (!img || !img.classList || !img.classList.contains('stock-img')) return;
    const card = img.closest('.variant-card.stock-channel');
    if (!card) return;
    const channel = card.dataset.variant;  // G | H | I
    const assetId = parseInt(img.dataset.assetId, 10);
    if (!channel || !assetId) return;
    const shotPanel = card.closest('.shot-panel');
    if (!shotPanel) return;
    const shotId = parseInt(shotPanel.dataset.shot, 10);
    if (!shotId) return;
    fetch('/api/stock_select', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{
        project: '{project_id}', episode: '{script_name}',
        shot: shotId, channel: channel, asset_id: assetId,
      }}),
    }})
    .then(r => r.json())
    .then(j => {{
      if (j.ok) {{
        // Only ONE channel can be the active stock selection per shot
        // (tracking.selected_image is single-valued). Clear sibling
        // G/H/I cards in this shot panel before marking the new one.
        const siblings = shotPanel.querySelectorAll('.variant-card.stock-channel');
        siblings.forEach(s => {{
          s.classList.remove('variant-approved','variant-passable','variant-rejected');
          s.dataset.stockSelectedPath = '';
        }});
        card.classList.add('variant-approved');
        card.dataset.stockSelectedPath = img.dataset.relPath || '';
        if (typeof showToast === 'function') showToast('✓ ' + channel + ' · ' + (j.source || '') + ' · ' + (j.slug || ''));
      }} else {{
        if (typeof showToast === 'function') showToast('✗ ' + (j.error || 'erreur'), '#f55');
      }}
    }})
    .catch(() => {{
      if (typeof showToast === 'function') showToast('✗ network', '#f55');
    }});
  }});
}})();

// ── Stop other audible media when clicking play on a new one ──
// IMPORTANT : MUTED media (the preview video stage, gallery hover-tiles)
// never displace the active audio — they're decorative and synchronised
// with the audio, NOT competing with it. Without this guard, vid.play()
// in the preview transitions would pause the audio (was the "shot 1 then
// freeze" bug).
const _activePlayers=new Set();
document.querySelectorAll('audio, video').forEach(el=>{{
  el.addEventListener('play',()=>{{
    if (el.muted) return;  // muted = decorative, no audio conflict
    _activePlayers.forEach(other=>{{
      if (other === el || other.muted) return;
      if (!other.paused) other.pause();
    }});
    _activePlayers.add(el);
  }});
  el.addEventListener('pause',()=>{{ _activePlayers.delete(el); }});
}});

// ── In-page PREVIEW section (voice player on left, video stage on right) ──
// Audio is the master clock. The video stage swaps src on shot transitions.
// Sync model : we listen to the audio's `timeupdate` event (fires ~4×/sec
// during playback) instead of requestAnimationFrame — more robust against
// browser frame skips and doesn't depend on a "poPvActive" flag that can
// drift out of sync with the audio's actual paused state.
let poPvData = null;
let poPvIdx = -1;
let poPvLoaded = false;

async function poEnsureData() {{
  if (poPvData) return poPvData;
  const audio = document.getElementById('poVoiceAudio');
  if (!audio) return null;
  const project = audio.dataset.project, episode = audio.dataset.episode;
  const voice = audio.dataset.voice;
  const status = document.getElementById('poPreviewStatus');
  if (status) status.querySelector('.po-preview-shot-text').textContent = 'chargement timings…';
  try {{
    const r = await fetch(`/api/timings?project=${{project}}&episode=${{episode}}&voice=${{voice}}`);
    poPvData = await r.json();
    if (status) status.querySelector('.po-preview-shot-text').textContent = '';
  }} catch (e) {{
    if (status) status.querySelector('.po-preview-shot-text').textContent = 'erreur timings: ' + e.message;
    return null;
  }}
  // Bind sync listener exactly once
  if (!poPvLoaded) {{
    audio.addEventListener('timeupdate', poPvSync);
    audio.addEventListener('seeked', poPvSync);
    audio.addEventListener('ended', () => {{
      const vid = document.getElementById('poPreviewVideo');
      if (vid) vid.pause();
    }});
    poPvLoaded = true;
  }}
  return poPvData;
}}

async function poStartPreview() {{
  const audio = document.getElementById('poVoiceAudio');
  if (!audio) return;
  const data = await poEnsureData();
  if (!data) return;
  // Cancel any segment-play state — otherwise the _segWatch would pause
  // the audio at the previous segment's end during the preview.
  if (typeof _segReset === 'function') _segReset();
  audio.currentTime = 0;
  poPvIdx = -1;             // force re-render of shot 0
  poPvSync();               // render before play to avoid initial flash
  audio.play().catch(e => console.warn('audio play err', e));
}}

function poStopPreview() {{
  const audio = document.getElementById('poVoiceAudio');
  if (audio) audio.pause();
  const vid = document.getElementById('poPreviewVideo');
  if (vid) vid.pause();
  if (typeof _segReset === 'function') _segReset();
}}

async function poNextShot() {{
  await poEnsureData();
  if (!poPvData) return;
  const target = Math.min(poPvIdx + 1, poPvData.shots.length - 1);
  if (target === poPvIdx) return;
  const audio = document.getElementById('poVoiceAudio');
  if (audio) audio.currentTime = poPvData.shots[target].start + 0.01;
  // poPvSync runs via timeupdate/seeked listener
}}

async function poPrevShot() {{
  await poEnsureData();
  if (!poPvData) return;
  const target = Math.max(poPvIdx - 1, 0);
  if (target === poPvIdx) return;
  const audio = document.getElementById('poVoiceAudio');
  if (audio) audio.currentTime = poPvData.shots[target].start + 0.01;
}}

function poPvSync() {{
  if (!poPvData) return;
  const audio = document.getElementById('poVoiceAudio');
  if (!audio) return;
  const t = audio.currentTime;
  // Binary search for the shot whose start <= t < next.start
  let lo = 0, hi = poPvData.shots.length - 1, best = 0;
  while (lo <= hi) {{
    const mid = (lo + hi) >> 1;
    if (poPvData.shots[mid].start <= t) {{ best = mid; lo = mid + 1; }}
    else {{ hi = mid - 1; }}
  }}
  if (best !== poPvIdx) {{
    poPvIdx = best;
    poRenderShot(best);
  }}
}}

function poRenderShot(idx) {{
  if (!poPvData) return;
  const shot = poPvData.shots[idx];
  if (!shot) return;
  const vid = document.getElementById('poPreviewVideo');
  const img = document.getElementById('poPreviewImage');
  const tag = document.getElementById('poPreviewAssetTag');
  const status = document.getElementById('poPreviewStatus');
  const dur = shot.end - shot.start;
  const src = shot.list_card_mp4 || shot.scene_mp4 || '';

  if (src && vid) {{
    // Order matters : setup attributes BEFORE src change so the new video
    // inherits muted/loop on its first play attempt. Browsers reset some
    // playback state when src changes.
    vid.muted = true;
    vid.loop = !!shot.list_card_mp4 || dur < 2.0;
    vid.style.display = 'block';
    if (img) img.style.display = 'none';
    const currentSrc = vid.getAttribute('src') || '';
    if (currentSrc !== src) {{
      vid.src = src;
    }}
    // Always attempt play. The browser queues the play() Promise until the
    // resource is loaded enough — no need for `loadedmetadata` listener
    // (which can fail to fire if the video errors). play() returns a
    // Promise that we catch to log any rejection.
    const p = vid.play();
    if (p && p.catch) p.catch(e => {{
      console.warn('[preview] vid play error shot', idx, e && e.name, e && e.message);
    }});
    if (tag) tag.textContent = (shot.list_card_mp4 ? '🃏 ' : '🎬 ') + src.split('/').pop();
  }} else {{
    if (vid) {{ vid.pause(); vid.style.display = 'none'; vid.removeAttribute('src'); }}
    if (img) {{
      img.style.display = 'block';
      if (shot.image) img.src = shot.image;
    }}
    if (tag) tag.textContent = '🖼️ ' + (shot.image || '').split('/').pop();
  }}
  if (status) {{
    status.querySelector('.po-preview-shot-id').textContent =
      `Shot ${{shot.id}}/${{poPvData.shots.length}} · ${{shot.start.toFixed(2)}}s → ${{shot.end.toFixed(2)}}s (${{dur.toFixed(2)}}s)`;
    status.querySelector('.po-preview-shot-text').textContent =
      shot.list_card_label || shot.text || '';
  }}
}}

// ── Thumbnail candidate toggle (per-shot checkbox in storyboard) ──
async function thumbCandToggle(cb) {{
  const ctrl = cb.closest('.thumb-cand-ctrl');
  const project = ctrl.dataset.project;
  const episode = ctrl.dataset.episode;
  const shot = parseInt(ctrl.dataset.shot, 10);
  const wantOn = cb.checked;
  cb.disabled = true;
  try {{
    const r = await fetch('/api/thumbnail_candidate_toggle', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{
        project, episode, shot, action: wantOn ? 'add' : 'remove',
      }}),
    }});
    if (!r.ok) throw new Error(await r.text());
    const data = await r.json();
    cb.checked = data.is_candidate;
    ctrl.classList.toggle('tc-cand-active', data.is_candidate);
  }} catch (e) {{
    console.warn('thumb-cand toggle err', e);
    cb.checked = !wantOn;  // revert
    alert('Erreur : ' + e.message);
  }} finally {{
    cb.disabled = false;
  }}
}}

// ── Lazy scene/list-card gallery tiles (poster img → video on hover) ──
function poTileHover(tile) {{
  const url = tile.dataset.mp4;
  if (!url) return;
  let vid = tile.querySelector('video');
  if (!vid) {{
    vid = document.createElement('video');
    vid.src = url;
    vid.muted = true; vid.loop = true; vid.playsInline = true;
    vid.preload = 'auto';
    tile.appendChild(vid);
  }}
  vid.play().catch(() => {{}});
}}
function poTileLeave(tile) {{
  const vid = tile.querySelector('video');
  if (vid) vid.pause();
}}

// ── Per-shot segment audio (microlearning) ──
// Plays only [start, end] of full_voice_X.wav using a SHARED audio element
// (`#poVoiceAudio` in the PREVIEW section).
//
// State is centralised in `_segActiveBtn` + `_segEnd`. We bind the
// timeupdate listener ONCE (`_segWatchBound`) and the listener checks the
// global `_segEnd` — this way starting the full preview can simply clear
// `_segEnd = null` and the segment-watch becomes a no-op (no listener
// leak, no audio.pause() at the segment boundary).
let _segActiveBtn = null;
let _segEnd = null;
let _segWatchBound = false;

function _segWatch() {{
  if (_segEnd === null) return;  // not playing a segment → idle
  const audio = document.getElementById('poVoiceAudio');
  if (!audio || audio.paused) return;
  if (audio.currentTime >= _segEnd) {{
    audio.pause();
    if (_segActiveBtn) {{
      _segActiveBtn.classList.remove('playing'); _segActiveBtn.textContent = '▶';
    }}
    _segActiveBtn = null;
    _segEnd = null;
  }}
}}

function _segReset() {{
  if (_segActiveBtn) {{
    _segActiveBtn.classList.remove('playing'); _segActiveBtn.textContent = '▶';
  }}
  _segActiveBtn = null;
  _segEnd = null;
}}

function playShotSegment(btn) {{
  const audio = document.getElementById('poVoiceAudio');
  if (!audio) {{ console.warn('No shared #poVoiceAudio (PREVIEW section missing)'); return; }}
  const ctrl = btn.closest('.shot-audio-seg');
  const start = parseFloat(ctrl.dataset.start) || 0;
  const end = parseFloat(ctrl.dataset.end) || 0;

  // Toggle pause if user clicks the same playing button
  if (_segActiveBtn === btn && !audio.paused) {{
    audio.pause();
    _segReset();
    return;
  }}
  // Reset previous button state, then take ownership
  if (_segActiveBtn && _segActiveBtn !== btn) _segReset();

  audio.currentTime = start;
  _segEnd = end;
  _segActiveBtn = btn;
  btn.classList.add('playing'); btn.textContent = '⏸';

  if (!_segWatchBound) {{
    audio.addEventListener('timeupdate', _segWatch);
    _segWatchBound = true;
  }}
  audio.play().catch(e => {{
    _segReset();
    console.warn('seg play error', e);
  }});
}}

// ── Word-image generator (per-shot inline UI) ──
function toggleWordImage(cb) {{
  const ctrl = cb.closest('.word-image-ctrl');
  const inp = ctrl.querySelector('.wic-input');
  const go  = ctrl.querySelector('.wic-go');
  inp.disabled = !cb.checked;
  go.disabled  = !cb.checked || !inp.value.trim();
  if (cb.checked) inp.focus();
  inp.oninput = () => {{ go.disabled = !inp.value.trim(); }};
}}
async function generateWordImage(btn) {{
  const ctrl = btn.closest('.word-image-ctrl');
  const inp = ctrl.querySelector('.wic-input');
  const status = ctrl.querySelector('.wic-status');
  const word = inp.value.trim();
  if (!word) return;
  btn.disabled = true; status.textContent = '...'; status.classList.remove('err');
  try {{
    const r = await fetch('/api/word_image_generate', {{
      method: 'POST', headers: {{'Content-Type':'application/json'}},
      body: JSON.stringify({{
        project: inp.dataset.project,
        episode: inp.dataset.episode,
        shot: parseInt(inp.dataset.shot, 10),
        word: word,
      }}),
    }});
    if (!r.ok) throw new Error(await r.text());
    const data = await r.json();
    status.textContent = '✓ ' + data.url.split('/').pop();
    // Reload after a short delay so AssetDiscovery picks up the new file
    setTimeout(() => location.reload(), 600);
  }} catch (e) {{
    status.classList.add('err');
    status.textContent = 'erreur: ' + e.message;
    btn.disabled = false;
  }}
}}
"""


# ═══════════════════════════════════════════════════════════════════════
#  HTML fragment helpers
# ═══════════════════════════════════════════════════════════════════════


