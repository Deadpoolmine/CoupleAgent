import {Cat,paper} from "./Cat";
import React,{useState,useEffect} from "react";
import {AudioLines,Layers} from "lucide-react";
import {request} from "./api";
import {timelineDays,type Entry,type Day} from "./model";

type Props={rows:Entry[];open:(row:Entry,sources:string[],body:string)=>void};

function Frame({rows,open,text,day}:{text:string;day:string}&Props){
 const ref=React.useRef<HTMLButtonElement>(null);
 React.useLayoutEffect(()=>{
   const el=ref.current;
   if(!el)return;
   const observer=new ResizeObserver(()=>{
     if(!el.offsetHeight)return;
     el.style.gridRowEnd="span "+Math.ceil((el.offsetHeight+16)/2);
   });
   observer.observe(el);
   return ()=>observer.disconnect();
 },[]);
 const photo=rows.find(r=>r.kind==="image");
 const voice=rows.some(r=>r.kind==="audio");
 const first=photo||rows[0];
 if(!first)return null;
 return <button style={photo?undefined:{background:paper(first.id)}} ref={ref} className={"moment "+(photo?"print":"paper")}
    aria-label={text||"查看照片"} onClick={()=>open(first,rows.map(r=>r.id),text)}>
   {photo&&<img loading="lazy" src={photo.url} alt=""/>}
   <span className="stamp"><time dateTime={day}>{day.slice(5).replace("-"," / ")}</time>
   {voice&&<AudioLines size={15}/>}{rows.length>1&&<Layers size={14}/>}</span>
   {text&&<span className="passage">{text}</span>}
   <span className="credit"><Cat id={first.id}/>
     <span>{[...new Set(rows.map(r=>r.author))].join(" · ")}</span>

   </span>
 </button>
}

export function Library({rows,open}:Props){
 const [year,pickYear]=useState("");
 const [days,setDays]=useState<Day[]|null>(null);
 const [error,fail]=useState(false);
 const version=rows.map(r=>r.id+r.version).join(",");
 useEffect(()=>{
   let active=true;
   async function refresh(){
     try{
       const data=await (await request("/timeline")).json();
       if(active){setDays(data);fail(false)}
     }catch{if(active)fail(true)}
   }
   refresh();
   const timer=window.setInterval(refresh,8000);
   return ()=>{active=false;clearInterval(timer)};
 },[version]);
 useEffect(()=>{
   if(!days||!rows.length||!location.hash.startsWith("#memory="))return;
   const key=new URLSearchParams(location.hash.slice(1)).get("memory");
   const memory=days.flatMap(d=>d.memories).find(m=>m.id===key);
   const row=rows.find(r=>r.id===memory?.sources[0]);
   history.replaceState(null,"",location.pathname);
   if(row&&memory){
     pickYear(row.date.slice(0,4));
     open(rows.find(r=>memory.sources.includes(r.id)&&r.kind==="image")??row,memory.sources,memory.text);
   }
 },[days,rows,open]);
 if(!days&&!error)return null;
 const index=new Map(rows.map(r=>[r.id,r]));
 const resolve=(ids:string[])=>ids.flatMap(id=>index.get(id)??[]);
 const ordered=timelineDays(rows,days??[]);
 const years=[...new Set(ordered.map(d=>d.date.slice(0,4)))];
 const active=years.includes(year)?year:years[0];
 return <>
 {error&&<p>暂时无法读取回忆。</p>}
 {!!active&&<article className="diary">
   <div className="yearBar" role="group" aria-label="回忆年份">
    {years.map(y=><button key={y} aria-pressed={active===y} onClick={e=>{pickYear(y);e.currentTarget.closest(".diary")?.scrollIntoView({block:"start",behavior:"instant"})}}>{y}</button>)}

   </div>
   <div className="masonry">
    {ordered.filter(d=>d.date.startsWith(active)).map(({date,photos,memories})=>
     <React.Fragment key={date}>
      {photos.map(p=><Frame day={date} key={p.id} rows={[p]} text={p.caption} open={open}/>)}
      {memories.map(m=><Frame day={date} key={m.id} rows={resolve(m.sources)} text={m.text} open={open}/>)}
     </React.Fragment>)}
   </div>
 </article>}
 </>
}
