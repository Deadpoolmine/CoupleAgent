export const readOnly = location.protocol === "http:" && location.port === "8765";

export async function request(
  path: string,
  method = "GET",
  data?: object,
) {
  const headers = new Headers();
  if (method !== "GET") headers.set("X-Ours", "1");
  const body = JSON.stringify(data);
  if (typeof body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(path, {
    method,
    headers,
    body,
    cache: "no-store",
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw Error(
      response.status === 409
        ? "记录已更新，请刷新后再试。"
        : error.detail || error.error || "操作失败，请稍后重试。",
    );
  }
  return response;
}
export async function download(title: string, draft: {id:string;version:number}[],photosOnly=false) {
  const ids = draft.map(r => r.id);
  const versions = Object.fromEntries(draft.map(r => [r.id, r.version]));
  const pdf = await (await request("/album", "POST", { title, ids, versions, photosOnly })).blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(pdf);
  a.download = title + ".pdf";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}

