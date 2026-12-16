import {readOnly} from "./api";
import {Cat} from "./Cat";
import React,{useEffect,useState} from "react";
import {request} from "./api";
import type {Entry} from "./model";

type Chapter={month:string;text:string;items:{date:string;text:string;sources:Record<string,number>}[]};
type Book={overview:string;chapters:Chapter[];pending:boolean};
export function Story({rows,open,edit}:{rows:Entry[];open:(r:Entry,ids:string[],body:string)=>void;edit:()=>void}){
 const [printing,print]=useState(false),[pdfError,report]=useState(false);
 const [book,set]=useState<Book>();
 const [error,fail]=useState(false);
 useEffect(()=>{
   let active=true;
   async function refresh(){
     if(document.hidden)return;
     try{
       const data=await(await request("/story")).json();
       if(active){set(data);fail(false)}
     }catch{if(active)fail(true)}
   }
   refresh();
   const interval=setInterval(refresh,8000);
   document.addEventListener("visibilitychange",refresh);
   return ()=>{active=false;clearInterval(interval);document.removeEventListener("visibilitychange",refresh)};
 },[]);
 const index=new Map(rows.map(r=>[r.id,r]));
 const chapters=(book?.chapters??[]).filter(c=>c.items.every(i=>Object.entries(i.sources).every(([id,v])=>index.get(id)?.version===v)));
 function chapterPhotos(ch:Chapter){
   const ids=new Set(ch.items.flatMap(item=>Object.keys(item.sources)));
   return [...ids].map(id=>index.get(id)!).filter(r=>r.kind==="image"&&r.url)
     .sort((a,b)=>a.date.localeCompare(b.date))
 }
 return <div className="life">
  <div className="storyTitle"><h1>我们的故事<Cat id="story"/></h1>
   <button disabled={printing||!chapters.length} onClick={async()=>{
    if(!book)return;
    print(true);report(false);
    try{
     const {storyPdf}=await import("./storyPdf");
     await storyPdf(book.chapters.length===chapters.length?book.overview:"",chapters.map(ch=>({
      month:ch.month,text:ch.text,photos:chapterPhotos(ch).map(({date,url})=>({date,url}))
     })))
    }catch{report(true)}finally{print(false)}
   }}>{printing?"排版中…":"导出 PDF"}</button>
  </div>
  {pdfError&&<p role="alert">故事书导出失败，请刷新后重试。</p>}
  {error&&<p>暂时无法更新故事。</p>}
  {book?.overview&&chapters.length===book.chapters.length&&<p className="opening">{book.overview}</p>}
  {(!book||book.pending)&&!error&&<small>正在整理回忆…</small>}
  {book&&!book.pending&&!chapters.length&&<p>第一段经历整理好后，故事会从这里开始。</p>}
  {chapters.map(ch=>{
    const ids=[...new Set(ch.items.flatMap(i=>Object.keys(i.sources)))];
    const photos=chapterPhotos(ch);
    return <section key={ch.month}>
      <h2><Cat id={ch.month}/>{ch.month.slice(0,4)} 年 {Number(ch.month.slice(5))} 月</h2>
      {!!photos.length&&<div className="storyPhotos">
       {photos.map(photo=><button key={photo.id} onClick={()=>open(photo,ids,ch.text)}>
        <img loading="lazy" src={photo.url} alt={photo.caption||"照片"}/>
        {photos.length>1&&<time dateTime={photo.date}>{photo.date.slice(5).replace("-"," / ")}</time>}
       </button>)}
      </div>}
      <button className="chapterBody" onClick={()=>open(photos[0]||index.get(ids[0])!,ids,ch.text)}>{ch.text}</button>
      <details className="sources"><summary>回看原始记录 · {ids.length}</summary>
       {ids.map(id=>{const r=index.get(id)!;return <button key={id} onClick={()=>open(r,ids,ch.text)}><b>{r.author}</b><span className="clip">{r.note||r.transcript||r.caption||r.date}</span></button>})}
      </details>
    </section>
  })}
  {!readOnly&&<button className="printLink" onClick={edit}>手动编排图文册</button>}
 </div>
}
