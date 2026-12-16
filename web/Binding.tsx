import {DeviceSetup} from "./DeviceSetup";
import React,{useEffect,useRef,useState} from "react";
import {ScanLine, UsersRound} from "lucide-react";
import {Modal} from "./Reader";
import {readOnly,request} from "./api";

type Member={member?:string;label:string;role:string;identified:boolean;online:boolean;slot:number};
type Scan={id:string;qr:string;verify:boolean;wrong:boolean};

export function Binding(){
 const [capacity,setCapacity]=useState(2);
 async function resize(){
   const value=prompt("设置成员名额",String(capacity+1));
   if(!value)return;
   setBusy(true);
   try{
     setCapacity(await (await request("/binding/capacity","POST",{capacity:Number(value)})).json());
     setNote("");
   }catch(e){setNote(e instanceof Error?e.message:"暂时无法调整。")}
   finally{setBusy(false)}
 }
 const [members,setMembers]=useState<Member[]>([]);
 const [open,setOpen]=useState(!readOnly&&location.hash==="#members");
 const [scan,setScan]=useState<Scan>();
 const [note,setNote]=useState("");
 const [busy,setBusy]=useState(false);
 const [configured,setConfigured]=useState<boolean>();
 const [editing,setEditing]=useState(false);
 useEffect(()=>{
   request("/setup/status").then(r=>r.json()).then(data=>setConfigured(data.configured)).catch(()=>{});
 },[]);
 const [enabled,setEnabled]=useState<number[]>();
 async function preferences(m?:Member){
   setBusy(true);
   try{
     const res=m?await request("/setup/revisit/"+m.slot,"POST",{member:m.member,enabled:!enabled?.includes(m.slot)}):await request("/setup/revisit");
     setEnabled(await res.json());
     setNote("");
   }catch{setNote("无法更新，请重新打开设置。")}
   finally{setBusy(false)}
 }
 const epoch=useRef(0);
 const timer=useRef<number>(0);
 useEffect(()=>{
   let active=true;
   async function refresh(){
     try{
       const rows=await (await request("/binding")).json();
       if(active)setMembers(rows);
       const count=await (await request("/binding/capacity")).json();
       if(active)setCapacity(count);
     }catch{if(active)setNote("暂时无法读取成员。")}
   }
   refresh();
   const tick=window.setInterval(refresh,10000);
   return ()=>{active=false;clearInterval(tick)};
 },[open]);
 function close(){
   setEnabled(undefined);
   setEditing(false);
   epoch.current++;
   clearTimeout(timer.current);
   if(scan)void request("/binding/pending/"+scan.id,"DELETE").catch(()=>{});
   setScan(undefined);setBusy(false);setOpen(false);setNote("");
 }
 async function connect(current?:Scan,code=""){
   const n=epoch.current;
   setBusy(true);
   setNote("");
   try{
     const res=await request(current?"/binding/poll":"/binding/start","POST",current?{id:current.id,code}:undefined);
     const result=await res.json();
     if(n!==epoch.current){
       if(result.id)void request("/binding/pending/"+result.id,"DELETE").catch(()=>{});
       return;
     }
     if(result.done){
       setScan(undefined);
       setMembers(result.members);
       setNote(result.duplicate?"这个微信已加入，请换一个微信扫码。":"微信已绑定。");
     }else{
       setScan(result);
       if(!result.verify)timer.current=window.setTimeout(()=>connect(result),2000);
     }
   }catch(e){
     if(n===epoch.current){setNote(e instanceof Error?e.message:"连接失败，请重试。");setScan(undefined)}
   }finally{if(n===epoch.current)setBusy(false)}
 }
 async function remove(member:Member){
   if(!confirm("解除"+member.label+"的微信绑定？已保存的回忆会保留。"))return;
   setBusy(true);
   setEnabled(undefined);
   try{setMembers(await(await request("/binding/member/"+member.slot,"DELETE")).json());setNote("已解除绑定。")}
   catch{setNote("暂时无法解除绑定，请重试。")}
   finally{setBusy(false)}
 }
 return <>
  <button className="pair" onClick={()=>setOpen(true)}>
    {members.length?<UsersRound size={18}/>:<ScanLine size={18}/>}
    <span>{!readOnly&&configured===false?"设置拾光":members.length<capacity?"扫码绑定":members.filter(m=>m.identified).map(m=>m.label).join(" · ")||"空间成员"}</span>
  </button>
  {open&&<Modal close={close}>
   {(!readOnly&&configured===false)||editing?<DeviceSetup configured={!!configured} back={()=>setEditing(false)}
     done={()=>{setConfigured(true);setEditing(false);setNote("模型已连接。")}}/>:
   <section className="pairing">
    {!scan&&<small>{members.length} / {capacity} 人</small>}
    <h2>{scan?"用微信扫一扫" :"空间成员"}</h2>
    <p>加入后，所有成员都能在微信查看已有和今后的回忆。</p>
    {note&&<p role="status">{note}</p>}
    {scan?scan.verify?
      <form onSubmit={e=>{e.preventDefault();const input=e.currentTarget.elements.namedItem("code") as HTMLInputElement;connect(scan,input.value);input.value=""}}>
        <label>{scan.wrong?"请重新输入微信显示的数字":"输入微信显示的数字"}<input name="code" inputMode="numeric" maxLength={16} required/></label>
        <button className="primary" disabled={busy}>确认</button>
      </form>:
      <><img src={scan.qr} alt="微信绑定二维码"/><p>请在手机上确认，只向准备加入的家人展示此码。</p></>:
      <>
       {members.map(m=><div key={m.slot} className="row"><span>{m.label}{m.role?" · "+m.role:""} · {m.online?"已连接":"未连接"}</span>{!readOnly&&<button disabled={busy} onClick={()=>remove(m)}>解绑</button>}</div>)}
       {members.some(m=>!m.identified)&&<p>以后怎么称呼你？在刚绑定的微信里，直接发昵称或语音给拾光就好。</p>}
       {members.length<capacity&&<button className="primary" disabled={busy} onClick={()=>connect()}>{busy?"正在连接微信…":members.length?"邀请家人":"生成微信绑定码"}</button>}
       {members.length>=capacity&&<p>成员已满，管理员可增加名额。</p>}
       {readOnly ? (members.length>=capacity&&<a className="modelLink" href={"https://"+location.hostname+":8766/#members"}>管理成员名额</a>) : <>
       <button className="modelLink" disabled={busy} onClick={resize}>调整成员名额</button>
       {configured&&<div><a className="modelLink" href="/setup/backup" download>下载回忆备份</a></div>}
       {configured&&members.length>0&&<div>
        {enabled?<><p>仅在晚上 7 至 9 点，每人至少间隔 7 天。</p>
          {members.map(m=><label className="row" key={m.slot}>{m.label} · 主动回忆<input type="checkbox" checked={enabled.includes(m.slot)} disabled={busy} onChange={()=>preferences(m)}/></label>)}</>
          :<button className="modelLink" disabled={busy} onClick={()=>preferences()}>主动回忆</button>}
       </div>}
       {configured&&<button className="modelLink" disabled={busy} onClick={()=>setEditing(true)}>模型设置</button>}
       </>}
      </>}
   </section>}
  </Modal>}
 </>
}
