import * as Menu from "@radix-ui/react-dropdown-menu";
import {Cat,paper} from "./Cat";
import React,{useState,useEffect} from "react";
import {AudioLines,Layers,ChevronDown,Check} from "lucide-react";
import {request} from "./api";
import {timelineDays,type Entry,type Day} from "./model";

type Props={rows:Entry[];pending?:boolean;open:(row:Entry,sources:string[],body:string)=>void};

function Frame({rows,open,text,day,pending}:{text:string;day:string;pending?:boolean}&Props){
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
 return <button style={photo?undefined:{background:paper(first.id)}} ref={ref} className={"moment "+(photo?"print":"paper")+(pending?" pending":"")}
    aria-label={text||"查看照片"} onClick={()=>open(first,rows.map(r=>r.id),text)}>
   {photo&&<img loading="lazy" src={photo.url} width={photo.width} height={photo.height} alt=""/>}
   <span className="stamp"><time dateTime={day}>{day.slice(5).replace("-"," / ")}</time>
   {voice&&<AudioLines size={15}/>}{rows.length>1&&<Layers size={14}/>}</span>
   {text&&<span className="passage">{text}</span>}{pending&&<span className="pendingLabel"><i/>正在整理</span>}
   <span className="credit"><Cat id={first.id}/>
     <span>{[...new Set(rows.map(r=>r.author))].join(" · ")}</span>

   </span>
 </button>
}

export function Library({rows,open}:Props){
 function jump(year:string){
   document.getElementById("diary-"+year)?.scrollIntoView({block:"start",behavior:"instant"});
 }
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
     jump(row.date.slice(0,4));
     open(rows.find(r=>memory.sources.includes(r.id)&&r.kind==="image")??row,memory.sources,memory.text);
   }
 },[days,rows,open]);

 const index=new Map(rows.map(r=>[r.id,r]));
 const resolve=(ids:string[])=>ids.flatMap(id=>index.get(id)??[]);
 const ordered=timelineDays(rows,days??[]);
 const sections=new Map<string,typeof ordered>();
 for(const day of ordered){
   const year=day.date.slice(0,4);
   if(!sections.has(year))sections.set(year,[]);
   sections.get(year)!.push(day);
 }
 const years=[...sections.keys()];
 return <>
 {error&&<p>暂时无法同步整理结果。</p>}
 {!!years.length&&<article className="diary">
   {years.map(year=><div key={year} id={"diary-"+year} className="diaryYear">
    <div className="yearDivider">
     {years.length===1?<strong>{year}</strong>:<Menu.Root modal={false}>
      <Menu.Trigger className="yearTrigger" aria-label={year+" 年，跳转年份"}>
       {year}<ChevronDown size={15} aria-hidden="true"/>
      </Menu.Trigger>
      <Menu.Portal>
       <Menu.Content className="yearMenu" align="start" sideOffset={5} collisionPadding={12}
        onCloseAutoFocus={e=>e.preventDefault()}>
        <Menu.RadioGroup value={year} onValueChange={next=>{
          jump(next);
          document.querySelector<HTMLButtonElement>("#diary-"+next+" .yearTrigger")?.focus({preventScroll:true});
        }}>
         {years.map(y=><Menu.RadioItem className="yearChoice" key={y} value={y}>
          {y} 年<Menu.ItemIndicator><Check size={16} strokeWidth={2.4}/></Menu.ItemIndicator>
         </Menu.RadioItem>)}
        </Menu.RadioGroup>
       </Menu.Content>
      </Menu.Portal>
     </Menu.Root>}
    </div>
    <div className="masonry">
    {sections.get(year)!.map(({date,memories})=>
     <React.Fragment key={date}>
      {memories.map(m=><Frame day={date} key={m.id} rows={resolve(m.sources)} text={m.text} pending={m.pending} open={open}/>)}
     </React.Fragment>)}
    </div>
   </div>)}
 </article>}
 </>
}
