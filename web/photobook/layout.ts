import {names} from "../catNames";
// Slot geometry ported from Alexander Bauer's Photobook LayoutTemplates.php (MIT).
// See public/photobook-LICENSE.txt.
import {fitMath,clamp} from "./layoutMath";
import type {Entry} from "../model";
export type Area={x:number;y:number;width:number;height:number};
export type Pose={x:number;y:number;size:number;angle:number};
export type Page={unit?:string;id:string;text:string;crop?:Area;pose?:Partial<Pose>&{dx?:number;dy?:number};layout?:Layout};
export const heightA4=1000*297/210;
export type Draft={title:string;pages:Page[];versions:Record<string,number>;template?:string};
type Slot=[number,number,number,number];
const full:Slot[]=[[0,0,1,1]];
const pair:Slot[]=[[0,0,.494,1],[.506,0,.494,1]];

const mosaic:Slot[]=[[0,0,.654,1],[.666,0,.334,.494],[.666,.506,.334,.494]];
const quad:Slot[]=[[0,0,.494,.494],[.506,0,.494,.494],[0,.506,.494,.494],[.506,.506,.494,.494]];
function theme(id:string,name:string,bg:string,ink:string,box:Slot,slots:Slot[]){
 return {id,name,bg,ink,box,slots}
}
export const collage=theme("free","拾光拼贴","#fffaf6","#554456",[48,140,904,932],quad);
export type Theme=typeof collage;
export const themes=[
 theme("paws","猫爪日记","#fff4df","#66432d",collage.box,quad),
 theme("meadow","猫咪花园","#edf6ed","#365a50",collage.box,quad),
 theme("luna","猫与星月","#edeefa","#414776",collage.box,quad),
 collage,
 theme("film","夜映胶片","#191918","#ffda9a",collage.box,quad),
 theme("sage","林间手记","#e6ebdf","#344b3d",collage.box,quad),
 theme("blue","海岸画报","#f3f7fc","#1c4488",collage.box,quad),
 theme("rose","玫瑰信笺","#f8e8e5","#843e4b",collage.box,quad)];
