import React,{useEffect,useRef,useState,useMemo} from "react";
import Cropper from "react-easy-crop";
import {ArrowLeft} from "lucide-react";
import {request} from "./api";
import type {Entry} from "./model";
import {layouts,composition,type Layout,heightA4,placement,randomPose,draw,exportBook,slots,sheets,themes,themeFor,type Theme,type Page,type Draft,type Area} from "./photobook/layout";
import "./book.css";

function Sheet({theme,parts,index,title,n,small=false}:{theme:Theme;parts:Page[];index:Map<string,Entry>;title:string;n:number;small?:boolean}){
 const ref=useRef<HTMLCanvasElement>(null);
 const [error,fail]=useState(false);
 useEffect(()=>{
  let active=true;
  const target=ref.current!;
  const temp=document.createElement("canvas");
  draw(temp,theme,parts,index,title,n,small?450:1000).then(()=>{
    if(!active)return;
    target.width=temp.width;target.height=temp.height;target.getContext("2d")!.drawImage(temp,0,0);
    fail(false);
  }).catch(()=>active&&fail(true));
  return ()=>{active=false};
 },[theme,parts,index,title,n,small]);
 return <><canvas ref={ref} aria-label={n?"第"+n+"页":"封面"}/>{error&&<span>照片不可用</span>}</>
}

function Trim({url,ratio,initial,end}:{url:string;ratio:number;initial?:Area;end:(area?:Area)=>void}){
 const [crop,set]=useState({x:0,y:0}),[zoom,scale]=useState(1),[area,save]=useState<Area>();
 return <div className="trim"><div><Cropper image={url} aspect={ratio} crop={crop} zoom={zoom} onZoomChange={scale} onCropChange={set} initialCroppedAreaPercentages={initial} onCropComplete={a=>save(a)}/></div>
 <input type="range" min="1" max="3" step=".01" aria-label="缩放" value={zoom} onChange={e=>scale(+e.target.value)}/>
 <button onClick={()=>end()}>取消</button><button disabled={!area} onClick={()=>end(area)}>应用裁切</button></div>
}

