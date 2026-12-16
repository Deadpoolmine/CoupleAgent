import { test } from "node:test";
import assert from "node:assert/strict";
import { groups, filter, selected, move } from "./model.ts";
const rows = [
  {
    id: "1",
    event: "a",
    kind: "image",
    caption: "河边",
    author: "七月",
    date: "2026-01-01",
  },
  { id: "2", event: "b", kind: "text", date: "2026-02-02" },
  {
    id: "3",
    event: "a",
    kind: "audio",
    transcript: "放学路上",
    date: "2026-01-01",
  },
];
test("groups nonadjacent records without discarding voice", () =>
  assert.deepEqual(groups(rows), [[rows[1]], [rows[0], rows[2]]]));
test("searches captions and transcripts", () => {
  assert.deepEqual(filter(rows, "", "", "放学"), [rows[2]]);
  assert.deepEqual(filter(rows, "2026-01", "七月", "河边"), [rows[0]]);
  assert.deepEqual(filter(rows, "2026-02", "七月", "河边"), []);
});
test("reorders and removes withdrawn or duplicate IDs", () =>
  assert.deepEqual(selected(rows, ["2", "gone", "1", "1"]), [
    rows[1],
    rows[0],
  ]));

test("cover first", () =>
  assert.deepEqual(move(["a", "b", "c"], 2, 0), ["c", "a", "b"]));


import {photoDays} from "./model.ts";
test("photos only, newest date first, one heading per date",()=>{
 const more={...rows[0],id:"4",date:"2026-02-01"};
 assert.deepEqual(photoDays([...rows,more,{...more,id:"5"}]).map(([d,items])=>[d,items.map(x=>x.id)]),[["2026-02-01",["4","5"]],["2026-01-01",["1"]]]);
});

import { timelineDays } from "./model.ts";
test("show unlinked photos on their day until a complete memory includes them", () => {
  const photo = {id:"p",kind:"image",date:"2026-01-02",caption:""};
  const voice = {...photo,id:"v",kind:"audio"};
  const data = [photo,voice,{...photo,id:"t",kind:"text",date:"2026-01-01"}];
  const day = sources => [{date:photo.date,memories:[{id:"m",text:"story",sources}]}];
  assert.deepEqual(timelineDays(data,[]),[{date:photo.date,memories:[],photos:[photo]}]);
  assert.deepEqual(timelineDays(data,day(["v"])),[{...day(["v"])[0],photos:[photo]}]);
  assert.deepEqual(timelineDays(data,day(["v","p"]))[0].photos,[]);
  assert.deepEqual(timelineDays(data,day(["missing","p"]))[0].photos,[photo]);
});

test("photo details omit duplicate prose but keep distinct notes and audio",async()=>{
 const {detailSlides}=await import("./model.ts");
 const text={kind:"text",note:"日记\n原文"},other={kind:"text",note:"另一件事"},voice={kind:"audio"},photo={kind:"image"};
 assert.deepEqual(detailSlides([text,photo,other,voice],"日记原文"),[photo,other,voice]);
 assert.deepEqual(detailSlides([text],"日记原文"),[text]);
});
