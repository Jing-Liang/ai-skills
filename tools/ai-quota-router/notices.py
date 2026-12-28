import re, time, datetime as dt, subprocess as sp, html, sys, json, concurrent.futures, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

BJ = dt.timezone(dt.timedelta(hours=8))
BRIDGE = Path.home() / 'Library/Caches/com.user.aiquota-notices.json'

OFFICIAL = [
    'https://developers.openai.com/codex/changelog/',
    'https://antigravity.google/docs/changelog/',
    'https://docs.x.ai/docs/release-notes',
]

# 1 polite Google News RSS query + 1 Bing News RSS fallback per platform (covers resets + 2x/doubling/boosts)
GN_QUERIES = [
    '("Codex" OR "thsottiaux" OR "Tibo") (quota OR "usage limit" OR "rate limit" OR credit) (reset OR double OR doubles OR 2x OR boost) when:7d',
    '("Antigravity" OR "Google Antigravity" OR "mohansolo") (quota OR limit OR usage) (reset OR double OR doubles OR 2x OR boost) when:7d',
    '("Grok Bot" OR "Grok" OR "xAI") (quota OR "usage limit" OR "weekly usage" OR "rate limit") (reset OR double OR doubles OR 2x OR boost) when:7d',
]

BING_QUERIES = [
    'OpenAI Codex Tibo usage limit reset OR double',
    'Google Antigravity Gemini quota reset OR double',
    'Grok Bot weekly usage limit doubles OR reset',
]

BRANDS = [
    r'codex|openai|tibo|thsottiaux|sottiaux|altman',
    r'antigravity|mohansolo',
    r'grok[\s-]?bot|\bgrok\b|\bxai\b',
]

NOISE = re.compile(
    r"won.t|will not|no reset|not reset|don.t|not a reset|how to reset|when do .* reset|how quotas|"
    r"pricing|cancel(?:led|ed)?|break.?even|discontinued|vs chatgpt|"
    r"取消|不会|不重置|并非|常规重置|示例|教程|怎么重置|如何重置|定价",
    re.I,
)
ROUNDUP = re.compile(r'morning brief|daily brief|digest|roundup|早报|晨报|日报', re.I)
RESET_KW = re.compile(r'\bresets?\b|resetting|restor(?:ation|ed)|重置|清零', re.I)
BOOST_KW = re.compile(
    r'\bdoubl(?:e|es|ed|ing)\b|\b2x\b|\b3x\b|\btripl(?:e|es|ed)\b|\bboost(?:s|ed|ing)?\b|'
    r'extra (?:quota|usage|limit|credits?)|bonus (?:quota|usage|limit|credits?)|'
    r'翻倍|双倍|加倍|扩容|额外额度|赠送额度|额度翻倍|用量翻倍',
    re.I,
)
BOOST_NOISE = re.compile(
    r'down \d+%|cut|cuts|halve|halved|slash(?:ed|es)?|reduc(?:e|ed|ing|tion)|shrink|lower(?:ed|s)?|'
    r'drop(?:s|ped)?|cost(?:s)? \d+x|下降|缩水|减半|削减|扣减|下调',
    re.I,
)
QUOTA_KW = re.compile(r'quota|limit|credit|usage|额度|用量|配额', re.I)
TEMP_KW = re.compile(
    r'will|going to|plans?\b|announc|second|first|bonus|extra|free|holiday|christmas|one.?time|'
    r'complimentary|scheduled|surprise|occur|before|by \d|tomorrow|tibo|thsottiaux|mohansolo|'
    r'临时|赠送|免费|将于|最迟|落地|二次|第二次|明日|明天|假期|圣诞|惊喜',
    re.I,
)

TZ_MAP = {
    'Z': '+0000', 'UTC': '+0000', 'GMT': '+0000',
    'PST': '-0800', 'PDT': '-0700', 'PT': '-0800',
    'EST': '-0500', 'EDT': '-0400', 'ET': '-0500',
    'CST': '+0800', 'BJT': '+0800', '北京时间': '+0800',
}

