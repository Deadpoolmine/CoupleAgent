"""Identity is scoped to a verified WeChat account, never to a seat number."""

WELCOME = "你好呀，我是拾光 🐾 以后怎么称呼你？发文字或语音告诉我就好。"


def profile(store, sender, *, nickname=None, relationship=None):
    with store.db() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT name,role FROM members LEFT JOIN profiles USING(account) WHERE account=?",
            (sender,),
        ).fetchone()
        if row is None:
            return None,None
        name,role = row["name"] or "",row["role"] or ""
        if nickname is None and relationship is None:
            return name, (f"当前称呼是{name}。" + (f"身份是{role}。" if role else "")) if name else WELCOME
        new = name if nickname is None else nickname.strip()
        role = role if relationship is None else relationship.strip()
        if not new or len(new)>32 or len(role)>64 or not (new+role).isprintable():
            return name,"请提供有效的本人称呼和身份。"
        if db.execute(
            "SELECT 1 FROM profiles JOIN members USING(account) WHERE account<>? AND name=? COLLATE NOCASE",
            (sender, new),
        ).fetchone():
            return name, "这个称呼已被其他成员使用，请换一个称呼。"
        db.execute("INSERT OR REPLACE INTO profiles VALUES(?,?,?)", (sender, new, role))
        db.execute(
            "DELETE FROM journals WHERE date IN (SELECT date FROM entries JOIN authors ON entries.id=authors.entry WHERE account=?)",
            (sender,),
        )
        db.execute(
            "UPDATE entries SET author=?,version=version+1 WHERE id IN (SELECT entry FROM authors WHERE account=?) AND author<>?",
            (new, sender, new),
        )
        return new, f"你好，{new}。" + (
            f"记下了，你是{role}。" if role else ""
        ) + "以后这个微信发来的回忆会用你的名字署名，家人都能查看。"
