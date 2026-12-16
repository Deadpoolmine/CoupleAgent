"""Bound WeChat delivery through nanobot's MessageTool."""
import asyncio
import tempfile
from pathlib import Path
from nanobot.agent.tools.message import MessageTool
from nanobot.agent.tools.base import ToolResult


class SharedMessage(MessageTool):
    def __init__(self, store, actor):
        super().__init__(send_callback=self.send, default_channel="weixin",
                         default_chat_id="self", workspace=store.path.parent)
        self.store, self.actor = store, actor
        self.targets = self.bound()
        self.sent = set()
        self.failed = False
        self.failure_reason = ""
        self.album_attempts = set()
        self.listed = False
        self.refs = {str(n):r for n,r in enumerate(
            (r for r in store.entries() if r["kind"] in ("image","audio")),1)}

    def bound(self):
        with self.store.db() as db:
            rows = list(db.execute("SELECT account,slot FROM members ORDER BY slot"))
            return {("self" if account==self.actor else "partner" if len(rows)==2 else f"member_{slot}"):account
                    for account,slot in rows}

    @property
    def description(self):
        return "发送微信。普通回复无需调用。只按当前用户明确指定的收件人发送，多人空间用绑定资料的 recipient，无法确定先询问。附件用素材编号，album 代表现有相册 PDF。"

    @property
    def parameters(self):
        return {"type":"object","additionalProperties":False,"required":["recipient","content"],
                "properties":{"recipient":{"type":"string","enum":list(self.targets)},
                "content":{"type":"string"},"media":{"type":"array","description":"填写 list_media 返回的编号字符串数组","items":{"type":"string","enum":[*self.refs,"album"]}}}}

    async def send(self,msg):
        target = self.targets.get(msg.chat_id)
        if not target or self.bound()!=self.targets or "self" not in self.targets:
            raise ValueError("成员绑定已变化")
        channel = getattr(self.store,"channels",{}).get(target)
        if channel is None:
            raise ValueError("成员微信不在线")
        msg.chat_id = target
        try:
            await channel.send(msg)
        except Exception as exc:
            print("微信通道发送失败",type(exc).__name__,flush=True)
            raise

    async def preview(self,page):
        from .canvas import load, export, sheet_groups
        key=("self","preview",(page,))
        if key in self.sent:
            return "本页已发送"
        draft=load(self.store)
        if not draft or not 0<=page<=len(sheet_groups(draft["pages"])):
            return ToolResult.error("没有可预览的这一页")
        try:
            data=await asyncio.to_thread(export,self.store,draft,preview=page)
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"preview.jpg"
                path.write_bytes(data)
                result=await super().execute("",channel="weixin",chat_id="self",media=[str(path)])
                if getattr(result,"is_error",False):
                    raise RuntimeError()
        except Exception:
            self.failed=True
            self.failure_reason="本页预览生成或发送失败"
            return ToolResult.error(self.failure_reason)
        self.sent.add(key)
        return "已提交本页预览"

    async def execute(self, recipient, content, media=None):
        refs = tuple(dict.fromkeys(media or []))
        if any(r!="album" for r in refs) and not self.listed:
            return ToolResult.error("先调用 list_media 核对素材内容后再发送")
        key = (recipient,content.strip(),refs)
        if key in self.sent:
            return "该消息本轮已发送"
        if recipient not in self.targets or not (content.strip() or refs):
            return ToolResult.error("收件人或内容无效")
        if "album" in refs:
            if recipient in self.album_attempts:
                return ToolResult.error("本轮已尝试发送相册，勿重复发送")
            self.album_attempts.add(recipient)
        with tempfile.TemporaryDirectory() as folder:
            files=[]
            for i,ref in enumerate(refs):
                if ref=="album":
                    from .canvas import load, export
                    print("相册 PDF 开始导出",flush=True)
                    try:
                        draft=load(self.store)
                        if not draft:
                            self.failed=True
                            self.failure_reason="没有可用的相册草稿，请先制作并保存相册。"
                            return ToolResult.error(self.failure_reason)
                        data=await asyncio.to_thread(export,self.store,draft)
                    except Exception as exc:
                        print("相册 PDF 导出失败",type(exc).__name__,flush=True)
                        self.failed=True
                        self.failure_reason="相册 PDF 导出失败，未发送。原草稿已保留。"
                        return ToolResult.error(self.failure_reason)
                    print("相册 PDF 已导出，准备提交微信",len(data),flush=True)
                    suffix=".pdf"
                elif ref in self.refs:
                    row=self.refs[ref]
                    data,_,kind=self.store.media(row["id"])
                    if not data:
                        return ToolResult.error("素材不可用")
                    suffix=".jpg" if kind=="image" else ".mp3"
                else:
                    return ToolResult.error("素材编号无效")
                path=Path(folder)/("拾光相册.pdf" if ref=="album" else f"memory-{i+1}{suffix}")
                path.write_bytes(data)
                files.append(str(path))
            result=await super().execute(content,channel="weixin",chat_id=recipient,media=files)
            if getattr(result,"is_error",False):
                self.failed=True
                if "album" in refs:
                    self.failure_reason="相册已导出，但微信未确认附件提交成功。请稍后再试。"
                    print("相册 PDF 提交未确认",flush=True)
                return ToolResult.error("微信发送失败，请检查绑定或让对方先发一条消息")
            if "album" in refs:
                print("相册 PDF 已交给微信通道",flush=True)
            self.sent.add(key)
            return "已提交微信通道"
