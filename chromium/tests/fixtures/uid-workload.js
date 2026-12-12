// Only evaluated on the loopback page after both site PIDs have been verified.
async mode => {
  const child = document.querySelector('iframe');
  child.style.cssText = 'position:fixed;right:0;bottom:0;width:2px;height:2px;border:0';
  document.body.style.cssText = 'margin:0;font:16px sans-serif;background:#eef0f3';
  const content = document.createElement('main');
  document.body.prepend(content);
  const frames = [];
  let score = 0;
  let paint;
  if (mode === 'scroll') {
    content.style.cssText = 'display:grid;grid-template-columns:repeat(3,1fr);gap:8px';
    for (let i = 0; i < 180; i++) {
      const article = document.createElement('article');
      article.style.cssText = 'background:white;padding:12px;height:110px;box-shadow:0 2px 5px #0002';
      article.textContent = 'Report ' + i;
      const chart = document.createElement('canvas');
      chart.width = 180;
      chart.height = 70;
      chart.style.display = 'block';
      const ctx = chart.getContext('2d');
      ctx.fillStyle = i % 2 ? '#137858' : '#345db6';
      for (let x = 0; x < 18; x++) ctx.fillRect(x * 10, 70, 8, -(i + x * 7) % 65);
      article.append(chart);
      content.append(article);
    }
    paint = ms => {
      scrollTo(0, Math.floor(ms * 0.9));
      score = Math.max(score, scrollY);
    };
  } else {
    const canvas = document.createElement('canvas');
    const w = canvas.width = innerWidth;
    const h = canvas.height = innerHeight;
    content.append(canvas);
    const ctx = canvas.getContext('2d');
    let player = w/2, target = player, wave = -1;
    const lane = i => 24 + ((i*347 + 31) % (w - 48));
    const steer = x => { target = x; };
    canvas.onpointerdown = e => steer(e.offsetX);
    // Deterministic autoplay follows the same steering and collision rules.
    paint = ms => {
      const next = Math.floor(ms / 640);
      if (next !== wave) {
        if (wave >= 0 && Math.abs(player - lane(wave)) < 24) score++;
        wave = next;
      }
      steer(lane(wave));
      player += (target-player)*0.28;
      ctx.fillStyle = '#162432';
      ctx.fillRect(0,0,w,h);
      for (let i=0; i<96; i++) {
        ctx.fillStyle = i%3 ? '#b4cbe0' : '#f7bd44';
        ctx.fillRect((i*203)%w,(ms*0.15+i*73)%h,3,3);
      }
      ctx.fillStyle = '#43c89c';
      ctx.fillRect(player-22,h-17,44,12);
      ctx.fillStyle = '#ffe400';
      ctx.beginPath();
      ctx.arc(lane(wave), 8+(h-30)*(ms%640)/640, 8, 0, Math.PI*2);
      ctx.fill();
      ctx.fillText(String(score),10,20);
    };
  }
  await new Promise(resolve => {
    let start, last;
    function animate(now) {
      start ??= now;
      const elapsed = now-start;
      paint(elapsed);
      if (elapsed>=1000 && last!==undefined) frames.push(now-last);
      last = now;
      if (elapsed<6000) requestAnimationFrame(animate);
      else resolve();
    }
    requestAnimationFrame(animate);
  });
  content.remove();
  scrollTo(0,0);
  const fps = frames.length*1000 / frames.reduce((a,b)=>a+b,0);
  frames.sort((a,b)=>a-b);
  return {fps,p95:frames[Math.ceil(frames.length*.95)-1],score,frames:frames.length,
          visible:document.visibilityState,width:innerWidth,height:innerHeight};
}
