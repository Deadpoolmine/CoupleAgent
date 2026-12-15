import React from "react";
import {names} from "./catNames";
const assigned=new Map<string,number>();
const deck:number[]=[];
function draw(key:string){
 if(!assigned.has(key)){
  if(!deck.length){
   names.forEach((_,i)=>deck.push(i));
   for(let i=deck.length-1;i>0;i--){
    const j=Math.floor(Math.random()*(i+1));
    [deck[i],deck[j]]=[deck[j],deck[i]]
   }
  }
  assigned.set(key,deck.pop()!)
 }
 return assigned.get(key)!
}
export function Cat({id,icon}:{id?:string;icon?:string}){
 const n=icon||draw(id||"brand");
 return <img className="kitty" alt="" aria-hidden="true" title={typeof n==="number"?names[n]:undefined} src={"/cats/"+n+".svg"}/>
}
export function paper(id:string){
 return ["#fef4e7","#edf5ef","#f9eff3","#eaf5fa","#f2effa"][draw(id)%5]
}
