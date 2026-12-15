import {jsPDF} from "jspdf";
import {names} from "./catNames";

type Chapter={month:string;text:string;photos:{url:string;date:string}[]};
async function image(url:string){
 const im=new Image();
 im.src=url;
 await im.decode();
 return im
}
export async function storyPdf(overview:string,chapters:Chapter[]){
 const pdf=new jsPDF({format:"a5",unit:"mm"});
 pdf.setProperties({title:"我们的故事"});
 const canvas=document.createElement("canvas");
 canvas.width=1480;canvas.height=2100;
 const c=canvas.getContext("2d")!;
 c.scale(2,2);
 let page=0;
 const font=(size:number,bold=false)=>{c.font=(bold?"600 ":"400 ")+size+'px "Microsoft YaHei", sans-serif'};
 function start(){
  if(page)pdf.addPage("a5","portrait");
  c.fillStyle=page?"#fffdf8":"#f8eedc";c.fillRect(0,0,740,1050);
  c.fillStyle="#45382f";c.textAlign="left"
 }
 function finish(){
  if(page){
   c.fillStyle="#8e7965";font(13);c.fillText("拾光   /   我们的故事",72,995);
   c.fillText(String(page).padStart(2,"0"),636,995)
  }
  pdf.addImage(canvas.toDataURL("image/jpeg",.93),"JPEG",0,0,148,210);
  page++
 }
 start();c.textAlign="center";
 c.drawImage(await image("/cats/book.svg"),274,272,192,178);
 font(58,true);c.fillText("我们的故事",370,560);
 font(19);c.fillText([chapters[0].month,chapters[chapters.length-1].month].join("    —    ").replaceAll("-"," . "),370,630);
 font(18);c.fillText("拾 光",370,938);
 finish();
 const sections:Chapter[]=overview?[{month:"",text:overview,photos:[]},...chapters]:chapters;
 for(const [i,ch] of sections.entries()){
  const title=ch.month?ch.month.slice(0,4)+" 年 "+Number(ch.month.slice(5))+" 月":"序";
  const cat=await image("/cats/"+i%names.length+".svg");
  function heading(){
   start();font(33,true);c.fillText(title,72,108);c.drawImage(cat,590,43,77,72);
   c.fillStyle="#dccfbe";c.fillRect(72,136,596,1);c.fillStyle="#403632";font(21)
  }
  heading();
  let y=193;
  for(let j=0;j<ch.photos.length;j+=4){
   if(j){finish();heading()}
   const group=ch.photos.slice(j,j+4);
   const cols=group.length===1?1:2;
   const w=cols===1?596:290;
   const h=group.length>2?243:365;
   for(const [k,photo] of group.entries()){
    const pic=await image(photo.url);
    const scale=Math.min(w/pic.naturalWidth,h/pic.naturalHeight);
    const width=pic.naturalWidth*scale,height=pic.naturalHeight*scale;
    const x=72+k%cols*(w+16),top=166+Math.floor(k/cols)*(h+54);
    c.drawImage(pic,x+(w-width)/2,top+(h-height)/2,width,height);
    c.fillStyle="#776452";font(14);c.textAlign="center";
    c.fillText(photo.date.replaceAll("-"," . "),x+w/2,top+h+23);
    c.textAlign="left";c.fillStyle="#403632";font(21);
    y=top+h+76
   }
  }
  function line(text:string){
   if(y>939){finish();heading();y=193}
   c.fillText(text,72,y);y+=39
  }
  for(const para of ch.text.split(/\r?\n/)){
   let buffer="";
   for(const char of para){
    if(c.measureText(buffer+char).width>574&&!/^[，。！？、：；”》）]$/.test(char)){line(buffer);buffer=""}
    buffer+=char
   }
   if(buffer)line(buffer);
   y+=12
  }
  finish()
 }
 pdf.save("我们的故事.pdf")
}
