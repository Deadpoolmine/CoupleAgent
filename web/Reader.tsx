import { PencilLine } from "lucide-react";
import React, { useRef, useState, useLayoutEffect } from "react";
import type { Entry } from "./model";

export function Modal({
  children,
  close,
}: {
  children: React.ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    ref.current!.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
    >
      <button className="close" onClick={close}>
        关闭
      </button>
      {children}
    </dialog>
  );
}

function Quote({ text, author }: { text: string; author: string }) {
  const [open, set] = useState(false);
  const [long, measure] = useState(false);
  const ref = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const node = ref.current!;
    const watch = new ResizeObserver(() => {
      if (!open) measure(node.scrollHeight > node.clientHeight + 1);
    });
    watch.observe(node);
    return () => watch.disconnect();
  }, [open]);
  return (
    <div>
      <b>{author}</b>
      <section>
        <span ref={ref} className={open ? "" : "clip"}>
          {text}
        </span>
        {long && (
          <button onClick={() => set(!open)}>{open ? "收起" : "展开"}</button>
        )}
      </section>
    </div>
  );
}
export function Reader({
  items,
  initial,
  edit,
  photoOnly=false,
  story = false,
  large = false,
}: {
  items: Entry[];
  initial?: string;
  edit?: (r: Entry) => void;
  photoOnly?:boolean;
  story?: boolean;
  large?: boolean;
}) {
  const [current, set] = useState(initial);
  const [zoom, show] = useState(false);
  const start = useRef([0, 0]);
  const index = Math.max(
    0,
    items.findIndex((r) => r.id === current),
  );
  const r = items[index],
    count = items.length;
  const next = (d: number) => set(items[(index + count + d) % count].id);
  const arrows = (
    <div className="row">
      <button aria-label="上一条" onClick={() => next(-1)}>
        ‹
      </button>
      {index + 1}/{count}
      <button aria-label="下一条" onClick={() => next(1)}>
        ›
      </button>
    </div>
  );
  return (
    <article
      onKeyDown={(e) => {
        if (e.target instanceof HTMLAudioElement) return;
        if (large) e.stopPropagation();
        if (e.key === "ArrowRight") next(1);
        if (e.key === "ArrowLeft") next(-1);
      }}
    >
      <div className="line">
        <time dateTime={r.date}>
          <strong>{r.date.slice(8,10)}</strong> {r.date.slice(0,4)} 年 {Number(r.date.slice(5,7))} 月
        </time>
        {count > 1 &&
          (count > 3 ? (
            arrows
          ) : (
            <div className="dots">
              {items.map((item, i) => (
                <button
                  key={item.id}
                  aria-label={"第" + (i + 1) + "条"}
                  className={i === index ? "active" : ""}
                  onClick={() => set(item.id)}
                />
              ))}
            </div>
          ))}
      </div>
      <section
        key={r.id}
        aria-live="polite"
        onTouchStart={(e) => {
          const t = e.touches[0];
          start.current = [t.clientX, t.clientY];
        }}
        onTouchEnd={(e) => {
          const t = e.changedTouches[0],
            dx = t.clientX - start.current[0];
          if (
            count > 1 &&
            Math.abs(dx) > Math.max(36, Math.abs(t.clientY - start.current[1]))
          ) {
            if (e.cancelable) e.preventDefault();
            next(dx > 0 ? -1 : 1);
          }
        }}
      >
        {r.kind === "image" &&
          (large ? (
            <img src={r.url} alt={r.caption || "照片"} />
          ) : (
            <button
              className="photo"
              aria-label="放大照片"
              onClick={() => show(true)}
            >
              <img loading="lazy" src={r.url} alt={r.caption || "照片"} />
            </button>
          ))}
        {r.kind === "audio" && (
          <>
            <small>{r.author} · 语音</small>
            {r.url?<audio preload="none" controls src={r.url} onPlay={e=>document.querySelectorAll("audio").forEach(a=>{if(a!==e.currentTarget)a.pause()})}/>:<p>原声已保存，可保存文件。</p>}
          </>
        )}
        <div className="text">
          {!photoOnly && r.caption && <p className="journal">{r.caption}</p>}
          {!photoOnly && (r.note || r.transcript) && (
            <div className="quotes">
              {r.note && <Quote author={r.author} text={r.note} />}
              {r.transcript && (
                <Quote author={r.author} text={(r.kind==="audio"?"语音转写 · ":"仅有转写 · ") + r.transcript} />
              )}
            </div>
          )}
          {!story && (
            <div className="tools">
              {large && r.original && (
                <a download href={r.original}>
                  保存文件
                </a>
              )}
              <button aria-label="管理记录" onClick={() => edit?.(r)}>
                <PencilLine size={18} />
              </button>
            </div>
          )}
        </div>
      </section>
      {zoom && (
        <Modal close={() => show(false)}>
          <Reader items={items} initial={r.id} edit={edit} large />
        </Modal>
      )}
    </article>
  );
}