function Board({book,theme,index,update,trim}:{book:Draft;theme:Theme;index:Map<string,Entry>;update:(d:Draft)=>void;trim:(i:number)=>void}){
 const [sheet,turn]=useState(0),[selected,select]=useState(0);
 const groups=sheets(book.pages,theme);
 const n=Math.min(sheet,groups.length-1),parts=groups[n],i=Math.min(selected,parts.length-1);
 const start=groups.slice(0,n).reduce((sum,g)=>sum+g.length,0);
 const pos=placement(theme,parts,i);
 const at=start+i,active=parts[i];

 const options=[...index.values()].filter(r=>book.versions[r.id]&&r.id!==active.id);
 const [menu,toggle]=useState(false);
 function changePhoto(id:string){
  const pages=book.pages.slice();
  const other=pages.findIndex(p=>p.id===id);
  const content=other<0?{id,unit:index.get(id)!.date,text:index.get(id)!.caption.slice(0,80)}:pages[other];
  if(other>=0)pages[other]={...active,pose:content.pose,layout:content.layout};
  pages[at]={...content,layout:active.layout,pose:active.pose};
  update({...book,pages});toggle(false)
 }
 const drag=useRef<{x:number;y:number;dx:number;dy:number;scale:number;j:number}|null>(null);
 function change(j:number,patch:{x?:number;y?:number;size?:number;angle?:number}){
  const next=book.pages.slice();
  const {x,y,size,angle}=placement(theme,parts,j);
  next[start+j]={...parts[j],pose:{x,y,size,angle,...patch}};
  update({...book,pages:next})
 }
 function shuffle(reset=false){
  const pages=book.pages.slice();
  parts.forEach((p,j)=>pages[start+j]={...p,pose:reset?undefined:randomPose(theme,parts,j)});
  update({...book,pages})
 }
 return <div className="desk">
 <div><button disabled={!n} onClick={()=>{turn(n-1);select(0)}}>上一页</button><span>A4 · {n+1} / {groups.length}</span><button disabled={n===groups.length-1} onClick={()=>{turn(n+1);select(0)}}>下一页</button></div>
 {parts.length>1&&<div className="patterns" role="group" aria-label="本页构图">
 {(Object.keys(layouts) as Layout[]).map(k=><button key={k} aria-pressed={(parts[0].layout||"quad")===k} onClick={()=>{
   const pages=book.pages.slice();
   parts.forEach((p,j)=>pages[start+j]={...p,layout:k,pose:undefined});
   update({...book,pages})
 }}>
 <svg viewBox="0 0 100 100" width="30" aria-hidden="true">{composition(parts.length,k).map(([x,y,w,h],j)=><rect key={j} x={100*x+2} y={100*y+2} width={100*w-4} height={100*h-4} rx="5" fill="currentColor" opacity={j===0?1:.54}/>)}</svg>{layouts[k]}</button>)}
 </div>}
 <div className="board">
 <Sheet theme={theme} parts={parts} index={index} title={book.title} n={n+1}/>
 {parts.map((p,j)=>{
 const v=placement(theme,parts,j);
 return <button key={p.id} aria-label={"摆放照片 "+(j+1)} aria-pressed={j===i} style={{left:(v.x-v.w/2)/10+"%",top:(v.y-v.h/2)/heightA4*100+"%",width:v.w/10+"%",height:v.h/heightA4*100+"%",transform:"rotate("+v.angle+"deg)"}}
 onClick={()=>select(j)} onPointerDown={e=>{
   e.currentTarget.setPointerCapture(e.pointerId);select(j);
   drag.current={x:e.clientX,y:e.clientY,dx:v.x,dy:v.y,scale:1000/e.currentTarget.parentElement!.clientWidth,j};
 }} onPointerMove={e=>{
   const d=drag.current;if(!d||d.j!==j)return;
   change(j,{x:d.dx+(e.clientX-d.x)*d.scale,y:d.dy+(e.clientY-d.y)*d.scale})
 }} onLostPointerCapture={()=>drag.current=null}/>
 })}
 </div>
 <div className="row"><button onClick={()=>shuffle()}>随机排版</button><button onClick={()=>trim(start+i)}>裁切</button><button onClick={()=>shuffle(true)}>重置本页</button></div>
 <details key={active.id} className="photoTools" onToggle={e=>{if(!e.currentTarget.open)toggle(false)}}>
 <summary>编辑所选照片</summary>
 <textarea aria-label="照片说明" maxLength={80} value={active.text} onChange={e=>update({...book,pages:book.pages.map((p,k)=>k===at?{...p,text:e.target.value}:p)})}/>
 <div className="row"><button disabled={!options.length} onClick={()=>toggle(!menu)}>换图</button>
 <button disabled={book.pages.length===1} onClick={()=>{toggle(false);update({...book,pages:book.pages.filter((_,k)=>k!==at)})}}>移除</button></div>
 {menu&&<div className="wall">{options.map(r=><button key={r.id} onClick={()=>changePhoto(r.id)}><img src={r.url} alt={r.date}/></button>)}</div>}
 </details>
 <label>大小<input type="range" min=".4" max="1.32" step=".01" value={pos.size} onChange={e=>change(i,{size:+e.target.value})}/></label>
 <label>旋转<input type="range" min="-24" max="24" value={pos.angle} onChange={e=>change(i,{angle:+e.target.value})}/></label>
 </div>
}

