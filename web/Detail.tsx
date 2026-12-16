import {detailSlides} from "./model";
import {Note} from "./Note";
import Lightbox from "yet-another-react-lightbox";
import Inline from "yet-another-react-lightbox/plugins/inline";
import Zoom from "yet-another-react-lightbox/plugins/zoom";
import Thumbnails from "yet-another-react-lightbox/plugins/thumbnails";
import "yet-another-react-lightbox/styles.css";
import "yet-another-react-lightbox/plugins/thumbnails.css";
import React,{useRef,useState,useEffect} from "react";
import {ChevronLeft,Share2,PencilLine,Copy,Download} from "lucide-react";
import {moveLayer,originTransform,reduced} from "./motion";
import type {Entry} from "./model";

export function Detail({body,items:records,initial,edit,close,album,source}:{body:string;source:HTMLElement|null;items:Entry[];initial:string;edit:(r:Entry)=>void;close:()=>void;album:boolean}){
 const items=album?records:detailSlides(records,body);
 const prose=records.find(r=>!items.includes(r));
 const ref=useRef<HTMLDialogElement>(null);

 const [at,set]=useState(Math.max(0,items.findIndex(r=>r.id===initial)));
 const [menu,toggle]=useState(false),[notice,say]=useState("");
 const current=items[at];
 const slides=React.useMemo(()=>album?items.map(r=>({src:r.url,alt:r.date})):[],[album,items]);
 const leaving=useRef(false);
 const dismiss=()=>{
  if(leaving.current)return;
  if(history.state?.journalDetail)history.back();
  else finish()
 };
 function finish(){
  const el=ref.current;
  if(!el||leaving.current)return;
  leaving.current=true;
  const from=getComputedStyle(el).transform;
  el.getAnimations().forEach(a=>a.cancel());
  el.style.transform="";
  const end=originTransform(el,source);
  const exit=moveLayer(el,[{opacity:1,transform:from},{opacity:.08,transform:end}],155,"cubic-bezier(.42,0,.9,.55)");
  function done(){
   el!.close();
   if(source?.isConnected)source.focus({preventScroll:true});
   close()
  }
  if(exit)exit.finished.then(done,done);else done()
 }
 React.useLayoutEffect(()=>{
   const el=ref.current!;
   el.showModal();

   const from=originTransform(el,source);
   moveLayer(el,[{transform:from,opacity:.35},{transform:"none",opacity:1}],200);
   history.pushState({journalDetail:true},"");
   const back=()=>finish();
   window.addEventListener("popstate",back);
   return ()=>{
    window.removeEventListener("popstate",back);
    if(history.state?.journalDetail)history.back()
   }
 },[]);
 useEffect(()=>{
   const el=ref.current!;
   let start:Touch|undefined;
   let distance=0;
   function begin(e:TouchEvent){
     const node=e.target as HTMLElement;
     if(e.touches.length!==1||!node.closest(".detailTop")||node.closest("button")||node.closest(".detailBody")?.scrollTop)return;
     start=e.touches[0];distance=0
   }
   function drag(e:TouchEvent){
     if(!start||e.touches.length!==1)return;
     const dx=e.touches[0].clientX-start.clientX,dy=e.touches[0].clientY-start.clientY;
     if(!distance&&Math.abs(dx)>8&&Math.abs(dx)>Math.abs(dy)){start=undefined;return}
     if(!distance&&dy<8)return;
     if(e.cancelable)e.preventDefault();
     distance=Math.max(0,dy);
     if(!reduced())el.style.transform="translateY("+distance*.68+"px) scale("+(1-Math.min(.14,distance/1600))+")";
   }
   function release(e:TouchEvent){
     start=undefined;
     if(distance>Math.min(116,el.clientHeight*.15)&&e.type==="touchend")dismiss();
     else if(distance){moveLayer(el,[{transform:el.style.transform},{transform:"none"}],160);el.style.transform=""}
     distance=0
   }
   el.addEventListener("touchstart",begin,{passive:true});
   el.addEventListener("touchmove",drag,{passive:false});
   el.addEventListener("touchend",release);el.addEventListener("touchcancel",release);
   return ()=>{el.removeEventListener("touchstart",begin);el.removeEventListener("touchmove",drag);el.removeEventListener("touchend",release);el.removeEventListener("touchcancel",release)}
 },[]);
 useEffect(()=>{
   toggle(false);say("");
   ref.current?.querySelectorAll("audio").forEach(a=>a.pause());
 },[at]);
 const words=(r:Entry)=>!album&&body&&r.kind==="image"?body:[...new Set([r.caption,r.note,r.transcript].filter(Boolean))].join("\n");
 async function share(){
  try{
   if(!navigator.share){toggle(!menu);return}
   const data:ShareData={title:"拾光",text:words(current)||current.date};
   if(current.url){
    const res=await fetch(current.url);if(!res.ok)throw Error();
    const blob=await res.blob();
    const files=[new File([blob],current.date+(current.kind==="image"?".jpg":".mp3"),{type:blob.type})];
    if(!navigator.canShare?.({files})){toggle(true);return}
    data.files=files
   }
   await navigator.share(data)
  }catch(e){if((e as Error).name!=="AbortError")toggle(true)}
 }
 if(!current)return null;
 return <dialog className={"detailPage "+(album?"cinema":"journal")} aria-label="回忆详情" ref={ref} onCancel={e=>{e.preventDefault();if(menu)toggle(false);else dismiss()}}
 >
 <div className="detailTop"><button aria-label="返回" onClick={dismiss}><ChevronLeft/></button>
 <div className="byline"><b>{current.author}</b><time>{current.date.replaceAll("-"," · ")}</time></div>
 <button aria-label="管理记录" onClick={()=>edit(prose||current)}><PencilLine size={19}/></button>
 <button aria-label="分享" aria-expanded={menu} onClick={share}><Share2 size={20}/></button></div>
 {menu&&<div className="shareTray">
 {words(current)&&<button onClick={async()=>{try{await navigator.clipboard.writeText(words(current));say("已复制")}catch{say("请长按选中文字复制")}}}><Copy size={16}/>复制文字</button>}
 {current.url&&<a href={current.original||current.url} download><Download size={16}/>保存{current.kind==="image"?"照片":"语音"}</a>}
 <span role="status">{notice}</span></div>}
 {album?<Lightbox plugins={items.length>1?[Inline,Zoom,Thumbnails]:[Inline,Zoom]}
  slides={slides} index={at}
  on={{view:({index})=>{set(index);toggle(false)}}}
  inline={{style:{width:"100%",flex:1,minHeight:0}}}
  carousel={{finite:true,padding:0,spacing:12}}
  toolbar={{buttons:current.kind==="image"?["zoom"]:[]}}
  thumbnails={{width:52,height:62,gap:6,padding:0,borderRadius:6,imageFit:"cover"}}
  labels={{Previous:"上一张",Next:"下一张","Zoom in":"放大","Zoom out":"缩小"}}
  zoom={{maxZoomPixelRatio:3}} controller={{closeOnPullDown:false}}
 />:<Note items={items} at={at} change={set} body={body}/>}
 </dialog>
}
