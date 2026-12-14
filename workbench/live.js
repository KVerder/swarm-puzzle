'use strict';
(() => {
  const panel = document.getElementById('live'), cv = document.getElementById('liveCanvas');
  const get = id => document.getElementById(id);
  let state, gameKey, cells = [], latest = 0, pulses = [], frame;

  // Tile the vase once per fracture. Shard identities keep their slots across polls and reloads.
  function tile(s) {
    let seed = 1;
    for (const ch of s.run + '/' + s.game) seed = (Math.imul(seed, 31) + ch.charCodeAt(0)) >>> 0;
    const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
    const rows = Math.max(2, Math.round(Math.sqrt(s.shards * 1.4)));
    const profile = t => .19 + .15 * Math.exp(-((t - .02) ** 2) / .002)
                            + .38 * Math.exp(-((t - .64) ** 2) / .09);
    const counts = Array(rows).fill(1);
    for (let k = rows; k < s.shards; k++) {
      let row = 0;
      for (let j = 1; j < rows; j++)
        if (profile((j+.5)/rows)/counts[j] > profile((row+.5)/rows)/counts[row]) row = j;
      counts[row]++;
    }
    const shapes = [];
    for (let j=0; j<rows; j++) {
      const n=counts[j], top=j/rows, bottom=(j+1)/rows;
      const cuts = () => Array.from({length:n+1}, (_,i) =>
        (i + (i===0 || i===n ? 0 : (rand()-.5)*.52))/n*2-1);
      const a=cuts(), b=cuts();
      for (let i=0; i<n; i++) {
        const vertex = (x,y) => [x*profile(y), y-.5];
        const poly=[vertex(a[i],top), vertex(a[i+1],top), vertex(b[i+1],bottom), vertex(b[i],bottom)];
        const cx=poly.reduce((v,p)=>v+p[0]/4,0), cy=(top+bottom)/2-.5;
        shapes.push({poly, distance:cx*cx+cy*cy});
      }
    }
    shapes.sort((a,b)=>a.distance-b.distance);
    const loose=Array.from({length:s.shards},(_,i)=>i).filter(i=>!s.anchors.includes(i));
    for (let i=loose.length-1; i>0; i--) {
      const j=Math.floor(rand()*(i+1)); [loose[i],loose[j]]=[loose[j],loose[i]];
    }
    const ids=[...s.anchors,...loose];
    return shapes.map((cell,i)=>({...cell,id:ids[i]}));
  }

  function draw(now=performance.now()) {
    cancelAnimationFrame(frame);
    if (!state || panel.hidden) return;
    const w=cv.clientWidth, h=cv.clientHeight, scale=Math.min(window.devicePixelRatio || 1,2);
    if (cv.width!==Math.round(w*scale) || cv.height!==Math.round(h*scale)) {
      cv.width=Math.round(w*scale); cv.height=Math.round(h*scale);
    }
    const ctx=cv.getContext('2d');
    ctx.setTransform(scale,0,0,scale,0,0); ctx.clearRect(0,0,w,h);
    const style=getComputedStyle(panel), color=k=>style.getPropertyValue('--'+k).trim();
    const cx=w/2, cy=h/2, rx=Math.min(w*.38,h*.85), ry=h*.37;
    const nodes=Array.from({length:state.agents},(_,i)=>{
      const angle=Math.PI*2*i/state.agents;
      return [cx+rx*Math.sin(angle),cy-ry*Math.cos(angle)];
    });
    function line(a,b,col,width) {
      ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.strokeStyle=col;ctx.lineWidth=width;ctx.stroke();
    }
    function dot(x,y,r,col) {
      ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=col;ctx.fill();
    }
    for (const [i,j] of state.edges) line(nodes[i],nodes[j],color('rule'),1.5);
    const placed=new Set(state.placed);
    for (const cell of cells) {
      const anchor=state.anchors.includes(cell.id);
      if (!anchor && !placed.has(cell.id)) continue;
      ctx.beginPath();
      cell.poly.forEach(([x,y],i)=>ctx[i?'lineTo':'moveTo'](cx+x*ry*.8,cy+y*ry*1.4));
      ctx.closePath();ctx.fillStyle=color(anchor?'field':'point');ctx.fill();
      ctx.strokeStyle=color('paper');ctx.lineWidth=1.2;ctx.stroke();
    }
    nodes.forEach(([x,y],i)=>{
      dot(x,y,5,color('field'));ctx.fillStyle=color('ink');ctx.font='13px Georgia';ctx.textAlign='center';
      ctx.fillText(String(i),cx+(x-cx)*1.12,cy+(y-cy)*1.13+4);
    });
    pulses=pulses.filter(p=>now-p.start<1100);
    for (const {e,start} of pulses) {
      const t=(now-start)/1100;
      if (t<0) continue;
      const from=nodes[e.actor];
      for (const j of e.to) {
        const to=nodes[j];
        dot(from[0]+(to[0]-from[0])*t,from[1]+(to[1]-from[1])*t,4,color('point'));
      }
      if (['snap','fit','check','join','accept_compare'].includes(e.kind)) {
        ctx.globalAlpha=Math.max(.1,1-t);
        line(from,e.kind==='accept_compare' && e.to.length ? nodes[e.to[0]] : [cx,cy],
             color(['snap','join'].includes(e.kind)?'point':'field'),3);
        ctx.globalAlpha=1;
      }
    }
    if (pulses.length) frame=requestAnimationFrame(draw);
  }
  function describe(e) {
    const name=({fit:'edge comparison',snap:'vase fit',join:'bench fit'})[e.kind] || e.kind.replaceAll('_',' ');
    const verdict=typeof e.result==='boolean' ? (e.result?' · confirmed':' · failed') :
                  typeof e.result==='number' ? ' · '+e.result.toFixed(3) : '';
    return e.at.toFixed(2)+' s · A'+e.actor+(e.to.length?' → '+e.to.map(i=>'A'+i).join(', '):'')+
      ' · '+name+(e.pair?' '+e.pair.join(' ↔ '):'')+verdict+(e.text?' · '+e.text:'');
  }
  async function poll() {
    try {
      const res=await fetch('/api/live',{cache:'no-store'});
      if(!res.ok) throw Error('Live feed unavailable');
      const s=await res.json();
      if (!s) {panel.hidden=true;state=null;return;}
      const key=s.run+'/'+s.game, changed=key!==gameKey;
      if (changed) {cells=tile(s);pulses=[];latest=0;gameKey=key;}
      state=s;panel.hidden=false;
      const now=performance.now(), fresh=s.events.filter(e=>e.id>latest);
      if (!changed) fresh.forEach((e,i)=>pulses.push({e,start:now+Math.min(i,8)*85}));
      if (fresh.length) latest=fresh.at(-1).id;
      const visible=s.anchors.length+s.placed.length;
      cv.dataset.segments=cells.length;cv.dataset.visible=visible;
      cv.setAttribute('aria-label',visible+' of '+s.shards+' vase segments visible, '+s.agents+' network nodes');
      get('liveGame').textContent='Game '+s.game+' / '+s.games+' · '+s.stage.replaceAll('_',' ');
      get('liveCount').textContent=visible+' / '+s.shards+' on vase · '+s.placed.length+' placed';
      get('liveClock').textContent=s.elapsed.toFixed(3)+' shared simulated seconds'+
        (s.simulated_limit?' / '+s.simulated_limit:'')+' · '+s.real_limit+' s real-time budget';
      if (changed || fresh.length) get('liveEvents').replaceChildren(...s.events.slice(-15).reverse().map(e=>{
        const li=document.createElement('li');li.textContent=describe(e);return li;
      }));
      draw();
    } catch (e) {if(state) get('liveGame').textContent='Connection interrupted · reconnecting';}
    finally {setTimeout(poll,1100);}
  }
  new ResizeObserver(()=>draw()).observe(cv);
  new MutationObserver(()=>draw()).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  poll();
})();
