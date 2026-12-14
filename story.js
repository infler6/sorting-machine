// Set both values when the Windows build is available.
const RELEASE = { live: false, url: "" };
const PAGE_MS = 15000;
const FLIGHT_MS = 1190;
const MAX_FPS = 120;

// Quantize elapsed time, not the delay since the last accepted callback.
// The small allowance absorbs the browser's timestamp rounding at 120 Hz.
function frameSlot(elapsed) {
  return Math.floor((elapsed + 0.2) * MAX_FPS / 1000);
}

(() => {
  const root = document.documentElement;
  const sections = [...document.querySelectorAll("main section")];
  const pages = sections.map(section => section.querySelector(".copy"));
  const chapters = document.querySelector(".chapters");
  const indicator = chapters.querySelector("i");
  const links = [...chapters.querySelectorAll("a")];
  const primary = document.querySelector(".primary");
  const menu = document.querySelector(".menu");
  const scroll = document.querySelector(".scroll");
  const tour = document.querySelector(".tour");
  const time = tour.querySelector("time");
  const number = document.querySelector(".number");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const scene = createStudio();
  const sound = createSoundscape(document.querySelector(".sound"));
  const motion = document.querySelector(".motion");
  const meter = document.querySelector(".counter i b");
  const header = document.querySelector("header"), footer = document.querySelector("footer");
  const last = sections.length - 1;
  const perf = new URLSearchParams(location.search).has("perf") ? document.createElement("output") : null;
  if (perf) {
    perf.className = "perf";
    perf.textContent="Measuring 3D animation…";
    document.body.append(perf);
  }
  let selected=-1, target=-1, step=1, maxScroll=0;
  let frame=0, timer=0, playing=false, remaining=PAGE_MS, deadline=0;
  let still=reduced.matches, position=0, goal=0, flight=null, energy=0;
  let clock=0, lastTime=0, previousSlot=-1, mx=0, my=0, aimX=0, aimY=0;
  let sampleTime=0, draws=0, callbacks=0;
  const clamp = (v,a=0,b=1) => Math.max(a,Math.min(b,v));

  if (RELEASE.live && RELEASE.url) {
    document.querySelectorAll("[data-download]").forEach(link => {
      link.removeAttribute("aria-disabled");
      link.href = RELEASE.url;
    });
    document.querySelector(".release span").textContent = "Download for Windows 11";
    document.querySelector("#title-download").innerHTML = "Ready<br> to sort<span>.</span>";
    document.querySelector(".closing p").textContent = "Download Sorting Machine for Windows 11 to organize your folders offline.";
    document.querySelector(".prelaunch").hidden = true;

  }

  function showMenu(open) {
    primary.classList.toggle("open", open);
    menu.setAttribute("aria-expanded", String(open));
    menu.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
    if (open) {
      pause();
      primary.querySelector("a").focus({preventScroll:true});
    }
  }
  menu.addEventListener("click", () => showMenu(!primary.classList.contains("open")));
  document.addEventListener("click", e => { if (!menu.contains(e.target)) showMenu(false); });
  document.addEventListener("focusin", e => {
    if (!primary.contains(e.target) && !menu.contains(e.target)) showMenu(false);
  });

  function updateControl() {
    const replay = target === last && remaining === PAGE_MS;
    tour.setAttribute("aria-pressed",String(playing));
    tour.querySelector("use").setAttribute("href",playing ? "#pause" : "#play");
    tour.querySelector("span").textContent = playing ? "Pause" : replay ? "Replay tour" : remaining < PAGE_MS ? "Resume" : "Play tour";
    time.hidden = !playing;
    if (playing) time.textContent = Math.ceil(remaining / 1000) + "s";
  }
  function pause() {
    if (!playing) return;
    if (timer) remaining = Math.max(1, deadline - performance.now());
    clearTimeout(timer);
    timer = 0;
    playing = false;
    updateControl();
  }
  function countdown() {
    const left = deadline - performance.now();
    if (left <= 0) {
      timer = 0;
      remaining = PAGE_MS;
      if (selected === last) pause();
      else go(selected+1);
      return;
    }
    const seconds = Math.ceil(left/1000);
    time.textContent = seconds + "s";
    timer = setTimeout(countdown, Math.max(1,Math.ceil(left-(seconds-1)*1000)));
  }
  function startReading() {
    if (!playing || flight || timer) return;
    deadline = performance.now()+remaining;
    countdown();
  }
  tour.addEventListener("click", () => {
    if (playing) return pause();
    playing = true;
    if (target === last && remaining === PAGE_MS) go(0);
    updateControl();
    startReading();
  });

  function select(index) {
    if (selected === index) return;
    const end = index === last;
    selected = index;
    number.textContent = String(index+1).padStart(2,"0");
    links.forEach((link,i) => {
      if (index === i) link.setAttribute("aria-current","step");
      else link.removeAttribute("aria-current");
      sections[i].toggleAttribute("inert",i !== index);
    });
    const section = sections[index];
    const current = "#" + (section.dataset.group || section.id);
    for (const link of primary.children) {
      if (link.hash === current) link.setAttribute("aria-current","page");
      else link.removeAttribute("aria-current");
    }
    scroll.href = end ? "#top" : links[index+1].hash;
    scroll.classList.toggle("end",end);
    scroll.querySelector("span").textContent = end ? "Back to top" : index === 0 ? "Scroll to explore" : "Scroll to continue";
    sound.chapter(index);
    updateControl();
  }

  function updateMotion() {
    root.classList.toggle("still",still);
    motion.setAttribute("aria-pressed",String(!still));
    motion.title=still?"Enable motion":"Pause motion";
    motion.setAttribute("aria-label",motion.title);
    if (still) {
      if (frame) cancelAnimationFrame(frame);
      frame=0; mx=my=energy=0;
      position=target; flight=null;
      draw(0);startReading();
      if (perf) perf.textContent="Motion paused";
    } else queue();
  }
  function queue() {
    if(!still && !document.hidden && !frame) frame=requestAnimationFrame(tick);
  }
  function draw(dt) {
    const page=clamp(Math.round(position),0,last);
    const d=position-page;
    if (page!==selected) select(page);
    const t=still?0:clock;
    const sway=still?0:Math.sin(t*.94);
    const x=mx*8+Math.sin(t*.46)*2, y=my*6+sway*3;
    // Typography moves along its own depth plane, closer than the sky.
    const style=pages[page].style;
    style.opacity=String(clamp(1-Math.abs(d)*2.15));
    style.transform=`perspective(1200px) translate3d(${x-d*110}px,${y-75*d}px,${d*690}px) rotateY(${-d*63+mx*3}deg) rotateX(${d*28-my*2}deg) rotateZ(${-d*9}deg)`;
    const roll=Math.sin(position*Math.PI)*2.1;
    header.style.transform=`perspective(1200px) translate3d(${-x*.38}px,${-energy*13}px,${energy*26}px) rotateX(${energy*9}deg) rotateZ(${roll*.35}deg)`;
    footer.style.transform=`perspective(1200px) translate3d(${x*.45}px,${energy*12}px,${energy*24}px) rotateX(${-energy*8}deg) rotateZ(${roll*.32}deg)`;
    indicator.style.transform="translateY("+position*100+"%)";
    meter.style.transform="scaleX("+((position+1)/sections.length)+")";
    scene.render(position,t,mx,my,energy,dt);
  }
  function tick(now) {
    frame=0;
    if (document.hidden || still) return;
    const slot=frameSlot(now);
    callbacks++;
    if (slot===previousSlot) return queue();
    previousSlot=slot;
    const dt=lastTime?Math.min(.08,(now-lastTime)/1000):0;
    lastTime=now;
    clock+=dt;
    const follow=1-Math.exp(-dt*5.8);
    mx+=(aimX-mx)*follow;my+=(aimY-my)*follow;
    const before=position;
    if(flight) {
      const {from,to,start}=flight;
      const t=clamp((now-start)/FLIGHT_MS);
      const q=t*t*(3-2*t);
      // Long jumps pass through one portal, avoiding a flash of every in-between page.
      if(Math.abs(to-from)>1.01) {
        const sign=Math.sign(to-from);
        position=q<.5 ? from+sign*q : to-sign*(1-q);
      } else position=from+(to-from)*q;
      if(t===1) { flight=null;position=goal=to; }
    } else {
      const diff=goal-position;
      position+=diff*(1-Math.exp(-dt*6.2));
      if(Math.abs(diff)<.0003) position=goal;
    }
    const speed=(position-before)/Math.max(.005,dt);
    energy+=(clamp(Math.abs(speed)*.88)-energy)*(1-Math.exp(-dt*9));
    if(Math.abs(speed)>.28) sound.sweep(clamp(speed,-1,1));
    draw(dt);
    startReading();
    if(perf) {
      if(!sampleTime) {sampleTime=now;draws=callbacks=0;}
      else draws++;
      if(now-sampleTime>=1250) {
        const rate=n=>(n*1000/(now-sampleTime)).toFixed(1);
        perf.textContent=rate(callbacks)+" browser callbacks/s · "+rate(draws)+" scene updates/s";
        draws=callbacks=0;sampleTime=now;
      }
    }
    queue();
  }
  function readScroll() {
    if (maxScroll>0 && window.scrollY>=maxScroll-1) return last;
    return clamp(window.scrollY/step,0,last);
  }
  function measure() {
    step=sections[1].offsetTop-sections[0].offsetTop;
    maxScroll=Math.max(0,root.scrollHeight-window.innerHeight);
    scene.resize();
    flight=null;
    goal=readScroll();target=Math.round(goal);position=still?target:goal;
    draw(0);startReading();queue();
  }
  function change(to,auto=false) {
    const next=Math.round(to);
    if (target!==next) {
      clearTimeout(timer);timer=0;remaining=PAGE_MS;
    }
    target=next;
    goal=to;
    flight=auto&&!still&&Math.abs(position-next)>.001?{from:position,to:next,start:performance.now()}:null;
    if (still) {position=target;draw(0);}
    if(!flight) startReading();
  }
  function go(index) {
    const next=clamp(index,0,last);
    window.scrollTo({top:Math.min(maxScroll,step*next),behavior:"instant"});
    change(next,true);
  }
  motion.addEventListener("click",()=>{still=!still; updateMotion();});
  document.addEventListener("pointermove",e=>{
    if(e.pointerType==="touch") return;
    aimX=e.clientX/window.innerWidth*2-1;
    aimY=e.clientY/window.innerHeight*2-1;
  },{passive:true});
  root.addEventListener("pointerleave",()=>{aimX=aimY=0;});
  document.addEventListener("visibilitychange",()=>{
    lastTime=sampleTime=callbacks=draws=0;
    if(document.hidden) {
      pause();
      if(frame) cancelAnimationFrame(frame);
      frame=0;
    } else queue();
  });
  document.addEventListener("wheel",pause,{passive:true});
  document.addEventListener("touchstart",e => { if (!tour.contains(e.target)) pause(); },{passive:true});
  document.addEventListener("keydown",e => {
    if (e.key === "Escape") {
      if (primary.classList.contains("open")) menu.focus();
      showMenu(false);
      pause();
    }
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if (e.key === "Tab") pause();
    if (e.target.closest("button,a") && e.key === " ") return;
    let next = target;
    switch(e.key) {
      case "ArrowDown": case "ArrowRight": case "PageDown": case " ": next++; break;
      case "ArrowUp": case "ArrowLeft": case "PageUp": next--; break;
      case "Home": next = 0; break;
      case "End": next = last; break;
      default: return;
    }
    e.preventDefault();
    pause();
    go(next);
  });
  document.querySelectorAll('a[href^="#"]').forEach(link => {
    link.addEventListener("click",e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button !== 0) return;
      const index = link.hash === "#top" ? 0 : sections.findIndex(s => "#" + s.id === link.hash);
      if (index < 0) return;
      e.preventDefault();
      pause();
      if (location.hash !== link.hash) {
        try { history.pushState(null,"",link.hash); }
        catch { location.hash = link.hash; }
      }
      if (primary.contains(link) && primary.classList.contains("open")) menu.focus();
      go(index);
    });
  });
  window.addEventListener("scroll",()=>{
    const p=readScroll();
    if(Math.abs(goal-p)>.001) {pause(); change(p);}
  },{passive:true});
  reduced.addEventListener("change",()=>{still=reduced.matches;updateMotion();});
  window.addEventListener("resize",measure);
  window.addEventListener("pageshow",measure);
  root.classList.add("ready");
  measure();
  updateMotion();
  document.fonts?.ready.then(()=>{scene.resize();draw(0);});
  window.addEventListener("load",()=>{if(still) draw(0);});
})();
