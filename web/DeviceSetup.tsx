import React, {useState} from "react";
import {request} from "./api";
import "./setup.css";

type Settings = {endpoint:string;model:string;photos:boolean};

export function DeviceSetup({done, configured, back}:{
  done:()=>void; configured:boolean; back:()=>void
}){
  const [settings,setSettings]=useState<Settings>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");

  async function run(task:()=>Promise<void>){
    setBusy(true);
    setError("");
    try{await task()}
    catch(e){setError(e instanceof Error?e.message:"暂时无法连接设备")}
    finally{setBusy(false)}
  }

  function save(event:React.FormEvent<HTMLFormElement>){
    event.preventDefault();
    const fields=new FormData(event.currentTarget);
    void run(async()=>{
      await request("/setup/model","POST",{
        endpoint:fields.get("endpoint"), model:fields.get("model"), key:fields.get("key"),
        consent:fields.has("consent"), photos:fields.has("photos")
      });
      done();
    });
  }

  return <section className="pairing setup">
    {!settings ? <>
      <img src="/cats/1.svg" alt=""/>
      <h2>{configured?"模型设置":"欢迎使用拾光"}</h2>
      <p>先连接模型，再用两个微信分别扫码。<br/>各自聊天，一起回看。</p>
      <p>请准备设备卡上的管理员密码。</p>
      <button className="primary" disabled={busy} onClick={()=>run(async()=>{
        setSettings(await (await request("/setup/model")).json());
      })}>{configured?"更换配置":"开始设置"}</button>
    </> : <>
      <small>1 / 2</small>
      <h2>连接模型</h2>
      <form onSubmit={save}>
        <label>OpenAI 兼容服务地址<input type="url" required name="endpoint" defaultValue={settings.endpoint} placeholder="https://example.com/v1"/></label>
        <label>模型名称<input required name="model" defaultValue={settings.model} placeholder="支持工具调用的模型"/></label>
        <label>API Key<input type="password" required name="key" autoComplete="new-password" placeholder={configured?"请重新输入密钥":"服务商提供的密钥"}/></label>
        <label className="choice"><input type="checkbox" name="consent" required/>同意将双方的文字、语音和回忆交给该服务处理，费用由服务商收取。</label>
        <label className="choice"><input type="checkbox" name="photos" defaultChecked={settings.photos}/>同时发送照片预览图用于识别</label>
        <button className="primary" disabled={busy}>{busy?"正在测试连接…":"测试并保存"}</button>
      </form>
    </>}
    {!configured&&!settings&&<div><a className="modelLink" href="/setup/backup" download>下载回忆备份</a></div>}
    {error&&<p role="alert">{error}</p>}
    {configured&&<button disabled={busy} onClick={back}>返回两人空间</button>}
  </section>
}
