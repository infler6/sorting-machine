// Draw once at texture resolution. The surrounding space stays transparent.
function createFileArt(type, photo) {
  const canvas = document.createElement("canvas");
  const landscape = type === "jpg" || type === "mp4";
  const w = canvas.width = landscape ? 960 : 768;
  const h = canvas.height = landscape ? 720 : 960;
  const c = canvas.getContext("2d");
  const r = Math.round(w * .03);
  const white = type === "pdf" || type === "jpg";
  let seed = 98431;
  function random() {
    seed = (Math.imul(seed,1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  function gradient(x,y,X,Y,...colors) {
    const g = c.createLinearGradient(x,y,X,Y);
    colors.forEach((color,i) => g.addColorStop(i/(colors.length-1),color));
    return g;
  }
  function box(x,y,a,b,radius,fill,stroke,width=2) {
    c.beginPath();
    c.roundRect(x,y,a,b,radius);
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (stroke) { c.lineWidth = width; c.strokeStyle = stroke; c.stroke(); }
  }
  function text(str,x,y,size,color,weight=600,align="left",font='"DM Sans", "Segoe UI", Arial, sans-serif') {
    c.font = weight + " " + size + "px " + font;
    c.fillStyle = color;
    c.textAlign = align;
    c.fillText(str,x,y);
  }
  function glow(x,y,radius,color) {
    const g = c.createRadialGradient(x,y,0,x,y,radius);
    g.addColorStop(0,color);
    g.addColorStop(1,color.slice(0,7)+"00");
    c.fillStyle = g;
    c.fillRect(x-radius,y-radius,radius*2,radius*2);
  }
  function lens(x,y,radius,color) {
    c.fillStyle = color;
    c.beginPath();
    c.arc(x,y,radius,0,Math.PI*2);
    c.fill();
  }
  function shadow(color,blur,y=0) {
    c.shadowColor = color;
    c.shadowBlur = blur;
    c.shadowOffsetY = y;
  }
  function invoice() {
    const ink = "#241f2c", muted = "#6f6670";
    shadow("#be24294d",18,8);
    box(58,47,208,107,20,gradient(70,47,102,154,"#ff6457","#fa322e","#df1327"),"#ff8c73");
    shadow("#8c09265c",4,3);
    text("PDF",162,125,68,"#fff",800,"center");
    shadow("transparent",0);
    // A small foil registration mark at the top of the sheet.
    for(let i=0;i<3;i++) {
      c.beginPath();
      c.moveTo(628,79+20*i); c.lineTo(668,59+20*i); c.lineTo(708,79+20*i);
      c.lineTo(668,99+20*i); c.closePath();
      c.fillStyle = ["#302c33","#655c65","#9c9195"][i]; c.fill();
    }
    text("Invoice",53,292,128,ink,600);
    text("№ 0284",706,289,31,muted,500,"right");
    box(60,341,646,4,2,ink);
    text("BILL TO",60,402,22,muted);
    text("DATE",706,402,22,muted,600,"right");
    text("Alpine Studio",60,448,32,ink);
    text("12 June",706,448,32,ink,500,"right");
    box(56,500,656,72,10,"#e7e4e9");
    text("DESCRIPTION",76,546,22,muted);
    text("AMOUNT",690,546,22,muted,600,"right");
    ["Train tickets","Accommodation","Local travel"].forEach((item,i) => {
      const y = 630+68*i;
      text(item,76,y,28,ink,500);
      text(["$120.00","$310.00","$45.00"][i],690,y,28,ink,500,"right");
      box(60,y+23,646,2,1,"#d4cfd8");
    });
    text("Total",74,875,40,ink);
    text("$475.00",692,875,44,ink,700,"right");
  }
  function print() {
    const x=34,y=33,a=892,b=558;
    c.save();
    box(x,y,a,b,9,"#eb947c");
    c.clip();
    if (photo) c.drawImage(photo,0,10,960,600,x,y,a,b);
    c.globalCompositeOperation = "multiply";
    c.fillStyle = gradient(0,30,0,546,"#8b62fc","#ffafc0","#ffc995","#c58bec","#865eff");
    c.fillRect(x,y,a,b);
    c.globalCompositeOperation = "screen";
    glow(684,164,355,"#ff9436c9");
    c.fillStyle = gradient(x,0,x+a,0,"#43189b92","#89306332","#4f118159");
    c.fillRect(x,y,a,b);
    lens(684,164,53,"#fff5ce");
    c.restore();
    box(x,y,a,b,9,null,"#46336955");
    text("Alpine",47,674,52,"#282039",600);
    text("JPG",907,671,42,"#4e4965",700,"right");
  }
  function film() {
    c.save();
    box(29,86,902,548,10,gradient(0,86,0,634,"#120d47","#6339a5","#fb6b72","#ffaf5e","#c5507a","#532272","#110d34"));
    c.clip();
    glow(687,346,320,"#ff8b2c");
    glow(680,317,135,"#ffca61");
    lens(682,320,76,"#fff3bd");
    for(let i=0;i<185;i++) lens(random()*w,random()*164+85,random()*1.8,"#ffdfef8a");
    // Stepped silhouettes and glints across the water.
    for (const [i,color] of ["#672e7a86","#432174bd","#1a134ce8"].entries()) {
      c.beginPath();
      c.moveTo(25,411);
      let noise=0;
      for(let x=25;x<941;x+=3) {
        noise = noise*.92+(random()-.5)*12;
        const ridge = Math.cos(x/103+i*1.3)*45 + Math.sin(x/45+i)*14;
        const y = 335+28*i + ridge + noise - Math.abs(x-620)*.095;
        c.lineTo(x,Math.min(y,407));
      }
      c.lineTo(w,411); c.closePath(); c.fillStyle=color; c.fill();
    }
    for(let i=0;i<720;i++) {
      const y=411+random()*230;
      const x=random()*w;
      const near=Math.abs(x-682)<random()*(82+(y-411)*.56);
      box(x,y,random()*64+4,random()*3+.5,2,near?"#ffcd836b":"#20123a29");
    }
    c.fillStyle=gradient(0,460,0,636,"#120b2400","#110822");
    c.fillRect(0,460,w,176);
    text("MP4",74,188,61,"#fff",800);
    text("4K   •   24 FPS",875,180,24,"#ffffffc9",600,"right");
    text("Trip",74,590,42,"#fff",600);
    shadow("#1307228f",28,8);
    lens(480,360,105,"#0f072869");
    c.strokeStyle="#ffffffec"; c.lineWidth=6; c.stroke();
    c.beginPath(); c.moveTo(455,312); c.lineTo(528,360); c.lineTo(455,408);
    c.closePath(); c.lineJoin="round"; c.lineWidth=12; c.strokeStyle=c.fillStyle="#fff"; c.fill(); c.stroke();
    c.restore();
    for(const y of [26,656]) {
      for(let i=0;i<15;i++) {
        const x=39+i*60;
        box(x,y,42,34,6,"#000",gradient(0,y,0,y+34,"#07040e","#918cad"),4);
        c.globalCompositeOperation="destination-out";
        box(x+2,y+2,38,30,4,"#000");
        c.globalCompositeOperation="source-over";
      }
    }
  }
  function emblem(music) {
    const tint = music ? "#a17bff" : "#4ddaef";
    glow(377,347,528,tint+"60");
    box(47,52,674,837,47,"#1411294a",tint+"70",3);
    text(music?"MP3":"ZIP",97,174,72,"#fff",800);
    for(let j=0;j<5;j++) box(508+j*29,104+j*3,16,66-j*6,8,tint);
    const metal = gradient(175,327,458,703,"#ffffff",tint,"#fff",tint);
    shadow(tint,45);
    if(music) {
      c.fillStyle=metal;
      c.beginPath();
      c.moveTo(263,614); c.lineTo(263,334); c.lineTo(566,261);
      c.lineTo(566,559); c.lineTo(518,559); c.lineTo(518,361);
      c.lineTo(311,411); c.lineTo(311,614); c.fill();
      for(const [x,y] of [[231,617],[486,562]]) {
        c.beginPath(); c.ellipse(x,y,84,65,-.41,0,Math.PI*2); c.fill();
      }
    } else {
      for(let j=0;j<6;j++) box(312+(j%2)*57,238+j*44,89,37,9,metal);
      box(295,510,178,76,17,metal);
      box(324,561,120,131,23,metal);
      box(349,611,70,50,13,"#212946");
    }
    shadow("transparent",0);
    for(let i=0;i<32;i++) {
      const height=music ? 14+random()*62 : 34;
      box(100+i*18,793-height/2,9,height,5,tint+"c7");
    }
  }
  box(4,4,w-8,h-8,r,gradient(0,0,0,h,"#f8f5ff","#73678c","#a59bb4","#605a75"));
  box(4,4,w-8,h-17,r,white ?
    gradient(0,0,w*.64,h,"#fffefa","#fefbf8","#f4f3f9","#e5e3ee") :
    gradient(0,0,w*.86,h,"#544d67","#242134","#141020","#393346","#151121"));
  c.clip();
  if(type==="pdf") invoice();
  else if(type==="jpg") print();
  else if(type==="mp4") film();
  else emblem(type==="music");
  c.globalCompositeOperation = "source-atop";
  c.fillStyle = gradient(0,0,w,h*.52,"#ffffff10","#ffffff00","#ffffff20","#ffffff00","#ffffff00");
  c.fillRect(0,0,w,h);
  box(6,6,w-12,h-21,r,null,gradient(0,0,w,h,"#fff","#ffffff5e","#ffffff12","#ffffff89"),5);
  return canvas;
}