export function Canvas({photos,close}:{photos:Entry[];close:()=>void}){
 const base=useRef<Draft|undefined>(undefined);
 const [book,set]=useState<Draft>(),[busy,wait]=useState(true),[error,fail]=useState("");
 const [mode,view]=useState<"read"|"edit">("read");
 const [slot,replace]=useState(-1),[trim,crop]=useState(-1);
 const [dirty,mark]=useState(false);
 const index=useMemo(()=>new Map(photos.map(p=>[p.id,p])),[photos]);
 const pages:Page[]=book?.pages??photos.map(p=>({id:p.id,text:""}));
 const theme=themeFor(book?.template);
 const groups=sheets(pages,theme);
 const title=book?.title||"我们的日子";
 async function run(action:()=>Promise<void>){
  wait(true);fail("");
  try{await action()}catch(e){fail(e instanceof Error?e.message:"暂时无法生成相册")}finally{wait(false)}
 }
 function go(m:typeof mode){replace(-1);view(m);window.scrollTo(0,0)}
 useEffect(()=>{run(async()=>{
  const draft=await (await request("/canvas")).json();
  if(draft){base.current=draft;set(draft)}else await generate()
 })},[]);
 function update(next:Draft){set(next);mark(true)}
 function modify(i:number,p:Page){if(book)update({...book,pages:pages.map((v,k)=>i===k?p:v)})}
 async function persist(draft:Draft){
  const saved=await(await request("/canvas","PATCH",{...draft,template:theme.id,previous:base.current})).json();
  base.current=saved;set(saved);mark(false);go("read")
 }
 async function generate(){
  const draft=await(await request("/canvas/generate","POST")).json();
  base.current=draft;set(draft);mark(false);go("read")
 }
 const current=groups.find(g=>g.includes(pages[trim]));
 const box=current&&slots(theme,current.length,current[0].layout)[current.indexOf(pages[trim])];
 return <section className="studio">
 <div className="albumBar">
  <button disabled={busy} aria-label="返回" onClick={()=>{if(mode==="edit"){go("read");return}if(!dirty||confirm("放弃未保存的更改？"))close()}}><ArrowLeft size={21}/></button>
  <strong>{theme.name}</strong>
  {book&&<>
   {mode==="read"&&<button disabled={busy} onClick={()=>go("edit")}>编辑</button>}
   {book&&(mode==="edit"||dirty?<button disabled={busy||!title.trim()||!book.title.trim()} className="primary" onClick={()=>run(()=>persist(book))}>保存</button>:
   <button className="primary" disabled={busy} onClick={()=>run(async()=>{const saved=await(await request("/canvas")).json();if(!saved||JSON.stringify(saved)!==JSON.stringify(book))throw Error("草稿或照片已更改，请重新打开相册");await exportBook(book,theme,index)})}>导出 PDF</button>)}</>}
 </div>
 {busy&&<p role="status">正在整理相册…</p>}
 {error&&<p role="alert">{error}</p>}
 {!busy&&!book&&<button onClick={()=>run(generate)}>重试</button>}
 {book&&<div className="bookThemes" role="group" aria-label="整本主题">
 {themes.map(t=><button key={t.id} disabled={busy} aria-pressed={theme.id===t.id} onClick={()=>update({...book,template:t.id})}>
 <Sheet theme={t} parts={groups[0]} index={index} title={title} n={0} small/>{t.name}</button>)}
 </div>}
 {mode==="read"&&book&&<>
 {[groups[0],...groups].map((parts,n)=><figure key={n}><Sheet {...{theme,parts,index,title,n}}/><figcaption>{n?n+" / "+groups.length:"封面"}</figcaption></figure>)}
 <button disabled={busy} onClick={()=>confirm("制作完成后会替换当前草稿，继续吗？")&&run(generate)}>重新制作</button></>}
 {mode==="edit"&&book&&<>
 <input aria-label="相册标题" value={book.title} maxLength={24} onChange={e=>update({...book,title:e.target.value})}/>
 <Board {...{book,theme,index,update,trim:crop}}/>
 {pages.length<60&&photos.some(r=>book.versions[r.id]&&!pages.some(p=>p.id===r.id))&&<>
 <button disabled={busy} onClick={()=>replace(slot===-2?-1:-2)}>添加照片</button>
 {slot===-2&&<div className="wall">{photos.filter(r=>book.versions[r.id]&&!pages.some(p=>p.id===r.id)).map(r=>
  <button key={r.id} onClick={()=>{update({...book,pages:[...pages,{id:r.id,unit:r.date,text:r.caption.slice(0,80)}]});replace(-1)}}><img src={r.url} alt={r.date}/></button>)}</div>}
 </>}
 {box&&trim>=0&&<Trim url={index.get(pages[trim].id)!.url} initial={pages[trim].crop} ratio={box[2]/box[3]} end={a=>{if(a)modify(trim,{...pages[trim],crop:a});crop(-1)}}/>}
 </>}
 </section>
}