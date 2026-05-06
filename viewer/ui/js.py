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
  if(img && shot.image) img.src=shot.image;
  const txt=document.getElementById('pvText');
  if(txt) txt.textContent=shot.text||'';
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

// ── Zoom on hover (mousewheel) ────────────────────────────
document.addEventListener('wheel',e=>{{
  const card=e.target.closest('.variant-card');
  if(!card) return;
  const img=card.querySelector('img');
  if(!img) return;
  e.preventDefault();
  let zoom=parseFloat(card.dataset.zoomLevel||'1.0');
  const step=0.05;
  zoom=e.deltaY<0?Math.min(zoom+step,3.0):Math.max(zoom-step,1.0);
  card.dataset.zoomLevel=zoom.toFixed(2);
  img.style.transform='scale('+zoom.toFixed(2)+')';
  const badge=card.querySelector('.zoom-badge');
  if(badge){{badge.textContent=zoom.toFixed(1)+'x';badge.style.display='block';}}
}},{{passive:false}});

// ── Zoom reset on mouseleave (revert to locked level) ─────
document.querySelectorAll('.variant-card').forEach(card=>{{
  card.addEventListener('mouseleave',()=>{{
    const locked=parseFloat(card.dataset.lockedZoom||'1.0');
    card.dataset.zoomLevel=locked.toFixed(2);
    const img=card.querySelector('img');
    if(img) img.style.transform=locked>1.0?'scale('+locked.toFixed(2)+')':'';
    const badge=card.querySelector('.zoom-badge');
    if(badge){{
      badge.style.display=locked>1.0?'block':'none';
      badge.textContent=locked.toFixed(1)+'x';
    }}
    if(locked>1.0) card.classList.add('has-locked-zoom');
    else card.classList.remove('has-locked-zoom');
  }});
}});

// ── Stop all audio/video when clicking play on another ──
const _activePlayers=new Set();
document.querySelectorAll('audio, video').forEach(el=>{{
  el.addEventListener('play',()=>{{
    _activePlayers.forEach(other=>{{ if(other!==el && !other.paused) other.pause(); }});
    _activePlayers.add(el);
  }});
  el.addEventListener('pause',()=>{{ _activePlayers.delete(el); }});
}});
"""


# ═══════════════════════════════════════════════════════════════════════
#  HTML fragment helpers
# ═══════════════════════════════════════════════════════════════════════


