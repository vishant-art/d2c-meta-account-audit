#!/usr/bin/env python3
"""Pull and summarise a Meta ad account for an audit. Read-only.

Two steps:
  pull    Runs a few async report jobs (safe on the lowest API access tier) and saves JSON:
          monthly trend, ad-level totals, placement, region, hour of day, age and gender,
          plus the live ad list with status, format, thumbnail and landing link.
          Optional: ad comments, if META_PAGE_TOKEN is set (a Page token with
          pages_read_engagement; the ads token alone usually cannot read comments).
  report  Reads that folder and prints Markdown tables with flags for the audit.
          Works offline. Try it on examples/sample_pull.

Token: env META_ACCESS_TOKEN (ads_read). Never a file path. Standard library only.

Examples:
  python3 audit_pull.py pull --account act_<ACCOUNT_ID> --days 90 --out audit_data
  python3 audit_pull.py report --dir audit_data > audit_tables.md
"""
import argparse, collections, datetime as dt, json, os, sys, time, urllib.error, urllib.parse, urllib.request

API = os.environ.get("META_API_VERSION", "v21.0")
GRAPH = f"https://graph.facebook.com/{API}/"
PURCHASE_TYPES = ["omni_purchase", "purchase", "offsite_conversion.fb_pixel_purchase"]
ATC_TYPES = ["omni_add_to_cart", "add_to_cart", "offsite_conversion.fb_pixel_add_to_cart"]
IC_TYPES = ["omni_initiated_checkout", "initiate_checkout", "offsite_conversion.fb_pixel_initiate_checkout"]
LPV_TYPES = ["landing_page_view", "omni_landing_page_view"]
CHAT_TYPES = ["onsite_conversion.messaging_conversation_started_7d"]
BASE_FIELDS = "spend,impressions,reach,frequency,inline_link_clicks,actions,action_values"


# ---------------------------------------------------------------- API (pull)
def die(msg):
    sys.exit("ERROR: " + msg)


class Api:
    def __init__(self, token):
        self.token = token

    def call(self, path, params=None, post=False, full_url=None):
        params = dict(params or {})
        if not full_url:
            params["access_token"] = self.token
        q = urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in params.items()})
        url = full_url or (GRAPH + path + ("" if post else "?" + q))
        req = urllib.request.Request(url, data=q.encode() if post else None, method="POST" if post else "GET")
        try:
            return json.load(urllib.request.urlopen(req, timeout=120))
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            try:
                err = json.loads(body)["error"]
                hint = {17: "rate limit: wait and retry later", 80004: "rate limit: wait and retry later",
                        190: "token expired or invalid", 100: "bad field or parameter"}.get(err.get("code"), "")
                die(f"API {err.get('code')}: {err.get('message')} {('(' + hint + ')') if hint else ''}")
            except (ValueError, KeyError):
                die(f"HTTP {e.code}: {body[:300]}")

    def pages(self, path, params):
        out, res = [], self.call(path, params)
        while True:
            out += res.get("data", [])
            nxt = res.get("paging", {}).get("next")
            if not nxt:
                return out
            res = self.call(None, full_url=nxt)

    def report_job(self, account, params, label):
        """POST an async insights job, poll it, then read all rows."""
        res = self.call(f"{account}/insights", params, post=True)
        run = res.get("report_run_id") or die(f"no report_run_id for {label}: {res}")
        for _ in range(180):
            st = self.call(run, {"fields": "async_status,async_percent_completion"})
            if st.get("async_status") == "Job Completed":
                break
            if st.get("async_status") in ("Job Failed", "Job Skipped"):
                die(f"job {label} failed: {st}")
            time.sleep(5)
        else:
            die(f"job {label} timed out")
        rows = self.pages(f"{run}/insights", {"limit": 500})
        print(f"  {label}: {len(rows)} rows", file=sys.stderr)
        return rows


def creative_link(cr):
    oss = (cr or {}).get("object_story_spec") or {}
    link = (oss.get("link_data") or {}).get("link")
    if not link:
        link = (((oss.get("video_data") or {}).get("call_to_action") or {}).get("value") or {}).get("link")
    if not link:
        urls = ((cr or {}).get("asset_feed_spec") or {}).get("link_urls") or []
        link = urls[0].get("website_url") if urls else None
    return link


