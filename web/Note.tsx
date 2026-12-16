import React,{useEffect,useRef,useState} from "react";
import {Swiper,SwiperSlide} from "swiper/react";
import {Zoom,Keyboard} from "swiper/modules";
import type {Swiper as Slider} from "swiper";
import "swiper/css";
import "swiper/css/zoom";
import WaveSurfer from "wavesurfer.js";
import {Play,Pause,ChevronLeft,ChevronRight} from "lucide-react";
import type {Entry} from "./model";
import "./note.css";

import {Cat,paper} from "./Cat";

function Quote({row,active}:{row:Entry;active:boolean}){
 const text=row.transcript||row.note||row.caption;
 return <section className="catNote" style={{background:paper(row.id)}}>
  <Cat id={row.id}/>
  {text&&<p>{text}</p>}
  {row.kind==="audio"&&(active?<Voice key={row.id} row={row}/>:<div style={{height:53}}/>)}
 </section>
}
function clock(seconds:number){
 return Math.floor(seconds/60)+":"+String(Math.floor(seconds%60)).padStart(2,"0")
}
function Voice({row}:{row:Entry}){
 const host=useRef<HTMLDivElement>(null),player=useRef<WaveSurfer|null>(null);
 const [playing,play]=useState(false),[time,tick]=useState(0),[duration,ready]=useState(0),[error,fail]=useState(false);
 useEffect(()=>{
  if(!row.url)return;
  const wave=WaveSurfer.create({container:host.current!,height:24,normalize:true,barWidth:2,barGap:2,barRadius:2,waveColor:"#adc9d4",progressColor:"#23586e",cursorWidth:0,dragToSeek:true});
  player.current=wave;
  wave.on("ready",ready);wave.on("timeupdate",tick);
  wave.on("play",()=>play(true));wave.on("pause",()=>play(false));
  wave.on("error",()=>fail(true));
  const abort=new AbortController();
  async function load(){
   const res=await fetch(row.url,{signal:abort.signal});
   if(!res.ok)throw Error();
   const audio=await new OfflineAudioContext(1,1,16000).decodeAudioData(await res.arrayBuffer());
   if(!abort.signal.aborted)await wave.load(row.url,[audio.getChannelData(0)],audio.duration)
  }
  load().catch(()=>{if(!abort.signal.aborted)fail(true)});
  return ()=>{abort.abort();wave.destroy();player.current=null}
 },[row.url]);
 return <div className="voiceLine swiper-no-swiping">
 {error||!row.url?<a href={row.original||row.url} download>暂时无法播放，保存原声</a>:<>
 <button disabled={!duration} aria-label={playing?"暂停":"播放语音"} onClick={()=>player.current?.playPause().catch(()=>fail(true))}>
 {playing?<Pause fill="currentColor"/>:<Play fill="currentColor"/>}</button>
 <div className="waveHost" ref={host} tabIndex={0} role="slider" aria-label="语音进度" aria-valuemin={0} aria-valuemax={duration} aria-valuenow={time}
 onKeyDown={e=>{if(["ArrowLeft","ArrowRight"].includes(e.key)){e.stopPropagation();e.preventDefault();player.current?.skip(e.key==="ArrowLeft"?-5:5)}}}/>
 <time>{duration?clock(time||duration):"加载中"}</time></>}
 </div>
}
export function Note({items,at,change,body}:{items:Entry[];at:number;change:(i:number)=>void;body:string}){
 const slider=useRef<Slider|null>(null);
 const row=items[at];
 const original=(r:Entry)=>r.transcript||r.note||(body&&r.kind==="image"?"":r.caption);
 const extra=[...new Set([row.note,row.transcript,row.kind==="image"?"":row.caption].filter(t=>t&&t!==body&&t!==original(row)))];
 const visible=original(row);
 return <article className="notePage">
 <div className="noteMedia">
 <Swiper autoHeight modules={[Zoom,Keyboard]} zoom keyboard={{enabled:true}} initialSlide={at} onSwiper={s=>slider.current=s}
 onSlideChange={s=>change(s.activeIndex)} speed={matchMedia("(prefers-reduced-motion: reduce)").matches?0:260} spaceBetween={12}>
 {items.map((r,i)=><SwiperSlide key={r.id}>
 {Math.abs(i-at)<=1&&(r.kind==="image"?<div className="swiper-zoom-container"><img src={r.url} alt={r.caption||"照片"}/></div>:
 <Quote row={r} active={i===at}/>)}
 </SwiperSlide>)}
 </Swiper>
 {items.length>1&&<><span className="noteCount">{at+1} / {items.length}</span>
 <button className="noteArrow previous" aria-label="上一条" disabled={!at} onClick={()=>slider.current?.slidePrev()}><ChevronLeft/></button>
 <button className="noteArrow next" aria-label="下一条" disabled={at===items.length-1} onClick={()=>slider.current?.slideNext()}><ChevronRight/></button></>}
 </div>
 {items.length>1&&<div className="noteDots">{items.map((r,i)=>Math.abs(i-at)<4&&<button key={r.id} aria-label={"第"+(i+1)+"条"} aria-current={i===at} onClick={()=>slider.current?.slideTo(i)}/>)}</div>}

 <div className="noteCopy">
 {row.kind==="image"&&<Cat id={row.id}/>}
 {body&&(row.kind==="image"||visible!==body)&&<p>{body}</p>}
 {visible&&!body.includes(visible)&&row.kind==="image"&&<p>{visible}</p>}
 {extra.map(t=><p key={t}>{t}</p>)}
 </div>
 </article>
}
