/* Each chapter is an installation in the same WebGL space. The camera travels
   down its Z axis, with a movable lens center to leave room for the copy. */
function createStudio() {
  const canvas = document.querySelector(".studio canvas");
  const sky = document.querySelector(".backdrop");
  const fallback = document.querySelector(".fallback");
  const photo = fallback.querySelector("img");
  const portrait = matchMedia("(max-aspect-ratio:9/10),(max-width:760px) and (max-aspect-ratio:6/5)");
  const T = window.THREE;
  const {sin,cos,PI} = Math;
  const TAU = PI*2;
  const limit = n => Math.max(0,Math.min(1,n));
  const smooth = (a,b,x) => { const t = limit((x-a)/(b-a)); return t*t*(3-2*t); };
  let renderer, failed = false, w,h,unit,fx,fy, ratio;
  function useFallback() {
    failed=true;
    fallback.hidden=false;
    canvas.hidden=true;
  }
  try {
    renderer = new T.WebGLRenderer({canvas,alpha:true,powerPreference:"high-performance",antialias:false});
  } catch { useFallback(); }
  canvas.addEventListener("webglcontextlost",useFallback);
  if (failed) return {resize(){},render:animateFallback};
  function animateFallback(p,t,x,y,warp) {
    fallback.firstElementChild.style.transform = `perspective(900px) translateY(${sin(t)*12}px) rotateZ(${-10+sin(t*.7)*5}deg) rotateX(${y*16}deg) rotateY(${25+sin(p*2)*70+x*18}deg) scale(${1+.24*warp})`;
    sky.style.transform = `scale(${1+.15*warp}) rotate(${6*sin(p+t*.08)}deg)`;
  }

  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(40,1,.08,90);
  const time = {value:0}, warp = {value:0};
  const gap = 16;
  let seed = 7331;
  const rand = () => (seed = Math.imul(seed,1664525)+1013904223 >>> 0) / 4294967296;
  const layers = [];
  function place(parent,obj,x=0,y=0,z=0) {
    parent.add(obj); obj.position.set(x,y,z);
    return obj;
  }
  const group = (parent,...args) => place(parent,new T.Group(),...args);
  const mesh = (parent,geo,mat,...args) => place(parent,new T.Mesh(geo,mat),...args);
  const base = props => new T.MeshBasicMaterial({side:T.DoubleSide,transparent:true,forceSinglePass:true,...props});
  const plane = new T.PlaneGeometry(1,1);
  function texture(source) {
    const map = new T.CanvasTexture(source);
    map.colorSpace=T.SRGBColorSpace;
    map.anisotropy=Math.min(4,renderer.capabilities.getMaxAnisotropy());
    return map;
  }
  function paint(size,draw) {
    const c=document.createElement("canvas");
    c.width=c.height=size;
    const ctx=c.getContext("2d");
    ctx.scale(size/256,size/256); draw(ctx);
    return texture(c);
  }
  const cloud=paint(128,c=>{
    const g=c.createRadialGradient(128,128,0,128,128,128);
    for(const [n,a] of [[0,1],[.22,.63],[.5,.22],[.76,.045],[1,0]]) g.addColorStop(n,"rgba(255,255,255,"+a+")");
    c.fillStyle=g; c.fillRect(0,0,256,256);
  });
  function glow(parent,x,y,z,size,color,strength=1) {
    const orb=place(parent,new T.Sprite(new T.SpriteMaterial({map:cloud,color,opacity:strength,depthWrite:false,blending:T.AdditiveBlending})),x,y,z);
    orb.scale.setScalar(size); return orb;
  }
  const maps={};
  for(const type of ["pdf","jpg","mp4","music","zip"]) maps[type]=texture(createFileArt(type,null));
  function addPhoto() {
    // In a raw file:// checkout some browsers block uploads from another file.
    if (!photo.naturalWidth || (location.protocol==="file:" && !photo.src.startsWith("data:"))) return;
    maps.jpg.image=createFileArt("jpg",photo); maps.jpg.needsUpdate=true;
  }
  if (photo.complete) addPhoto(); else photo.addEventListener("load",addPhoto,{once:true});
  function card(parent,type,width,x,y,z,rz=0,ry=0,rx=0) {
    const m=mesh(parent,plane,base({map:maps[type],alphaTest:.2}),x,y,z);
    m.scale.set(width,width*(type==="jpg"||type==="mp4" ? .75:1.25),1);
    m.rotation.set(rx,ry,rz,"ZYX"); return m;
  }
  function mark(kind) {
    return paint(384,c=>{
      c.fillStyle="white";c.strokeStyle="white";c.lineWidth=15;c.lineCap="round";c.lineJoin="round";
      if(kind==="logo") {
        c.scale(7,7);c.translate(.3,1.5);
        c.fill(new Path2D("M0 9 18 0l18 9-18 9zM0 16.5l4.5-2.25L18 21l13.5-6.75 4.5 2.25-18 9zM0 24l4.5-2.25L18 28.5l13.5-6.75L36 24l-18 9z"));
      } else if (kind==="shield") {
        c.stroke(new Path2D("M128 16L222 55V111Q222 198 128 237Q34 198 34 111V55ZM81 124L113 157L175 92"));
      } else if(kind==="undo") {
        c.stroke(new Path2D("M72 16L18 71L72 126M20 71H148A80 80 0 0 1 148 231H84"));
      } else if (kind==="clock") {
        c.beginPath();c.arc(128,128,107,0,TAU);c.stroke();
        c.stroke(new Path2D("M128 51V128L181 159"));
      } else if (kind==="win") {
        for (let i=0;i<4;i++) c.fillRect(12+i%2*121,12+Math.floor(i/2)*121,111,111);
      } else if (kind==="pc") {
        c.beginPath();c.roundRect(24,38,208,146,12);c.stroke();
        c.stroke(new Path2D("M10 214H246"));
      } else {
        c.textAlign="center";c.textBaseline="middle";c.font="bold 68px Arial";c.fillText(kind,128,128);
      }
    });
  }
  const badges = new Map();
  function badge(parent,key,size,x,y,z) {
    if(!badges.has(key)) badges.set(key,mark(key));
    const icon=mesh(parent,plane,base({map:badges.get(key),opacity:.97,depthWrite:false,alphaTest:.03}),x,y,z);
    icon.scale.set(size,size,1);return icon;
  }
  // Rounded extruded glass with a stepped tab, a beveled metallic edge,
  // and moving, view-dependent bands of reflected light.
  function makePanel(rear) {
    const s=new T.Shape();
    s.moveTo(-1.82,0);s.lineTo(1.82,0);s.quadraticCurveTo(2,0,2,.19);
    s.lineTo(2,2.46);s.quadraticCurveTo(2,2.65,1.8,2.65);
    if(rear) {
      s.lineTo(-.19,2.65);s.bezierCurveTo(-.48,2.65,-.5,3,-.8,3);
      s.lineTo(-1.8,3);s.quadraticCurveTo(-2,3,-2,2.8);
    } else {
      s.lineTo(-.37,2.65);s.bezierCurveTo(-.68,2.65,-.68,2.32,-1.02,2.32);
      s.lineTo(-1.8,2.32);s.quadraticCurveTo(-2,2.32,-2,2.12);
    }
    s.lineTo(-2,.2);s.quadraticCurveTo(-2,0,-1.82,0);
    const geo=new T.ExtrudeGeometry(s,{depth:.045,bevelEnabled:true,bevelThickness:.042,bevelSize:.036,bevelSegments:4,curveSegments:8});
    return geo;
  }
  const frontGeo=makePanel(false),rearGeo=makePanel(true);
  function glass(tint,rear=false) {
    return new T.ShaderMaterial({
      transparent:true,side:T.DoubleSide,forceSinglePass:true,
      uniforms:{clock:time, tint:{value:new T.Color(tint)},back:{value:rear?1:0}, alpha:{value:1}},
      vertexShader:`
        varying vec3 p; varying vec3 norm; varying vec3 eye;
        void main(){
          p=position;
          vec4 pos=modelViewMatrix*vec4(position,1.);
          eye=-pos.xyz; norm=normalize(normalMatrix*normal);
          gl_Position=projectionMatrix*pos;
        }`,
      fragmentShader:`
        uniform float clock,back,alpha;
        uniform vec3 tint;
        varying vec3 p; varying vec3 norm; varying vec3 eye;
        void main(){
          vec3 N=normalize(norm), V=normalize(eye);
          vec3 R=reflect(-V,N);
          vec2 uv=vec2(.5+p.x*.244,p.y/2.68);
          float f=pow(max(0.,1.-abs(dot(N,V))),2.);
          float lit=sin(.72*clock)*.24+R.x*.57;
          float line=uv.x*.62+uv.y*.6+lit*.4;
          float silk=smoothstep(.12,.58,line)-smoothstep(.58,.68,line);
          float edge=pow(abs(N.y)*.65+abs(N.x)*.35,2.);
          vec3 ink=mix(vec3(.075,.035,.30),tint,.52+.34*uv.y);
          vec3 col=ink*.79+vec3(.16,.04,.29)*(uv.x+.25);
          col+=vec3(.06,.12,.29)*(1.-uv.x)+vec3(.19,.1,.23)*silk;
          col+=vec3(.79,.32,.32)*pow(smoothstep(.18,1.1,uv.y)*max(0.,uv.x),1.7);
          col+=vec3(.14,.45,.76)*pow(max(0.,1.-uv.x),6.);
          col+=vec3(.51,.24,.49)*pow(max(0.,1.-uv.y),8.);
          float caustic=abs(uv.y-.22-.37*(uv.x-.18)*(uv.x-.18)-.16*lit);
          col+=vec3(.42,.19,.37)*exp(-caustic*8.);
          col+=vec3(.48,.57,.99)*pow(1.-abs(sin(line*3.2+1.4)),12.)*.27;
          float rim=clamp(f*3.+edge*1.1,0.,1.);
          col=mix(col,vec3(.49,.44,.98)+vec3(.61,.46,.54)*sin(11.*R.y+7.*R.x+clock*.64),rim);
          col+=vec3(1.,.83,.94)*pow(max(0.,R.y*.67-R.x*.63+R.z*.36),8.)*1.3;
          col+=vec3(.84,.76,1.)*smoothstep(.24,.47,f);
          col=mix(col,col.bgr*.74,back*.36);
          gl_FragColor=vec4(col,alpha*(.90+.10*max(back,rim)));
        }`
    });
  }
  function folder(parent,x,y,z,scale=1,key="logo",color=0x7d46fe) {
    const fold=group(parent,x,y,z);fold.scale.setScalar(scale);
    const back=mesh(fold,rearGeo,glass(color,true),0,-1.36,-.15);
    back.rotation.x=-.17;
    const front=mesh(fold,frontGeo,glass(color),0,-1.36,.11);
    front.rotation.x=.28;
    const logo=badge(front,key,key.length<=3?1.55:.82,0,1.32,.103);
    const spine=mesh(fold,new T.BoxGeometry(3.72,.061,.29),base({color:0xafa3ff}),0,-1.36,0);
    return {fold,front,back,logo,spine};
  }
  function loadFolder(f) {
    const a=card(f.fold,"pdf",1.95,-.67,.75,-.15,.19,-.02,-.07);
    const b=card(f.fold,"jpg",2.6,.43,1.15,.035,-.09);
    const c=card(f.fold,"mp4",1.99,1.07,.56,.24,-.26,.06,.06);
    return [a,b,c];
  }
  function animateFiles(items,t,strength=1) {
    items.forEach((obj,i)=>{
      obj.position.y=[.75,1.15,.56][i]+strength*(.1*sin(t*1.3+i*2));
      obj.rotation.z=[.19,-.09,-.26][i]+strength*.05*cos(t+i);
    });
  }
  // A thin luminous core and a broad, softer halo share one bent strip.
  // Add light to the premultiplied canvas without hiding the sky behind it.
  const strip = new T.PlaneGeometry(1,1,192,1);
  function ring(parent,radius,tilt,roll,offset=0,shade=0,weight=1) {
    const material=new T.ShaderMaterial({
      side:T.DoubleSide,transparent:true,depthWrite:false,blending:T.AdditiveBlending,premultipliedAlpha:true,forceSinglePass:true,
      uniforms:{clock:time,alpha:{value:1},radius:{value:radius},phase:{value:offset},shade:{value:shade},weight:{value:weight},warp},
      vertexShader:`
        uniform float clock,radius,phase,warp; varying vec2 vUv;
        void main(){
          vUv=uv;
          float a=uv.x*6.2831853;
          float r=radius+.078*sin(3.*a-clock+phase);
          vec3 p=vec3(r*cos(a),position.y*.77+sin(2.*a+phase+clock*.64)*.14,r*sin(a));
          gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
        }`,
      fragmentShader:`
        uniform float clock,alpha,phase,shade,weight,warp; varying vec2 vUv;
        void main(){
          float a=vUv.x*6.2831853;
          float y=(vUv.y-.5)*2.;
          float b=y-sin(a*3.+clock*.72+phase)*.088;
          float d=abs(b);
          float front=sin(a);
          float jet=pow(.5+.5*cos(a*2.-clock*1.86+phase),9.);
          float arc=.28+.65*pow(.5+.5*cos(a*3.-clock*.95+phase),2.)+.75*jet;
          vec3 col=mix(vec3(.43,.22,1.),vec3(1.,.23,.52),.5+.5*cos(a*1.5+phase+shade+clock*.45));
          col=mix(col,vec3(1.,.62,.27),jet*.86);
          float halo=.56*exp(-d*6.)+.12*exp(-d*2.7);
          float core=exp(-d*68.)*1.55+exp(-abs(y+.13)*90.)*.38;
          float amp=weight*arc*(1.1+.4*warp)*alpha;
          gl_FragColor=vec4((col*halo+(col+.58)*core)*amp,0.);
        }`
    });
    const m=mesh(parent,strip,material);
    m.rotation.set(tilt,0,roll,"ZYX");
    m.frustumCulled=false;
    m.renderOrder=6;
    return m;
  }
  const dustMat=new T.ShaderMaterial({
    uniforms:{clock:time,warp,pixel:{value:1}},
    transparent:true,blending:T.AdditiveBlending,premultipliedAlpha:true,depthWrite:false,
    vertexShader:`
      uniform float clock,warp,pixel;
      attribute vec3 speck;
      varying vec3 hue;
      void main(){
        vec3 p=position;
        float a=.072*clock+speck.z;
        p.xy+=vec2(sin(a+clock*.31),cos(a+clock*.36))*.19;
        vec4 eye=modelViewMatrix*vec4(p,1.);
        eye.z=-mod(-eye.z-clock*.66,36.)-.3;
        float fog=smoothstep(.6,3.,-eye.z)*(1.-smoothstep(20.,36.,-eye.z));
        gl_Position=projectionMatrix*eye;
        gl_PointSize=clamp(speck.x*pixel*(48.+warp*32.)/(-eye.z),1.,32.);
        hue=mix(vec3(.49,.44,1.),vec3(1.,.64,.45),speck.y)*fog*(.5+.48*sin(speck.z+clock*1.5)+warp*.6);
      }`,
    fragmentShader:`
      varying vec3 hue;
      void main(){float r=length(gl_PointCoord-.5);gl_FragColor=vec4(hue*(.35*exp(-r*4.)+1.6*exp(-r*13.)),0.);}`
  });
  const dustGeo=new T.BufferGeometry(), points=[], specs=[];
  for(let i=0;i<1850;i++) {
    points.push((rand()-.5)*40,(rand()-.5)*25,-rand()*36);
    specs.push(.48+rand()**5*1.6,rand(),rand()*TAU);
  }
  dustGeo.setAttribute("position",new T.Float32BufferAttribute(points,3));
  dustGeo.setAttribute("speck",new T.Float32BufferAttribute(specs,3));
  const dust=place(scene,new T.Points(dustGeo,dustMat));dust.frustumCulled=false;
  // Streaks stretch in the direction of travel when the camera accelerates.
  const streakGeo=new T.BufferGeometry(), streaks=[];
  for(let i=0;i<530;i++){
    const angle=rand()*TAU, radius=2.6+rand()*13;
    const x=cos(angle)*radius,y=sin(angle)*radius,z=rand()*25;
    streaks.push(x,y,z,x,y,z);
  }
  streakGeo.setAttribute("position",new T.Float32BufferAttribute(streaks,3));
  const ends=new Float32Array(streaks.length/3);
  for(let i=1;i<ends.length;i+=2) ends[i]=1;
  streakGeo.setAttribute("end",new T.BufferAttribute(ends,1));
  const streakMat=new T.ShaderMaterial({
    uniforms:{clock:time,warp},depthWrite:false,transparent:true,blending:T.AdditiveBlending,
    vertexShader:`
      attribute float end;uniform float clock,warp;varying float power;
      void main(){
        vec4 p=modelViewMatrix*vec4(position,1.);
        p.z=-mod(-p.z-clock*.85,25.)-1.;
        power=warp*(1.-.96*end)*smoothstep(1.,6.,-p.z);
        p.z-=end*(warp*2.4+.01);
        gl_Position=projectionMatrix*p;
      }`,
    fragmentShader:`varying float power;void main(){gl_FragColor=vec4(.9,.66,1.,power*.78);}`
  });
  const lines=place(scene,new T.LineSegments(streakGeo,streakMat));lines.frustumCulled=false;
  const sunGeo=new T.SphereGeometry(1,24,16);
  const shardGeo=new T.OctahedronGeometry(1);
  function gem(parent,x,y,z,size,color=0xc4a4ff) {
    const g=mesh(parent,shardGeo,glass(color),x,y,z);
    g.scale.set(size*.68,size,size*.7);
    return g;
  }
  function halo(zone,index) {
    const ring1=ring(zone,3.56,.48,.35+index*.17,.5+index,0,.85);
    const ring2=ring(zone,3.76,.56,.38+index*.17,1.9+index,1,.55);
    const ring3=ring(zone,3.18,1.06,-.66,4,3,.31);
    const moon=glow(zone,0,0,-1,1.25,0xff6642,1.3);
    const dot=mesh(zone,sunGeo,base({color:0xffdfcb}),0,0,0);dot.scale.setScalar(.045);
    const fragments=Array.from({length:10},(_,i)=>gem(zone,0,0,0,.04+rand()*.094,i%2?0xff7d92:0x6557ff));
    const v=new T.Vector3();
    return (t,d)=>{
      ring1.rotation.z=.35+.13*sin(t*.51+index)+index*.17+d*.75;
      ring2.rotation.z=ring1.rotation.z+.08+.08*sin(t*.68);
      ring3.rotation.z=-.5-t*.085+d*1.2;
      const a=t*.83+index*2.1;
      v.set(3.56*cos(a),.14*sin(2*a+.5+t*.64),3.56*sin(a)).applyEuler(ring1.rotation);
      moon.position.copy(v); dot.position.copy(v);
      fragments.forEach((o,j)=>{
        const b=t*(.092+j*.006)+j*2.4;
        const r=3.05+j%4*.44;
        o.position.set(r*cos(b),r*.72*sin(b),sin(b*3)*1.15);
        o.rotation.set(t*.86+j,t*.35-j,b*4);
      });
    };
  }
  function createZone(index) {
    const zone=group(scene,0,0,-gap*index);
    const object=group(zone);
    const orbit=halo(zone,index);
    const colors=[0x6832ff,0xd93491,0x1f5bff,0x982aeb,0xff6226,0x7e36e1,0x2458ff,0x864bff,0xe34482,0x455dfc,0x8b49ff];
    glow(zone,.04,.18,-2.9,12,colors[index],.91);
    glow(zone,1.73,1.06,-1.3,5,0xff557f,.47);
    glow(zone,-1.8,-1.09,-1.5,5,0x673aff,.64);
    const main=(x,y,rz,ry,rx)=>{
      object.position.set(x,y,0);
      object.rotation.set(rx,ry,rz,"ZYX");
    };
    const action=buildExhibit(index,object,main);
    const materials=new Set();
    zone.traverse(o=>{ if(o.material) {materials.add(o.material);o.material.userData.initial=o.material.opacity;} });
    let oldAlpha=-1;
    return (p,t,mx,my)=>{
      const d=p-index;
      const alpha=(1-smooth(.21,.535,d))*smooth(-.91,-.19,d);
      zone.visible=alpha>.002;
      if (!zone.visible) return;
      if (alpha!==oldAlpha) {
        for (const mat of materials) {
          if (mat.uniforms?.alpha) mat.uniforms.alpha.value=alpha;
          else mat.opacity=mat.userData.initial*alpha;
        }
        oldAlpha=alpha;
      }
      zone.position.x=d*1.4*sin(index*2.2+.6);
      zone.position.y=.075*sin(t*1.1+index)+d*.5;
      zone.rotation.set(-my*.11+d*.56, mx*.21+d*.88, sin(t*.69+index)*.038+d*1.2,"ZYX");
      orbit(t,d);action(t,d);
    };
  }
  const types=["pdf","jpg","mp4"];
  function buildExhibit(index,parent,main) {
    if(index===0||index===1||index===10) {
      const f=folder(parent,0,-.42,0,1,index===10?"win":"logo");
      const files=loadFolder(f);
      const extra=card(parent,"music",.61,-2.68,1.14,.6,.32,-.51);
      const zip=card(parent,"zip",.7,2.65,-1.29,.5,-.22,.31);
      const glow1=glow(parent,-1.8,-1,1.48,1.75,0x985ffd,.86);
      return (t,d)=>{
        const open=index===1, end=index===10;
        main(0,0,(open?-.09:.13)+.05*sin(t*.83), (open ? .42:-.39)+.17*sin(t*.79),.1*cos(t*.67)+.074);
        animateFiles(files,t);
        f.front.rotation.x=(open ? .76:.31)+.07*sin(t*1.25)+.22*d;
        if (open) files.forEach((c,i)=>{c.position.y+=.26+.23*sin(t*1.46+i);c.position.x=[-1,.32,1][i];});
        if (end) files.forEach(c=>c.position.y-=.66);
        extra.position.y=1.24+.3*cos(t+1);extra.rotation.y=-.47+.4*sin(t);
        zip.position.y=-1.26+.34*sin(t+.6);zip.rotation.x=.21*sin(t*1.6);zip.rotation.y=.34+.36*cos(t);
        glow1.position.x=1.75*sin(t*1.25);
      };
    }
    if(index===2||index===3) {
      const files=types.map((type,i)=>card(parent,type,[2.12,2.89,2.34][i],0,0,0));
      const laser=mesh(parent,plane,base({color:0xcfffff,depthWrite:false,blending:T.AdditiveBlending}),0,0,.88);
      laser.scale.set(5.5,.022,1);laser.visible=index===2;
      const tail=glow(laser,0,0,0,1,0x4bffff,.78);tail.scale.set(1,28,1);
      return t=>{
        main(0,0,.08*sin(t*.65),.24*sin(t*.73),.1*cos(t*.72));
        files.forEach((o,i)=>{
          const a=i*TAU/3+t*.45;
          if(index===2) {
            o.position.set(1.68*cos(a),.67*sin(a),1.15*sin(a));
            o.rotation.set(.06,.35*cos(a),.25*cos(a),"ZYX");
          }else{
            o.position.set([-1.16,1.09,.25][i]+.15*cos(a),[.19,.75,-1.13][i]+.14*sin(a),[0,.24,.65][i]);
            o.rotation.set(.05,.24*sin(a),[.18,-.13,.05][i]+.08*sin(a),"ZYX");
          }
        });
        laser.position.y=1.88*sin(t*1.65);laser.position.z=1.46;
      };
    }
    if(index===4||index===8) {
      const small=types.map((type,i)=>{
        const f=folder(parent,[-1.2,1.15,0][i],[.68,.75,-1.19][i],i*.31,.55,["PDF","JPG","MP4"][i],[0xf85878,0x7045f5,0x2a7af3][i]);
        f.fold.rotation.z=[.12,-.14,.08][i];
        const file=card(f.fold,type,i===0?1.63:2.38,0,1.02,.035);
        return {f,file};
      });
      const undo=badge(parent,"undo",1.12,0,.52,.85);undo.visible=index===8;
      return t=>{
        main(0,0,.055*sin(t),.27*sin(t*.8),.1);
        small.forEach(({f,file},i)=>{
          const a=.5-.5*cos(t*2.18+i*2.1);
          const phase=index===4?a:1-a;
          file.position.y=1+1.53*(1-phase)**3;
          file.rotation.z=.19*sin(t*1.24+i);
          f.fold.position.y=[.68,.75,-1.19][i]+.13*sin(t*1.4+i*2);
          f.front.rotation.x=.31+.3*(1-phase);
        });
        undo.rotation.z=cos(t*1.5)*.31;
      };
    }
    if(index===7) {
      const files=Array.from({length:10},(_,i)=>card(parent,types[i%3],1.52,0,0,0));
      const clock=badge(parent,"clock",1.72,0,0,.13);
      return t=>{
        main(0,0,.12*sin(t*.72),.24*cos(t*.64),.12);
        files.forEach((o,i)=>{
          const a=t*.27+i*TAU/files.length;
          o.position.set(2.29*cos(a),1.98*sin(a),.93*sin(a*2));
          o.rotation.set(.18*sin(a),.42*cos(a),a-PI*.5,"ZYX");
        });
        clock.rotation.z=-t*.22;
      };
    }
    const symbol=index===6?"shield":index===9?"pc":"logo";
    const jewel=mesh(parent,new T.IcosahedronGeometry(1.6,index===6?0:1),glass(0x7034ed));
    const icon=badge(parent,symbol,1.32,0,0,1.76);
    const sat=types.map((type,i)=>card(parent,type,.95,0,0,0));
    const cage=mesh(parent,new T.IcosahedronGeometry(2.19,1),base({color:0xb6b9ff,wireframe:true,opacity:.26,depthWrite:false}));
    const belt=ring(parent,2.36,1.15,.42,1,1,.81);
    return t=>{
      main(0,0,sin(t*.77)*.064,.09*sin(t),.07*cos(t));
      jewel.rotation.set(t*.18,t*.33,.27);cage.rotation.set(-t*.14,t*.2,.48);
      belt.rotation.y=t*.47;
      icon.position.y=.07*sin(t*1.37);
      sat.forEach((o,i)=>{
        const a=i*TAU/3+t*.52;
        o.position.set(cos(a)*2.68,sin(a)*1.86,cos(a*2.6)*1.11);
        o.rotation.set(.23*sin(a),.43*cos(a),.22*sin(t+i));
      });
    };
  }
  for (let i=0;i<11;i++) layers.push(createZone(i));
  let budget=1, slow=0, fast=0;
  function resolution() {
    ratio=Math.min(devicePixelRatio||1,1.65,Math.sqrt(1670000/(w*h)))*budget;
    renderer.setPixelRatio(ratio);renderer.setSize(w,h,false);
    dustMat.uniforms.pixel.value=ratio;
  }
  function resize(){
    w=canvas.clientWidth; h=canvas.clientHeight;
    const mobile=portrait.matches;
    fx=.66;fy=.51;
    unit=Math.min(.086*w,.146*h);
    if (mobile) {
      const start=Math.max(...Array.from(document.querySelectorAll(".copy"),el=>el.offsetTop+el.offsetHeight));
      const end=document.querySelector("footer").getBoundingClientRect().top;
      fx=.48;fy=(start+end)*.5/h;
      unit=Math.min(w*.135,Math.max(18,(end-start)/5.55));
    } else if(w/h < 1.3) { fx=.679; unit=w*.091; }
    if (h < 420 && !mobile) unit*=.9;
    camera.aspect=w/h;
    camera.fov=Math.atan(h/(20*unit))*360/PI;
    camera.updateProjectionMatrix();
    // Shift the optical center without skewing the folder's perspective.
    camera.projectionMatrix.elements[8]=1-2*fx;
    camera.projectionMatrix.elements[9]=2*fy-1;
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    resolution();
  }
  function render(p,t,mx,my,energy,dt=0) {
    if(failed) return animateFallback(p,t,mx,my,energy);
    time.value=t; warp.value=energy;
    lines.visible=energy>.01;
    const a=t*.18+p*.51;
    sky.style.transform=`translate3d(${sin(a)*1.9-mx*1.6}%,${cos(a)*1.65-my*1.5}%,0) rotate(${sin(p*.86+t*.085)*6}deg) scale(${1.035+energy*.14})`;
    camera.position.set(.13*sin(a)-mx*.29,.16*cos(a)-my*.26,10-p*gap+.27*sin(t*.82));
    camera.rotation.set(.009*my,-.018*mx,.025*sin(a)+.21*sin(p*PI),"YXZ");
    for(const show of layers) show(p,t,mx,my);
    renderer.render(scene,camera);
    // Adapt the scene buffer on slow GPUs. Text stays at native resolution.
    if(dt>0 && dt<.25) {
      slow=dt>.018?slow+1:Math.max(0,slow-1);
      fast=dt<.0114?fast+1:0;
      if (slow>36 && budget>.65){budget=Math.max(.65,budget-.12);slow=0;resolution();}
      if (fast>280 && budget<1){budget=Math.min(1,budget+.07);fast=0;resolution();}
    }
  }
  return {resize,render};
}