MONTHS = {
    'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3,
    'apr': 4, 'april': 4, 'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7,
    'aug': 8, 'august': 8, 'sep': 9, 'sept': 9, 'september': 9,
    'oct': 10, 'october': 10, 'nov': 11, 'november': 11, 'dec': 12, 'december': 12,
}

def curl(url):
    return sp.check_output(
        ['/usr/bin/curl', '-q', '-fsSL', '--proto', '=https', '--max-time', '10', '--max-filesize', '5000000',
         '-A', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15', url],
        timeout=13, stderr=sp.DEVNULL
    ).decode('utf-8', errors='ignore')

def valid_ts(t, now):
    return now < t < now + 31 * 86400

def to_24h(h, ampm):
    h = int(h)
    if not ampm:
        return h
    a = ampm.replace('.', '').upper()
    if a == 'PM' and h < 12:
        h += 12
    elif a == 'AM' and h == 12:
        h = 0
    return h

def tz_from(z, default_tz=BJ):
    if not z:
        return default_tz
    z2 = TZ_MAP.get(z.upper(), TZ_MAP.get(z, z)).replace(':', '')
    m = re.match(r'^([+-])(\d\d)(\d\d)$', z2)
    if not m:
        return default_tz
    sign = 1 if m.group(1) == '+' else -1
    return dt.timezone(dt.timedelta(hours=sign * int(m.group(2)), minutes=sign * int(m.group(3))))

def parse_time(text, ref_dt=None, allow_default_bj=False):
    now = time.time()
    ref_bj = (ref_dt or dt.datetime.now(BJ)).astimezone(BJ)
    years = [ref_bj.year, ref_bj.year + 1]

    for m in re.finditer(
        r'(?:(20\d\d)[年/-])?(\d{1,2})[月/-](\d{1,2})日?[ T]*(\d{1,2})[:：](\d{2})(?::\d\d)?\s*'
        r'(Z|UTC|GMT|PST|PDT|PT|EST|EDT|ET|BJT|北京时间|[+-]\d\d:?\d\d)?',
        text, re.I
    ):
        y, mo, d, h, mi, z = m.groups()
        if not z and '北京时间' in text:
            z = '北京时间'
        if not z and not allow_default_bj:
            continue
        if re.match(r'\s*(AM|PM|[+-]\d)', text[m.end():], re.I):
            continue
        tz = tz_from(z, BJ)
        for yr in ([int(y)] if y else years):
            try:
                t = dt.datetime(yr, int(mo), int(d), int(h), int(mi), tzinfo=tz).timestamp()
            except ValueError:
                continue
            if valid_ts(t, now):
                return t, False

    mon_pat = '|'.join(MONTHS.keys())
    for m in re.finditer(
        rf'(\d{{1,2}})(?::(\d{{2}}))?\s*(A\.?M\.?|P\.?M\.?)\s*'
        rf'(?:(UTC|GMT|PST|PDT|PT|EST|EDT|ET|BJT)\s+)?(?:on\s+)?({mon_pat})\.?\s+(\d{{1,2}})(?:,?\s*(20\d\d))?',
        text, re.I
    ):
        h, mi, ampm, z, mon, d, y = m.groups()
        if not z and not allow_default_bj:
            continue
        tz = tz_from(z, BJ)
        for yr in ([int(y)] if y else years):
            try:
                t = dt.datetime(yr, MONTHS[mon.lower()], int(d), to_24h(h, ampm), int(mi or 0), tzinfo=tz).timestamp()
            except ValueError:
                continue
            if valid_ts(t, now):
                return t, False

    for m in re.finditer(
        rf'({mon_pat})\.?\s+(\d{{1,2}})(?:,?\s*(20\d\d))?\s*(?:at\s+|by\s+|before\s+)?'
        rf'(\d{{1,2}})(?::(\d{{2}}))?\s*(A\.?M\.?|P\.?M\.?)?\s*(UTC|GMT|PST|PDT|PT|EST|EDT|ET|BJT)?\b',
        text, re.I
    ):
        mon, d, y, h, mi, ampm, z = m.groups()
        if not ampm and mi is None:
            continue
        if not z and not allow_default_bj:
            continue
        tz = tz_from(z, BJ)
        for yr in ([int(y)] if y else years):
            try:
                t = dt.datetime(yr, MONTHS[mon.lower()], int(d), to_24h(h, ampm), int(mi or 0), tzinfo=tz).timestamp()
            except ValueError:
                continue
            if valid_ts(t, now):
                return t, False

    if ref_dt is not None and allow_default_bj:
        m = re.search(r'(明日|明天|今日|今天)\s*(上午|早上|凌晨|下午|晚上)?\s*(\d{1,2})\s*[时點点](?:(\d{1,2})分?)?', text)
        if m:
            day_w, period, h, mi = m.groups()
            base = ref_bj + dt.timedelta(days=1 if day_w in ('明日', '明天') else 0)
            hr = int(h)
            if period in ('下午', '晚上') and hr < 12:
                hr += 12
            try:
                t = dt.datetime(base.year, base.month, base.day, hr, int(mi or 0), tzinfo=BJ).timestamp()
                if valid_ts(t, now):
                    return t, False
            except ValueError:
                pass

        m2 = re.search(rf'({mon_pat})\.?\s+(\d{{1,2}})\b', text, re.I)
        if m2:
            mon, d = m2.groups()
            for yr in years:
                try:
                    t = dt.datetime(yr, MONTHS[mon.lower()], int(d), 23, 59, tzinfo=BJ).timestamp()
                    if valid_ts(t, now):
                        return dt.datetime(yr, MONTHS[mon.lower()], int(d), 0, 0, tzinfo=BJ).timestamp(), True
                except ValueError:
                    pass
        m3 = re.search(r'(\d{1,2})月(\d{1,2})日', text)
        if m3:
            mo, d = m3.groups()
            for yr in years:
                try:
                    t = dt.datetime(yr, int(mo), int(d), 23, 59, tzinfo=BJ).timestamp()
                    if valid_ts(t, now):
                        return dt.datetime(yr, int(mo), int(d), 0, 0, tzinfo=BJ).timestamp(), True
                except ValueError:
                    pass

    return 0, False

def detect_page(text, i, manual=False):
    clean = html.unescape(re.sub('<[^>]*>', ' ', re.sub(r'<(script|style)\b[^>]*>.*?</\1>', ' ', text, flags=re.S | re.I)))
    clean = ' '.join(clean.split())
    for match in RESET_KW.finditer(clean):
        part = clean[max(0, match.start() - 120):match.end() + 140]
        if not re.search(BRANDS[i], part, re.I):
            continue
        if NOISE.search(part):
            continue
        if not manual and not TEMP_KW.search(part):
            continue
        if not QUOTA_KW.search(part):
            continue
        t, day = parse_time(part, allow_default_bj=manual)
        if t:
            return t, day
    return 0, False

def read_bridge(i):
    res = []
    try:
        if not BRIDGE.exists():
            return res
        d = json.loads(BRIDGE.read_text())
        raw = d.get(str(i))
        items = raw if isinstance(raw, list) else ([raw] if isinstance(raw, dict) else [])
        for item in items:
            if isinstance(item, dict) and float(item.get('ts', 0)) > time.time():
                res.append(dict(
                    kind=str(item.get('kind') or 'reset'),
                    ts=float(item['ts']),
                    pub=float(item.get('pub') or time.time()),
                    day=bool(item.get('day', False)),
                    hasEnd=bool(item.get('hasEnd', True)),
                    title=str(item.get('title') or '本地同步临时预告')[:110],
                    url=str(item.get('url') or OFFICIAL[i]),
                    source=str(item.get('source') or '本地同步'),
                ))
    except Exception:
        pass
    return res

def fetch_rss_items(i):
    # Stagger slightly to avoid Google News burst 429; fall back to Bing News RSS if needed
    time.sleep(i * 0.45)
    gn_url = 'https://news.google.com/rss/search?q=' + urllib.parse.quote(GN_QUERIES[i]) + '&hl=en-US&gl=US&ceid=US:en'
    bing_url = 'https://www.bing.com/news/search?q=' + urllib.parse.quote(BING_QUERIES[i]) + '&format=rss'
    items = []
    ok = False
    for url in (gn_url, bing_url):
        try:
            xml_text = curl(url)
            root = ET.fromstring(xml_text)
            ok = True
            for item in root.findall('.//item')[:18]:
                title = html.unescape((item.findtext('title') or '').strip())
                desc = html.unescape(re.sub('<[^>]*>', ' ', (item.findtext('description') or '').strip()))
                link = (item.findtext('link') or '').strip()
                pub_raw = (item.findtext('pubDate') or '').strip()
                try:
                    pub_dt = parsedate_to_datetime(pub_raw) if pub_raw else None
                except Exception:
                    pub_dt = None
                if title:
                    items.append((title, desc, link, pub_dt))
            if items:
                break
        except Exception:
            continue
    return ok, items

def check(i):
    ok = False
    resets = []
    boosts = []
    now = time.time()

    for b in read_bridge(i):
        (boosts if b['kind'] == 'boost' else resets).append((0, b))

    # 1. Official changelog page
    try:
        out = curl(OFFICIAL[i])
        if len(out) >= 500:
            ok = True
            t, day = detect_page(out, i, manual=False)
            if t:
                resets.append((1, dict(kind='reset', ts=t, pub=now, day=day, hasEnd=True,
                                       title='官方更新页临时重置预告', url=OFFICIAL[i], source='官方页')))
    except Exception:
        pass

    # 2. Multi-source RSS (Google News + Bing News fallback)
    rss_ok, rss_items = fetch_rss_items(i)
    ok = ok or rss_ok
    for title, desc, link, pub_dt in rss_items:
        pub_ts = pub_dt.timestamp() if pub_dt else now
        age = now - pub_ts
        if age > 7 * 86400 or age < -86400:
            continue
        if NOISE.search(title):
            continue
        if not (re.search(BRANDS[i], title, re.I) and QUOTA_KW.search(title)):
            continue

        # 2a. Temporary reset detection (must have future time/date)
        if RESET_KW.search(title) and TEMP_KW.search(title) and age <= 5 * 86400:
            t, day = parse_time(title, ref_dt=pub_dt, allow_default_bj=True)
            if t:
                has_tz = bool(re.search(r'\b(UTC|GMT|PST|PDT|PT|EST|EDT|ET|BJT)\b|北京时间', title, re.I))
                prio = (2 if (not day and has_tz) else (3 if not day else 4)) + (5 if ROUNDUP.search(title) else 0)
                resets.append((prio, dict(kind='reset', ts=t, pub=pub_ts, day=day, hasEnd=True,
                                          title=title[:110], url=link or OFFICIAL[i], source='新闻/X追踪')))

        # 2b. Quota doubling / 2x / boost promotion detection (active within 7 days or until end date)
        if BOOST_KW.search(title) and not BOOST_NOISE.search(title):
            t_end, day_end = parse_time(title + ' ' + desc[:240], ref_dt=pub_dt, allow_default_bj=True)
            has_end = bool(t_end)
            exp_ts = t_end if has_end else (pub_ts + 7 * 86400)
            if exp_ts > now:
                # Prefer dedicated articles over brief roundups, and newer articles
                prio = (1 if not ROUNDUP.search(title) else 5)
                boosts.append((prio, -pub_ts, dict(kind='boost', ts=exp_ts, pub=pub_ts, day=day_end if has_end else True,
                                                   hasEnd=has_end, title=title[:110], url=link or OFFICIAL[i], source='新闻/X追踪')))

    out_items = []
    if resets:
        resets.sort(key=lambda x: (x[0], x[1]['ts']))
        out_items.append(resets[0][1])
    if boosts:
        boosts.sort(key=lambda x: (x[0], x[1]))
        out_items.append(boosts[0][2])

    return dict(ok=ok, items=out_items)

if __name__ == '__main__':
    if 'paste' in sys.argv:
        text = sys.stdin.read(8000)
        res = []
        for i in range(3):
            t, day = detect_page(text, i, manual=True)
            res.append(dict(ts=t, day=day, ok=True))
        print(json.dumps(res, ensure_ascii=False))
    else:
        with concurrent.futures.ThreadPoolExecutor(3) as p:
            print(json.dumps(list(p.map(check, range(3))), ensure_ascii=False))
