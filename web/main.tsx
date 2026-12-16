import {Canvas} from "./Canvas";
import {Story} from "./Story";
import { Library } from "./Day";

import { Binding } from "./Binding";
import {Cat} from "./Cat";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { groups, selected, photoDays, move, type Entry } from "./model";
import { request, download } from "./api";
import { Reader, Modal } from "./Reader";
import "./style.css";
import "@radix-ui/colors/sand.css";
import "@radix-ui/colors/sage.css";
import "@radix-ui/colors/bronze.css";
import "./moments.css";
import {Detail} from "./Detail";
import "./soft.css";
import "./design.css";
import "./motion.css";
import "./gallery.css";
import * as Tabs from "@radix-ui/react-tabs";

const summary = (r: Entry) =>
  r.caption || r.note || r.transcript || r.author + " · " + r.date;
function App() {
  const [data, save] = useState<Entry[]>([]),
    [loading, load] = useState(true);
  const [printing,printMode]=useState(false);
  const [page, change] = useState(location.hash==='#album'?1:location.hash==='#story'?2:0),

    [busy, setBusy] = useState(false);
  const [body,setBody]=useState("");
  const [links,setLinks]=useState<string[]>([]);
  const [edit, setEdit] = useState<Entry>(),
    [detail, open] = useState<Entry>();
  const [picking,pick]=useState(false);
  const [canvas,showCanvas]=useState(false);
  const [ids, setIds] = useState<string[]>([]),
    [title, name] = useState("我们的故事"),
    [preview, see] = useState(false);
  const [from, start] = useState(""),
    [to, end] = useState("");
  const events = groups(data),
    draft = selected(data, ids);
  const days=photoDays(data);
  const years=[...new Set(days.map(([date])=>date.slice(0,4)))];
  const photos=days.flatMap(([,items])=>items);
  const toggle = (id: string) =>
    setIds(ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]);
  const origin=React.useRef<HTMLElement|null>(null);
  const scroll=React.useRef([0,0,0]);
  React.useLayoutEffect(()=>{
    window.scrollTo({top:scroll.current[page],behavior:"instant"});
  },[page]);
  const go = (p: number) => {
    if(p===page)return;
    scroll.current[page]=window.scrollY;
    if(picking||canvas||printing)scroll.current[p]=0;
    history.replaceState(null,"",location.pathname+["","#album","#story"][p]);
    change(p);showCanvas(false);
    printMode(p===2&&picking);
    if(p!==1){pick(false)}
    see(false);
  };
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      alert(String(e));
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    run(async () => {
      save(await (await request("/api")).json());
      load(false);
    });
  }, []);
  useEffect(() => {
    if (loading || busy || edit || detail || preview) return;
    let active = true, syncing = false;
    async function sync() {
      if (document.hidden || syncing) return;
      syncing = true;
      try {
        const next: Entry[] = await (await request("/api")).json();
        if (!active) return;
        save(next);
        setIds(old => old.filter(id => next.some(r => r.id === id)));
      } catch { /* Keep the last snapshot while offline. */ } finally { syncing=false; }
    }
    const timer = window.setInterval(sync, 3000);
    document.addEventListener("visibilitychange", sync);
    return () => {
      active = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", sync);
    };
  }, [loading, busy, edit, detail, preview]);
  async function update(r: Entry, form?: HTMLFormElement) {
    const url = "/api/" + encodeURIComponent(r.id);
    if (form) {
      const fields = new FormData(form);
      const event = fields.get("event") || Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("");
      const caption = fields.get("caption") ?? undefined;
      const note = fields.get("note") ?? undefined;
      const record = await (
        await request(url, "PATCH", { version: r.version, event, caption, note, transcript: fields.get("transcript") ?? undefined })
      ).json();
      save(await (await request("/api")).json());
      if (note && r.note && links.includes(r.id)) setBody(old=>old.replace(r.note,()=>record.note));
      if(detail?.id===r.id) open(record);
    } else {
      if (!confirm("确定删除这条记录？")) return;
      await request(url + "?version=" + r.version, "DELETE");
      save(await (await request("/api")).json());
      setIds(ids.filter((id) => id !== r.id));
      open(undefined);
    }
    setEdit(undefined);
  }
  const empty=(i:number)=>(
<section className="coast"><Cat id={"empty"+i}/>
            <h1>{["我们的时光","我们的相册","我们的故事"][i]}</h1>
            <p>{["在微信里，和拾光说说今天吧。","发给拾光的照片，会在这里相聚。","从第一段回忆开始，故事会慢慢写下去。"][i]}</p>
          </section>
  );
  const exportButton = (
    <button
      disabled={busy || !draft.length || !title.trim()}
      onClick={() => run(() => download(title, draft))}
    >
      导出 PDF
    </button>
  );
  return (
    <Tabs.Root className="journalTabs" value={String(page)} onValueChange={value=>go(Number(value))}>
      <header>
        <b><Cat/>拾光</b>
        <Tabs.List asChild aria-label="拾光导航"><nav>
          {["时光", "相册", "故事"].map((s, i) => (
            <Tabs.Trigger
              key={s}
              value={String(i)}
              className={page === i ? "on" : ""}
            >
              <Cat icon={["clock","camera","book"][i]}/>{s}
            </Tabs.Trigger>
          ))}
        </nav></Tabs.List>
        <Binding />
      </header>
      <main onClickCapture={e=>{
        const button=(e.target as Element).closest<HTMLElement>("button");
        if(button)origin.current=button;
      }} className={["timeline","album","editor"][page]}>
        {loading ? (
          <p>
            {busy ? (
              "正在读取…"
            ) : (
              <button onClick={() => location.reload()}>重新读取</button>
            )}
          </p>
        ) : <>
          <Tabs.Content forceMount value="0">
            {!data.length ? empty(0) :
          <Library rows={data} open={(r,ids,text)=>{setBody(text);setLinks(ids);open(r)}}/>
            }
          </Tabs.Content>
          <Tabs.Content forceMount value="1">
          {canvas ? <Canvas photos={photos} close={()=>showCanvas(false)}/> : (
          <>
            <div className="albumBar">
              {picking?<><button onClick={()=>pick(false)}>取消</button><button className="primary" onClick={()=>go(2)}>返回故事</button></>:<><h1>相册<Cat id="album"/></h1><button className="primary" disabled={!photos.length} onClick={()=>showCanvas(true)}>制作相册</button></>}
            </div>
            {!photos.length&&<p className="empty">还没有照片</p>}
            {years.map(y=><section key={y} className="photoDay">
                <h2>{y}</h2>
                <div className="wall">{photos.filter(r=>r.date.startsWith(y)).map((r,i)=>{
                  const rank=ids.indexOf(r.id);
                  return <button key={r.id} aria-pressed={picking?rank>=0:undefined}
                    onClick={()=>picking?toggle(r.id):open(r)}>
                    <img loading="lazy" src={r.url} alt={r.date+" 照片 "+(i+1)}/><time dateTime={r.date}>{r.date.slice(5).replace("-"," / ")}</time>
                    {(picking)&&<span aria-hidden="true">{rank>=0?rank+1:""}</span>}
                  </button>
                })}</div>
              </section>)}
          </>
          )}
          </Tabs.Content>
          <Tabs.Content forceMount value="2">
          {!data.length ? empty(2) : !printing ? (
          <Story rows={data} open={(r,ids,text)=>{setBody(text);setLinks(ids);open(r)}} edit={()=>{printMode(true);window.scrollTo(0,0)}}/>
        ) : preview ? (
          <>
            <div className="row">
              <button onClick={() => see(false)}>返回编排</button>
              {exportButton}
            </div>
            <div className="story">
              <div className="top">
                <h1>{title}</h1>
              </div>
              <div className="spread">
                {draft.map((r) => (
                  <figure key={r.id}>
                    <Reader items={[r]} story />
                  </figure>
                ))}
              </div>
            </div>
          </>
        ) : (
          <>
            <button onClick={()=>printMode(false)}>‹ 返回故事</button>
            <h1>图文册</h1>
            <label>
              故事标题
              <input value={title} onChange={(e) => name(e.target.value)} />
            </label>
            <div className="row">
              <label>
                从
                <input
                  type="date"
                  value={from}
                  onChange={(e) => start(e.target.value)}
                />
              </label>
              <label>
                到
                <input
                  type="date"
                  value={to}
                  onChange={(e) => end(e.target.value)}
                />
              </label>
            </div>
            <div className="row">
              <button
                onClick={() => {
                  pick(true);
                  go(1);
                }}
              >
                相册选片
              </button>
              <button
                disabled={!!from && !!to && from > to}
                onClick={() =>
                  setIds([
                    ...new Set([
                      ...ids,
                      ...data
                        .filter(
                          (r) =>
                            r.date >= from &&
                            (!to || r.date.slice(0, 10) <= to),
                        )
                        .sort((a, b) => a.date.localeCompare(b.date))
                        .map((r) => r.id),
                    ]),
                  ])
                }
              >
                {from || to ? "添加范围内记录" : "添加全部"}
              </button>
            </div>
            {!!draft.length && (
              <div className="row">
                <button onClick={() => setIds([])}>清空选择</button>
                <button
                  disabled={!title.trim()}
                  onClick={() => {
                    see(true);
                    window.scrollTo(0, 0);
                  }}
                >
                  预览
                </button>
                {exportButton}
              </div>
            )}
            {draft.map((r, i) => (
              <div className="item" key={r.id}>
                {r.kind === "image" && <img src={r.url} alt="" />}
                <div>
                  <span className="clip">{summary(r)}</span>
                  <div className="row">
                    <button
                      disabled={!i}
                      onClick={() => setIds(move(ids, i, 0))}
                    >
                      {i ? "设为封面" : "封面"}
                    </button>
                    <button
                      disabled={!i}
                      onClick={() => setIds(move(ids, i, i - 1))}
                    >
                      上移
                    </button>
                    <button
                      disabled={i === ids.length - 1}
                      onClick={() => setIds(move(ids, i, i + 1))}
                    >
                      下移
                    </button>
                    <button onClick={() => toggle(r.id)}>移除</button>
                  </div>
                </div>
              </div>
            ))}
          </>
          )}
          </Tabs.Content>
        </>}
      </main>
      {detail&&<Detail body={body} source={origin.current} initial={detail.id} close={()=>open(undefined)} edit={setEdit} album={page===1}
        items={page===1?photos:links.flatMap(id=>data.find(r=>r.id===id)??[])}/>}
      {edit && (
        <Modal close={() => !busy && setEdit(undefined)}>
          <form key={edit.id}
            onSubmit={(e) => {
              e.preventDefault();
              const f = e.currentTarget;
              run(() => update(edit, f));
            }}
          >
            <p>
              {edit.date} · {edit.author}
            </p>
            {page!==1&&links.length>1&&<label>编辑内容
              <select value={edit.id} onChange={e=>setEdit(data.find(r=>r.id===e.target.value))}>
                {links.map((id,i)=>{const r=data.find(x=>x.id===id);return r&&<option key={id} value={id}>{i+1} · {r.kind==="image"?"照片":r.kind==="audio"?"语音":"正文"}</option>})}
              </select>
            </label>}
            {edit.note&&<label>正文<textarea required name="note" defaultValue={edit.note}/></label>}
            {(edit.kind!=="text"||!edit.note)&&<label>
              图注
              <textarea name="caption" defaultValue={edit.caption} />
            </label>}
            {(edit.kind === "audio" || edit.transcript) && <label>语音转写<textarea name="transcript" defaultValue={edit.transcript}/></label>}

            <label>
              归入事件
              <select name="event" defaultValue={edit.event}>
                <option value="">拆为独立事件</option>
                {events.map(([x]) => (
                  <option key={x.event} value={x.event}>
                    {x.event === edit.event
                      ? "保留当前事件"
                      : x.date + " · " + summary(x).slice(0, 25)}
                  </option>
                ))}
              </select>
            </label>
            <div className="row">

              <button
                type="button"
                disabled={busy}
                className="removeEntry" onClick={() => run(() => update(edit))}
              >
                删除
              </button>
              <button className="primary" disabled={busy}>
                保存
              </button>
            </div>
          </form>
        </Modal>
      )}
    </Tabs.Root>
  );
}
if(location.pathname==="/render-book"){
  import("./photobook/layout").then(({exportBook,themeFor,draw,sheets})=>{
    Object.assign(window,{previewBook:async(draft:import("./photobook/layout").Draft,rows:Entry[],n:number)=>{
      const t=themeFor(draft.template),canvas=document.createElement("canvas");
      await draw(canvas,t,sheets(draft.pages,t)[Math.max(0,n-1)],new Map(rows.map(r=>[r.id,r])),draft.title,n,1080);
      return canvas.toDataURL("image/jpeg",.93).split(",")[1]
    }})
    Object.assign(window,{renderBook:(draft:import("./photobook/layout").Draft,rows:Entry[])=>exportBook(draft,themeFor(draft.template),new Map(rows.map(r=>[r.id,r])))})
  })
}else createRoot(document.getElementById("root")!).render(<App />);