def cmd_pull(a):
    token = os.environ.get("META_ACCESS_TOKEN") or die("set META_ACCESS_TOKEN (ads_read)")
    if not a.account.startswith("act_"):
        die("--account must look like act_<id>")
    api = Api(token)
    until = dt.date.today() - dt.timedelta(days=1)
    since = until - dt.timedelta(days=a.days - 1)
    tr = {"since": since.isoformat(), "until": until.isoformat()}
    os.makedirs(a.out, exist_ok=True)
    common = {"time_range": tr, "use_unified_attribution_setting": "true", "limit": 500}
    jobs = {
        "monthly": {"level": "account", "fields": BASE_FIELDS, "time_increment": "monthly"},
        "ad": {"level": "ad", "fields": "ad_id,ad_name,adset_name,campaign_name," + BASE_FIELDS},
        "placement": {"level": "account", "fields": BASE_FIELDS, "breakdowns": "publisher_platform,platform_position"},
        "region": {"level": "account", "fields": BASE_FIELDS, "breakdowns": "region"},
        "hourly": {"level": "account", "fields": BASE_FIELDS,
                   "breakdowns": "hourly_stats_aggregated_by_advertiser_time_zone"},
        "agegender": {"level": "account", "fields": BASE_FIELDS, "breakdowns": "age,gender"},
    }
    print(f"Pulling {a.account} {tr['since']} to {tr['until']}", file=sys.stderr)
    for name, p in jobs.items():
        rows = api.report_job(a.account, {**common, **p}, name)
        json.dump(rows, open(os.path.join(a.out, name + ".json"), "w"), indent=1)
    ads = api.pages(f"{a.account}/ads", {
        "fields": "id,name,effective_status,created_time,adset{name},campaign{name},"
                  "creative{id,object_type,video_id,thumbnail_url,effective_object_story_id,object_story_spec,asset_feed_spec{link_urls}}",
        "limit": 200})
    for ad in ads:
        ad["link"] = creative_link(ad.get("creative"))
    json.dump(ads, open(os.path.join(a.out, "ads.json"), "w"), indent=1)
    print(f"  ads: {len(ads)}", file=sys.stderr)
    page_token = os.environ.get("META_PAGE_TOKEN")
    if page_token and a.comments:
        papi, comments = Api(page_token), {}
        spend = {r["ad_id"]: float(r.get("spend", 0)) for r in json.load(open(os.path.join(a.out, "ad.json")))}
        top = sorted(ads, key=lambda x: -spend.get(x["id"], 0))[: a.comments]
        for ad in top:
            post = (ad.get("creative") or {}).get("effective_object_story_id")
            if post:
                comments[ad["id"]] = papi.pages(f"{post}/comments", {"fields": "message,created_time", "limit": 100})
        json.dump(comments, open(os.path.join(a.out, "comments.json"), "w"), indent=1)
        print(f"  comments: {sum(len(v) for v in comments.values())} on {len(comments)} ads", file=sys.stderr)
    elif a.comments:
        print("  comments skipped: set META_PAGE_TOKEN (Page token) to read them", file=sys.stderr)
    json.dump({"account": a.account, **tr}, open(os.path.join(a.out, "meta.json"), "w"))
    print(f"Saved to {a.out}. Next: report --dir {a.out}", file=sys.stderr)


# ---------------------------------------------------------------- report
def act(row, types, key="actions"):
    vals = {x["action_type"]: float(x.get("value", 0)) for x in row.get(key) or []}
    for t in types:
        if t in vals:
            return vals[t]
    return 0.0


def m(row):
    return {"spend": float(row.get("spend", 0)), "clicks": float(row.get("inline_link_clicks", 0) or 0),
            "impr": float(row.get("impressions", 0) or 0), "lpv": act(row, LPV_TYPES), "atc": act(row, ATC_TYPES),
            "ic": act(row, IC_TYPES), "buys": act(row, PURCHASE_TYPES), "value": act(row, PURCHASE_TYPES, "action_values"),
            "chats": act(row, CHAT_TYPES)}


def add(a, b):
    return {k: a.get(k, 0) + b.get(k, 0) for k in set(a) | set(b)}


def ratio(v, s):
    return f"{v / s:.2f}" if s else "-"


def money(x):
    return f"{x:,.0f}"


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


def load(d, name, default=None):
    p = os.path.join(d, name + ".json")
    return json.load(open(p)) if os.path.exists(p) else default


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def grouped(rows, keyf):
    g = collections.OrderedDict()
    for r in rows:
        k = keyf(r)
        g[k] = add(g.get(k, {}), m(r))
    return g


