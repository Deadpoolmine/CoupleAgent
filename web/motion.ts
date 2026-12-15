export const reduced=()=>matchMedia("(prefers-reduced-motion: reduce)").matches;
const arrive="cubic-bezier(.18,.78,.22,1)";
export function moveLayer(el:HTMLElement,frames:Keyframe[],duration:number,easing=arrive){
 if(reduced()||!el.animate)return;
 return el.animate(frames,{duration,easing})
}
export function originTransform(el:HTMLElement,source:HTMLElement|null){
 if(!source?.isConnected)return "translateY(32px) scale(.96)";
 const a=source.getBoundingClientRect(),b=el.getBoundingClientRect();
 if(!a.width||a.bottom<0||a.top>innerHeight)return "translateY(32px) scale(.96)";
 const dx=a.left+a.width/2-b.left-b.width/2,dy=a.top+a.height/2-b.top-b.height/2;
 return "translate("+dx+"px,"+dy+"px) scale("+Math.min(.94,Math.max(.18,Math.min(a.width/b.width,a.height/b.height)))+")"
}
export function switchPanel(el:HTMLElement|null,dir:number){
 if(!el)return;
 el.getAnimations().forEach(a=>a.cancel());
 moveLayer(el,[{transform:"translateX("+dir*24+"px)",opacity:.28},{transform:"none",opacity:1}],180)
}