import io
import zipfile
import pytest
from PIL import Image
from couple import backup
from couple.binding import Pairing
from couple.runtime import Runtime


def test_migrate(tmp_path):
    src=Runtime(tmp_path/"source")
    dst=Runtime(tmp_path/"destination")
    for dbstore,account in [(src,"sender"),(dst,"receiver")]:
        Pairing(dbstore)
        with dbstore.db() as db:
            db.execute("INSERT INTO members VALUES(1,?,?)",(account,account+"-folder"))
    photo=io.BytesIO()
    Image.new("RGB",(60,50),"white").save(photo,"PNG")
    src.add(name="a.png",data=photo.getvalue(),note="photo")
    dst.add(note="previous")
    with src.db() as db:
        db.execute("CREATE TABLE story_cache(key TEXT PRIMARY KEY,body TEXT)")
        db.execute("INSERT INTO story_cache VALUES('test','our story')")
    file=tmp_path/"backup.zip"
    assert backup.export(src.path.parent,file)==1
    assert b"sender-folder" not in file.read_bytes()
    count,old=backup.restore(dst.path.parent,file)
    assert count==1 and dst.entries()[0]["note"]=="photo"
    assert dst.media(dst.entries()[0]["id"],True)[0]==photo.getvalue()
    assert Pairing(dst).members()[1]["account"]=="receiver"
    with dst.db() as db:
        assert db.execute("SELECT body FROM story_cache").fetchone()[0]=="our story"
    backup.restore(dst.path.parent,old)
    assert dst.entries()[0]["note"]=="previous"
    with zipfile.ZipFile(file,"a") as z:
        z.writestr("unexpected","bad")
    with pytest.raises(ValueError):
        backup.restore(dst.path.parent,file)
    assert dst.entries()[0]["note"]=="previous"

