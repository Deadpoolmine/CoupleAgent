from datetime import datetime, timedelta
from couple.daily import quiet_seconds
from couple.runtime import Runtime


def test_quiet_window_survives_restart(tmp_path):
    store = Runtime(tmp_path)
    assert quiet_seconds(store) == 0
    store.add(note="出发")
    now = datetime.now().astimezone()
    with store.db() as db:
        db.execute("UPDATE entries SET created=?", ((now - timedelta(seconds=55)).isoformat(),))
    assert quiet_seconds(store, now) == 5
    store.add(note="到啦")
    assert quiet_seconds(Runtime(tmp_path), now) == 60
    assert quiet_seconds(store, now + timedelta(seconds=61)) == 0
