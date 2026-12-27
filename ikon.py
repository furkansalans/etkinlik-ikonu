"""ETKINLIK SAYACI: her Sali ve Cuma 19:00 (Turkiye). Bir gun once 19:00 -> 24 HOURS, her saat 1 azalir,
19:00 -> NOW, NOW_HOURS sonra normal ikon. Roblox anahtari burada YAZMAZ (Settings > Secrets > ROBLOX_API_KEY)."""
import datetime as dt, json, math, os, sys, time, urllib.error, urllib.request, uuid
from pathlib import Path

PLACE_ID = "128174313211799"
EVENT_DAYS = (1, 4)   # 0 = Pazartesi, 1 = Sali, 4 = Cuma
EVENT_HOUR = 19       # Turkiye saati
NOW_HOURS = 0.5       # NOW kac saat kalsin (0.5 = 30 dakika)
MAX_WAIT_MIN = 40     # degisime bu kadar kala bekler, tam saatinde degistirir
MAX_RUN_MIN = 55      # bir calisma en cok bu kadar surer
NORMAL = "79665624835135"  # normal ikon (elle degistirirsen kendisi ogrenir)
# 0 = NOW, 1 = 1 HOUR ... 24 = 24 HOURS
ICONS = """80082561613248 74457491348720 76796223726097 112446078765112 78347027269428 126264227762547 94419299445654
87906031511846 82314326367357 118286878746148 131568054350257 86641660012327 77920485453999 87092498733579 92338113478099
90064562382431 71654578616621 83013752313313 134753670834590 102135466287774 78324174043589 98356904315741 81751514996902
117063185465536 91997196281113""".split()

TR = dt.timezone(dt.timedelta(hours=3))
HOUR = dt.timedelta(hours=1)
KEY = os.environ.get("ROBLOX_API_KEY", "").strip()
STATE = Path(__file__).parent / "durum.json"
PLACE = "https://apis.roblox.com/assets/v1/assets/" + PLACE_ID
sleep = time.sleep


def now():
    return dt.datetime.now(TR)


def want(t):
    """t aninda ikon: 24..1 kalan saat, 0 NOW, None normal"""
    for d in range(-1, 3):
        day = (t + dt.timedelta(days=d)).date()
        if day.weekday() in EVENT_DAYS:
            left = (dt.datetime.combine(day, dt.time(EVENT_HOUR), TR) - t) / HOUR
            if -NOW_HOURS < left <= 24:
                return max(0, math.ceil(left))
    return None


def call(method, url, fields=None):
    headers, body = {"x-api-key": KEY}, None
    if fields:
        b = uuid.uuid4().hex
        body = (f'--{b}\r\nContent-Disposition: form-data; name="request"\r\nContent-Type: application/json\r\n\r\n'
                f'{json.dumps(fields)}\r\n--{b}--\r\n').encode()
        headers["Content-Type"] = "multipart/form-data; boundary=" + b
    for n in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers, method=method), timeout=60) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.URLError as e:
            code = getattr(e, "code", 0)
            if n == 4 or (code and code != 429 and code < 500):
                raise RuntimeError(f"HTTP {code}: {e.read().decode(errors='replace')[:300] if code else e.reason}") from None
            sleep(6 * (n + 1))


def apply():
    st = json.loads(STATE.read_text()) if STATE.exists() else {"normal": NORMAL}
    cur = str(call("GET", PLACE + "?readMask=icon").get("icon", "")).split("/")[-1]
    w = want(now())
    if cur and cur not in ICONS and cur != st["normal"]:
        st["normal"] = cur
        STATE.write_text(json.dumps(st))
    target = st["normal"] if w is None else ICONS[w]
    name = "normal" if w is None else "NOW" if w == 0 else f"{w} HOURS"
    if cur == target and os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
        print("zaten dogru:", name)
        return
    call("PATCH", PLACE + "?updateMask=icon", {"assetId": PLACE_ID, "icon": "assets/" + target})
    print(f"IKON: {name} @ {now():%Y-%m-%d %H:%M:%S}")
    if w == 0:  # etkinlik basina bir kayit: depo uyumasin
        st["son_etkinlik"] = f"{now():%Y-%m-%d %H:%M:%S}"
        STATE.write_text(json.dumps(st))


def next_change(t):
    """bir sonraki ikon degisimi (yarim saatlik adimlarla), MAX_WAIT_MIN icinde yoksa None"""
    n = t.replace(minute=t.minute // 30 * 30, second=0, microsecond=0)
    while True:
        n += HOUR / 2
        if (n - t).total_seconds() > MAX_WAIT_MIN * 60:
            return None
        if want(n) != want(t):
            return n


def main():
    if not KEY:
        sys.exit("ROBLOX_API_KEY yok: Settings > Secrets and variables > Actions")
    start = now()
    while True:
        ok = True
        try:
            apply()
        except RuntimeError as e:
            ok = False
            print("OLMADI", e)
        t = now()
        n = next_change(t)
        if n is None or (n - start).total_seconds() > MAX_RUN_MIN * 60:
            break
        sleep((n - t).total_seconds() + 0.5)
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
