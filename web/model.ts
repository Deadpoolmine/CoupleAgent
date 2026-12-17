export function detailSlides(rows:Entry[],body:string) {
  const compact=(s:string)=>s.replace(/\s+/g,"");
  const prose=compact(body);
  if(!prose||!rows.some(r=>r.kind==="image"))return rows;
  return rows.filter(r=>{
    if(r.kind!=="text")return true;
    const text=compact(r.note||r.transcript||r.caption||"");
    return !text||!prose.includes(text);
  });
}

export interface Entry {
  width?:number; height?:number;
  id: string;
  event: string;
  date: string;
  author: string;
  caption: string;
  note: string;
  version: number;
  kind: "audio" | "text" | "image";
  url: string;
  original: string;
  transcript?: string;
  place?: string;
  topic?: string;


}
export function groups(data: Entry[]) {
  const events = new Map<string, Entry[]>();
  for (const r of [...data].sort((a, b) => b.date.localeCompare(a.date))) {
    if (!events.has(r.event)) events.set(r.event, []);
    events.get(r.event)!.push(r);
  }
  return [...events.values()];
}
export function filter(
  data: Entry[],
  month: string,
  author: string,
  q: string,
) {
  return data.filter(
    (r) =>
      r.date.startsWith(month) &&
      (!author || author === r.author) &&
      [r.caption, r.note, r.transcript, r.place, r.topic]
        .join(" ")
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  );
}
export function move(ids: string[], from: number, to: number) {
  const copy = ids.slice();
  copy.splice(to, 0, ...copy.splice(from, 1));
  return copy;
}
export function selected(data: Entry[], ids: string[]) {
  const records = new Map(data.map((r) => [r.id, r]));
  return [...new Set(ids)].flatMap((id) => records.get(id) ?? []);
}


export function photoDays(data:Entry[]){
 const days=new Map<string,Entry[]>();
 for(const r of data){
   if(r.kind!=="image")continue;
   if(!days.has(r.date))days.set(r.date,[]);
   days.get(r.date)!.push(r);
 }
 return [...days].sort(([a],[b])=>b.localeCompare(a));
}

export type Moment={id:string;text:string;sources:string[];versions?:number[];pending?:boolean};
export type Day={date:string;memories:Moment[]};

export function timelineDays(rows: Entry[], days: Day[]):Day[] {
  const index = new Map(rows.map((r,i)=>[r.id,{row:r,rank:i}]));
  const linked = new Set<string>();
  const result = new Map<string,Day>();
  function append(date:string, item:Moment){
    if(!result.has(date))result.set(date,{date,memories:[]});
    result.get(date)!.memories.push(item);
  }
  for(const {date,memories} of days){
    for(const m of memories){
      if(!m.sources.length || !m.sources.every((id,i)=>{
        const r=index.get(id)?.row;
        return r?.date===date && (!m.versions||m.versions[i]===r.version);
      }))continue;
      append(date,m);
      m.sources.forEach(id=>linked.add(id));
    }
  }
  // A saved source stays visible until a complete, current event covers it.
  for(const r of rows){
    if(linked.has(r.id))continue;
    const text=r.transcript||r.note||r.caption||(r.kind==="audio"?"语音":"");
    append(r.date,{id:"raw-"+r.id,text,sources:[r.id],pending:true});
  }
  const rank=(m:Moment)=>Math.min(...m.sources.map(id=>index.get(id)!.rank));
  for(const day of result.values())day.memories.sort((a,b)=>rank(a)-rank(b));
  return [...result.values()].sort((a,b)=>b.date.localeCompare(a.date));
}