def share_table(g, label, top, total):
    rows = []
    for k, v in sorted(g.items(), key=lambda kv: -kv[1]["spend"])[:top]:
        s_sh = v["spend"] / total["spend"] if total["spend"] else 0
        b_sh = v["buys"] / total["buys"] if total["buys"] else 0
        flag = "spends far more than it sells" if s_sh >= 0.05 and s_sh > 2 * b_sh else ""
        rows.append([k, money(v["spend"]), pct(v["spend"], total["spend"]), int(v["buys"]), pct(v["buys"], total["buys"]),
                     ratio(v["value"], v["spend"]), pct(v["lpv"], v["clicks"]), flag])
    return table([label, "Spend", "Spend share", "Purchases", "Purchase share", "Sales per 1 spent",
                  "Clicks that loaded the page", "Flag"], rows)


def cmd_report(a):
    d = a.dir
    ad_rows, ads = load(d, "ad", []), load(d, "ads", [])
    meta = load(d, "meta", {})
    total = {}
    for r in ad_rows:
        total = add(total, m(r))
    if not total:
        die(f"no ad.json rows in {d}")
    cpp = total["spend"] / total["buys"] if total["buys"] else None
    zero_cut = a.min_spend if a.min_spend else (cpp or 1000)
    info = {x["id"]: x for x in ads}
    out = [f"# Audit tables: {meta.get('account', '')} {meta.get('since', '')} to {meta.get('until', '')}", ""]

    # 1. status
    st = collections.Counter(x.get("effective_status", "?") for x in ads)
    spend_off = sum(m(r)["spend"] for r in ad_rows if r["ad_id"] in info and info[r["ad_id"]].get("effective_status") != "ACTIVE")
    spend_unknown = sum(m(r)["spend"] for r in ad_rows if r["ad_id"] not in info)
    out += ["## 1. Status today (check before any pause advice)", "",
            ", ".join(f"{k}: {v}" for k, v in st.most_common()) or "no ad list (ads.json missing): status unknown",
            f"\nSpend in the period on ads that are not ACTIVE now: {money(spend_off)} of {money(total['spend'])} ({pct(spend_off, total['spend'])})."
            + (f" Status unknown for {money(spend_unknown)} of spend (ads not in ads.json)." if spend_unknown else ""),
            "If most spend sits on ads that are already off, say so first and write RESTART or AVOID verdicts, not pause advice.", ""]

    # 2. monthly
    rows, prev = [], None
    for r in load(d, "monthly", []):
        v = m(r)
        r_ = v["value"] / v["spend"] if v["spend"] else 0
        chg = f"{100 * (r_ - prev) / prev:+.0f}%" if prev else "first month"
        rows.append([r.get("date_start", "")[:7], money(v["spend"]), int(v["buys"]), money(v["value"]),
                     f"{r_:.2f}", money(v["spend"] / v["buys"]) if v["buys"] else "-", chg])
        prev = r_ or prev
    out += ["## 2. Month by month", "", table(["Month", "Spend", "Purchases", "Purchase value", "Sales per 1 spent",
                                                "Cost per purchase", "Change in sales per 1 spent"], rows), ""]

    # 3. funnel
    t = total
    out += ["## 3. Funnel (whole period, all ads)", "", table(["Step", "Count", "Of previous step"], [
        ["Link clicks", int(t["clicks"]), ""], ["Landing page views", int(t["lpv"]), pct(t["lpv"], t["clicks"])],
        ["Add to cart", int(t["atc"]), pct(t["atc"], t["lpv"])], ["Checkout started", int(t["ic"]), pct(t["ic"], t["atc"])],
        ["Purchases", int(t["buys"]), pct(t["buys"], t["ic"])]]),
        f"\nAccount: spend {money(t['spend'])}, purchase value {money(t['value'])}, sales per 1 spent {ratio(t['value'], t['spend'])}, "
        f"cost per purchase {money(cpp) if cpp else '-'}." + (f" Chats started: {int(t['chats'])}." if t["chats"] else ""),
        "Below about 70% of clicks loading the page usually means slow mobile pages, a redirect hop, or placements that send accidental clicks.", ""]

    # 4. ads
    rows, fmt = [], collections.OrderedDict()
    for r in sorted(ad_rows, key=lambda r: -float(r.get("spend", 0))):
        v, x = m(r), info.get(r["ad_id"], {})
        cr = x.get("creative") or {}
        kind = "video" if cr.get("video_id") or cr.get("object_type") == "VIDEO" else \
            {"SHARE": "image or link", "PHOTO": "image"}.get(cr.get("object_type"), (cr.get("object_type") or "unknown").lower())
        fmt[kind] = add(fmt.get(kind, {}), v)
        flags = []
        if v["buys"] == 0 and v["spend"] >= zero_cut:
            flags.append("no purchases past the cut line")
        elif 0 < v["buys"] < 3:
            flags.append("thin data, a signal only")
        if t["buys"] and v["buys"] / t["buys"] >= 0.3 and v["spend"] and v["value"] / v["spend"] < t["value"] / t["spend"]:
            flags.append("brings a big share of orders at a weak ratio: cap, do not kill")
        rows.append([r.get("ad_name", "")[:40], x.get("effective_status", "?"), kind, money(v["spend"]),
                     pct(v["spend"], t["spend"]), int(v["buys"]), pct(v["buys"], t["buys"]), ratio(v["value"], v["spend"]),
                     (f"{100 * v['clicks'] / v['impr']:.1f}%" if v["impr"] else "-"), "; ".join(flags)])
    cut_note = "" if a.min_spend or cpp else ", a placeholder because the period has no purchases: set --min-spend"
    out += [f"## 4. Ads by spend (top {a.top}; cut line for zero-purchase ads: {money(zero_cut)}{cut_note})", "",
            table(["Ad", "Status now", "Format", "Spend", "Spend share", "Purchases", "Purchase share",
                   "Sales per 1 spent", "Link CTR", "Flag"], rows[: a.top]), "",
            "## 5. Format", "", share_table(fmt, "Format", 10, t), ""]

    # 6-9 breakdowns
    pl = load(d, "placement", [])
    if pl:
        out += ["## 6. Placements", "", share_table(grouped(pl, lambda r: f"{r.get('publisher_platform')} {r.get('platform_position')}"),
                                                    "Placement", a.top, t), ""]
    rg = load(d, "region", [])
    if rg:
        out += ["## 7. Regions", "", share_table(grouped(rg, lambda r: r.get("region", "?")), "Region", a.top, t), ""]
    hr = load(d, "hourly", [])
    if hr:
        def block(r):
            h = int(str(r.get("hourly_stats_aggregated_by_advertiser_time_zone", "00"))[:2])
            s = h // 4 * 4
            return f"{s:02d}:00-{s + 3:02d}:59"
        g = grouped(hr, block)
        out += ["## 8. Time of day (4-hour blocks, account time zone)", "", share_table(collections.OrderedDict(sorted(g.items())), "Hours", 6, t), ""]
    ag = load(d, "agegender", [])
    if ag:
        out += ["## 9. Age and gender", "", share_table(grouped(ag, lambda r: f"{r.get('gender')} {r.get('age')}"), "Who", a.top, t), ""]

    # 10. links of active ads, for the stock check
    act_links = [[x.get("name", "")[:40], x.get("link") or "-"] for x in ads if x.get("effective_status") == "ACTIVE"]
    if act_links:
        out += ["## 10. Active ads and where they link (check stock for each product)", "", table(["Ad", "Link"], act_links), ""]

    # 11. comments
    cm = load(d, "comments", {})
    if cm:
        out += ["## 11. Comments to read (top ads by spend)", ""]
        for ad_id, cs in cm.items():
            out.append(f"**{info.get(ad_id, {}).get('name', ad_id)}** ({len(cs)} comments)")
            out += [f"- {c.get('message', '').strip()[:200]}" for c in cs[: a.comments_shown] if c.get("message")]
            out.append("")
    print("\n".join(out))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("pull", help="pull data from the Meta API into a folder")
    pp.add_argument("--account", required=True, help="act_<id>")
    pp.add_argument("--days", type=int, default=90, help="full days back, ending yesterday (default 90)")
    pp.add_argument("--out", default="audit_data")
    pp.add_argument("--comments", type=int, default=0, help="read comments on the top N ads by spend (needs META_PAGE_TOKEN)")
    pr = sub.add_parser("report", help="print Markdown tables from a pulled folder")
    pr.add_argument("--dir", default="audit_data")
    pr.add_argument("--top", type=int, default=15)
    pr.add_argument("--min-spend", type=float, default=0, help="zero-purchase cut line (default: account cost per purchase)")
    pr.add_argument("--comments-shown", type=int, default=15)
    a = p.parse_args()
    cmd_pull(a) if a.cmd == "pull" else cmd_report(a)


if __name__ == "__main__":
    main()