export const themeFor=(id?:string)=>themes.find(t=>t.id===id)||collage;
export const layouts={quad:"四格",hero:"上宽",portrait:"左幅",bottom:"下宽",right:"右幅"};
export type Layout=keyof typeof layouts;
// Photobook 4/hero-row, reflected and transposed for portrait leads.
export function composition(n:number,layout:Layout="quad"):Slot[]{
 if(n===1)return full;
 if(layout==="quad")return [[],full,pair,mosaic,quad][n];
 const lead=n===2?.5:.55;
 const row:Slot[]=[[0,0,1,lead-.006]];
 for(let j=0;j<n-1;j++){
  const x=j/(n-1)+(j?.006:0);
  row.push([x,lead+.006,(j+1)/(n-1)-x-(j===n-2?0:.006),1-lead-.006])
 }
 return row.map(([x,y,w,h])=>{
  if(layout==="bottom")return [x,1-y-h,w,h];
  if(layout==="portrait")return [y,x,h,w];
  if(layout==="right")return [1-y-h,x,h,w];
  return [x,y,w,h]
 })
}
export function slots(t:Theme,n:number,layout?:Layout){
 const [x,y,w,h]=t.box;
 return composition(n,layout).map(([a,b,c,d])=>[x+a*w,y+b*h,c*w,d*h] as Slot)
}
export function sheets(pages:Page[],t:Theme){
 const out:Page[][]=[];
 for(const p of pages){
  const last=out[out.length-1];
  if(!last||last.length>=t.slots.length||last[0].unit!==p.unit)out.push([p]);
  else last.push(p)
 }
 return out;
}
export function placement(t:Theme,parts:Page[],i:number){
 const [x,y,w,h]=slots(t,parts.length,parts[0].layout)[i];
 const neutral={x:x+w/2,y:y+h/2,size:t.id==="blue"?.98:.89,angle:t.id==="blue"?0:t.id==="film"?[-2,1,1,-1][i]:[-4,3,3,-3][i]};
 const patch=parts[i].pose;
 const pose={...neutral,...patch,x:patch?.x??neutral.x+w*(patch?.dx??0),y:patch?.y??neutral.y+h*(patch?.dy??0)};
 const r=pose.angle*Math.PI/180;
 const dx=Math.abs(w*Math.cos(r))+Math.abs(h*Math.sin(r));
 const dy=Math.abs(w*Math.sin(r))+Math.abs(h*Math.cos(r));
 const size=Math.min(pose.size,960/dx,946/dy);
 const mx=dx*size/2+12,my=dy*size/2+12;
 return {x:clamp(pose.x,mx,1000-mx),y:clamp(pose.y,118+my,1090-my),size,angle:pose.angle,w:w*size,h:h*size}
}
export function randomPose(t:Theme,parts:Page[],i:number):Pose{
 const [x,y,w,h]=slots(t,parts.length,parts[0].layout)[i];
 return {x:x+w*(.46+.08*Math.random()),y:y+h*(.46+.08*Math.random()),size:.80+Math.random()*.12,angle:(Math.random()-.5)*14}
}
export async function draw(canvas:HTMLCanvasElement,t:Theme,parts:Page[],photos:Map<string,Entry>,title:string,num:number,width=1000){
 const frame=slots(t,parts.length,parts[0].layout);
 const images=await Promise.all(parts.map(async p=>{
  const photo=photos.get(p.id);if(!photo)throw Error("照片已移除，请重新生成");
  const im=new Image(); im.src=photo.url; await im.decode();return im;
 }));
 canvas.width=width;canvas.height=Math.round(width*heightA4/1000);
 const c=canvas.getContext("2d")!; c.scale(width/1000,width/1000);
 const font=t.id==="rose"||t.id==="sage"?'Georgia, "Songti SC", SimSun, serif':t.id==="film"?'Consolas, monospace':'Arial, Microsoft YaHei, sans-serif';
 const kitty=["paws","meadow","luna"].includes(t.id);
 c.fillStyle=t.bg;c.fillRect(0,0,1000,heightA4);
 if(kitty){
  const seed=Array.from(t.id+parts[0].id).reduce((a,v)=>(a*31+v.charCodeAt(0))>>>0,0);
  const cats=await Promise.all(Array.from({length:num?1:3},async(_,i)=>{
   const im=new Image(); im.src="/cats/"+((seed+num*7+i*13)%names.length)+".svg";
   await im.decode();return im
  }));
  function motif(x:number,y:number,scale:number){
   c.save();c.translate(x,y);c.scale(scale,scale);c.rotate(-.3);
   const dot=(a:number,b:number,r:number)=>{c.beginPath();c.arc(a,b,r,0,Math.PI*2);c.fill()};
   if(t.id==="paws"){
    c.fillStyle="#dc975a";dot(0,5,7);dot(-10,-2,3);dot(-4,-9,3.3);dot(4,-9,3.3);dot(10,-2,3)
   }else if(t.id==="meadow"){
    c.fillStyle="#e89983";
    for(let j=0;j<5;j++){dot(0,-7,5);c.rotate(Math.PI*2/5)}
    c.fillStyle="#ffe4a1";dot(0,0,4)
   }else{
    c.fillStyle="#b192d2";c.fill(new Path2D("M0 -17 Q2 -2 13 0 Q2 2 0 17 Q-2 2 -13 0 Q-2 -2 0 -17"))
   }
   c.restore()
  }
  if(t.id==="meadow"){
   c.fillStyle="#9dbda42b";
   for(let x=0;x<1000;x+=52)c.fillRect(x,0,1.6,heightA4);
   for(let y=0;y<heightA4;y+=52)c.fillRect(0,y,1000,1.6)
  }
  if(t.id==="luna"){
   c.fillStyle="#ffda87";c.beginPath();c.arc(781,61,28,0,Math.PI*2);c.fill();
   c.fillStyle=t.bg;c.beginPath();c.arc(793,52,25,0,Math.PI*2);c.fill();
  }
  motif(720,66,1.1);motif(746,34,.58);
  c.drawImage(cats[0],816,3,113,105);
  if(!num){
   c.fillStyle={paws:"#f7dfbd",meadow:"#d1e8d5",luna:"#d6d8f6"}[t.id]!;
   c.beginPath();c.moveTo(0,1280);c.bezierCurveTo(400,1380,650,1180,1000,1240);c.lineTo(1000,heightA4);c.lineTo(0,heightA4);c.fill();
   c.drawImage(cats[1],502,1145,227,211);c.drawImage(cats[2],720,1179,192,178);
   motif(458,1260,1.4);motif(408,1320,1);motif(944,1150,1.3)
  }
 }
 if(t.id==="sage"){
  c.fillStyle="#556a5626";
  for(let x=12;x<1000;x+=24)for(let y=12;y<heightA4;y+=24)c.fillRect(x,y,2,2)
 }
 if(t.id==="rose"){
  c.strokeStyle="#b47e83";c.strokeRect(22,22,956,heightA4-44);c.strokeRect(28,28,944,heightA4-56)
 }
 if(t.id==="blue"){c.fillStyle=t.ink;c.fillRect(48,110,904,5);c.fillRect(48,1100,904,2)}
 frame.forEach(([x,y,w,h],i)=>{
  c.save();
  {
   const pose=placement(t,parts,i);
   c.translate(pose.x,pose.y);c.rotate(pose.angle*Math.PI/180);
   w=pose.w;h=pose.h;x=-w/2;y=-h/2;
   if(t.id==="film"){
    c.fillStyle="#080807";c.fillRect(x-10,y-19,w+20,h+38);
    c.fillStyle="#bc9d74";
    for(let a=x+4;a<x+w-9;a+=23){c.fillRect(a,y-13,11,7);c.fillRect(a,y+h+6,11,7)}
   }else if(t.id!=="blue"){
   c.save();c.fillStyle="white";c.shadowBlur=12;c.shadowColor="#412c2830";c.shadowOffsetY=5;
   c.fillRect(x-10,y-10,w+20,h+25);c.restore();
   }
  }
  const im=images[i],p=parts[i],a=p.crop;
  const iw=im.naturalWidth,ih=im.naturalHeight;
  let sw=a?iw*a.width/100:iw,sh=a?ih*a.height/100:ih;
  const cx=a?(a.x+a.width/2)*iw/100:iw/2,cy=a?(a.y+a.height/2)*ih/100:ih/2;
  const fit=fitMath(w,h,sw,sh,"cover",1);
  c.save();c.beginPath();c.rect(x,y,w,h);c.clip();
  c.drawImage(im,clamp(cx-sw/2,0,iw-sw),clamp(cy-sh/2,0,ih-sh),sw,sh,x+(w-fit.fw)/2,y+(h-fit.fh)/2,fit.fw,fit.fh);c.restore();
  if(t.id==="sage"){
   c.fillStyle="#afae7fbd";c.rotate(i%2?.12:-.12);c.fillRect(-w*.16,y-19,w*.32,35)
  }
  if(t.id==="rose"){
   c.strokeStyle="#ba8486";c.lineWidth=2;c.strokeRect(x-4,y-4,w+8,h+8)
  }
  if(num&&parts.length>1&&p.text.trim()){
   c.fillStyle="#fffef6ed";c.beginPath();c.arc(x+28,y+28,19,0,Math.PI*2);c.fill();
   c.fillStyle=t.ink;c.font="600 22px Arial";c.fillText(String(i+1),x+22,y+36)
  }
  c.restore();
 });
 c.fillStyle=t.ink;
 const label=(s:string,x:number,y:number,size:number,max:number,weight=400)=>{
  c.font=weight+" "+size+"px "+font;c.fillText(s,x,y,max)
 };
 const [left,top,,height]=t.box;
 const margin=Math.max(42,left),space=1000-margin*2;
 const dates=parts.map(p=>photos.get(p.id)!.date).sort();
 const date=[...new Set([dates[0],dates[dates.length-1]])].map(v=>v.replaceAll("-"," . ")).join("   —   ");
 if(top>0){
  label(num===0?title:date,margin,top*.55+10,Math.min(top*.48,num&&dates[0]!==dates[dates.length-1]?32:58),kitty?620:space-88,600);
  label(num===0?"":String(num).padStart(2,"0"),kitty?945:1000-margin-43,top*.55+9,23,50);
 }
 const base=top+height+43;
 if(num===0){
  label(top===0?title:date,margin,base+39,top===0?52:32,kitty?435:space,500);
  c.fillRect(margin,base+80,68,3);
  return
 }
 const captions=parts.flatMap((p,i)=>{
  const text=p.text.trim();
  if(!text)return [];
  const stamp=dates[0]===dates[dates.length-1]?"":photos.get(p.id)!.date.slice(5).replace("-","/")+"  ";
  return [(parts.length>1?["① ","② ","③ ","④ "][i]:"")+stamp+text]
 });
 const available=heightA4-42-base;
 let size=34,lines:string[]=[];
 do{
  lines=[];c.font=size+"px "+font;
  for(const caption of captions){
   let line="";
   for(const ch of caption.replace(/\s+/g," ")){
    if(c.measureText(line+ch).width>space){lines.push(line);line=""}
    line+=ch
   }
   if(line)lines.push(line)
  }
  if(lines.length*size*1.42<=available)break;
  size--;
 }while(size>13);
 lines.forEach((line,i)=>label(line,margin,base+size+i*size*1.42,size,space))
}
export async function exportBook(book:Draft,t:Theme,index:Map<string,Entry>){
 const {jsPDF}=await import("jspdf");
 const pdf=new jsPDF({unit:"mm",format:"a4"});
 const canvas=document.createElement("canvas");
 const pages=sheets(book.pages,t);
 for(const [n,parts] of [pages[0],...pages].entries()){
  await draw(canvas,t,parts,index,book.title,n,1600);
  if(n)pdf.addPage("a4","portrait");
  const {pageSize}=pdf.internal;
  pdf.addImage(canvas.toDataURL("image/jpeg",.93),"JPEG",0,0,pageSize.getWidth(),pageSize.getHeight())
 }
 pdf.save(book.title+".pdf")
}