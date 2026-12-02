---
name: d2c-meta-account-audit
description: Audit a D2C brand's Meta ad account together with its Shopify store. Leads with findings a dashboard does not show (ads on sold-out products, buyer objections in comments, leaked discount codes, clicks that never load the page, one product carrying the store) and puts standard metrics in an appendix. Use for "audit this ad account", "Meta audit for a new client", "why are our ads not working", "pre-pitch account review".
---

# D2C Meta account audit

A read-only audit of a Meta ad account and the store it sells for. The output is a short report where every finding names the ad, product or placement, gives the number behind it, and says what to do in the next 48 hours.

## When to use

- A new brand gives you access and wants to know what is wrong.
- A brand asks "why are our ads not working" or "where is the money going".
- Before a pitch, when you have read access for a few days.

Do not use it for the daily check on an account you already run. Use [`meta-ad-round`](https://github.com/vishant-art/meta-ad-round) for that.

## Inputs needed

- Meta read access: a token with `ads_read` in `META_ACCESS_TOKEN`, and the ad account id.
- Store access: Shopify orders, products and stock for the same period. The [`shopify-sales-and-stock`](https://github.com/vishant-art/shopify-sales-and-stock) skill covers how to pull them.
- Optional: `META_API_VERSION` set to a current Marketing API version (the script defaults to `v21.0`; Meta retires old versions on a schedule).
- Optional: a Page token in `META_PAGE_TOKEN` to read ad comments. The ads token alone usually cannot read them.
- The brand's own view: what they sell most, their margin or break-even cost per order, any offer running now, and who else touches the account (in-house team, another agency).

## The order of the report

1. **Status today.** What is running and what is already off.
2. **Findings no dashboard shows.** Three to six, ranked by money at stake.
3. **What to do in the next 48 hours.** Numbered, each tied to a finding.
4. **What we could not check.** Each item with the access it needs.
5. **Appendix.** Month-by-month trend, ads table, format, placement, region, time of day, age and gender.

Why this order: the brand already sees spend, ROAS and cost per purchase in Ads Manager. A report that leads with those numbers tells them nothing new. Lead with what they cannot see in five minutes on their own.

## Method

### 1. Pull the data

```
python3 scripts/audit_pull.py pull --account act_<id> --days 90 --out audit_data --comments 10
python3 scripts/audit_pull.py report --dir audit_data > audit_tables.md
```

The pull runs six async report jobs (monthly, ad, placement, region, hour, age and gender) plus the live ad list with status, format, thumbnail and landing link. Async jobs keep you under the rate limit on the lowest API access tier; see the [`meta-api-safe-ops`](https://github.com/vishant-art/meta-api-safe-ops) skill for why. The report step works offline and prints tables with flags. Try it on `examples/sample_pull` first; the result is in `examples/sample_report.md`.

Then pull store orders by day and by product for the same 90 days, and current stock for every product an active ad links to.

### 2. Check status before any advice

Read section 1 of the tables. Count active and paused ads, and how much of the period's spend went to ads that are off now.

Why: one audit told a brand to pause ads that were all already paused. The brand stopped reading after that line. If most spend sat on ads now off, the advice is about what to restart (RESTART) and what never to restart (AVOID), with the old numbers as the reason.

Also check when the spend happened. An account that was dormant for 60 days and spent everything in the last 30 should be judged on those 30 days.

### 3. Read the month-by-month trend

Use the month-by-month table. A 90-day sales-per-1-spent of 1.9 can be 2.5, 2.1, 1.3: a falling account, which needs a different fix from a flat one. Say which months moved and what changed in them (new ads, a stockout, a price change, a sale ending).

### 4. Look for the findings a dashboard hides

Work through this list. Keep only the ones the data supports.

| Check | How | Why it matters |
|---|---|---|
| Ads on sold-out products | Section 10 gives each active ad's link. Check that product's stock in the store. | Paid clicks land on a page where the buyer cannot buy. |
| Clicks that never load the page | Funnel: landing page views divided by link clicks. Also per placement. | Below about 70% means slow mobile pages, a redirect hop, or placements that send accidental clicks. It is money already spent. |
| Spend share against purchase share | Placement, region, age and gender tables. Flag rows with over twice the spend share of their purchase share. | Shows waste without needing a ROAS argument. |
| One product carrying the store | Store orders by product. | If one product brings 40% of orders, its stock and its ads are the business. Most other products may have zero orders. |
| Buyer objections in comments | Section 11. Group comments by theme: price, quality doubts, delivery, cash on delivery, sizing. | These are the objections the next ads and the product page must answer. Agencies rarely read them. |
| Leaked discount codes | Search the web for "<brand> coupon code" and check coupon sites. Compare with the store's discount codes and their use counts. | A code meant for one audience can end up on most orders and quietly cut margin. |
| Demand during stockouts | Add-to-carts and product views on products while they were at zero stock. | Shows sales lost to stock, which no ad change fixes. |
| Catalog feed gaps | Count products with no product type or no category in the feed. | Catalog ads cannot group or target products the feed does not describe. |
| Budget spread too thin | Daily budget per ad set against cost per purchase. | Ad sets that cannot get about 50 purchases a week stay in learning. |
| Meta purchases against store orders | Meta purchase count and value against store orders for the same days. | Meta can over-claim or under-claim. The store is what the brand banks. |

### 5. Judge each ad with volume next to ratio

Use section 4 of the tables. The flags are prompts; you still make the call.

- **No purchases past the cut line** (default: one account cost per purchase spent). Cut, unless it is a new ad inside its first few days.
- **Thin data.** An ad with one or two purchases has a ratio that means little. Call it a signal to test.
- **Big share of orders at a weak ratio.** Do not kill it. Example: a static takes about 40% of spend at a poor ratio but brings over half of all orders. Killing it would halve sales. Cap its budget and fix what happens after the click: the price, the offer or the product page.
- **Strong ad that is paused.** RESTART, if its product is in stock and its offer is still true.

### 6. Write each finding the same way

Each finding has:
- A plain title that says what you found.
- The number behind it, with the date range.
- The ad, product, placement or region by name.
- Why it happens, in one sentence, if the data shows it. If it does not, say what would confirm it.
- One action the brand can take in 48 hours.

Check that the metric supports the claim before you write it. If CTR or frequency contradict a line such as "the ads are tired", drop the line. A brand will push back on any finding without a number next to it.

Never say ads are "profitable" or "making money" from ROAS. ROAS measures sales. Profit depends on margin. Write "Rs 2.10 in sales for every Rs 1 spent" and say that profit depends on their margin. Judge budget rules against the brand's own break-even cost per order. The account average is the wrong yardstick.

### 7. Say what you could not check

List what the API and the store data did not cover, and the access each needs: event match quality and deduplication (Events Manager), learning status and attribution settings (Ads Manager), real paid orders net of returns and cash-on-delivery refusals (store and courier data). A setup score covers what the API can see. It is not a grade of whether the account makes money; say so if you give one.

## Rules and why

| Rule | Why |
|---|---|
| Check status before advising a pause | Advising a pause on ads already off ends the brand's trust in the rest |
| Read month by month | A total hides whether the account is rising or falling |
| Lead with findings, metrics in the appendix | The brand already sees ROAS and spend in Ads Manager |
| Name the ad, product or placement in every finding | "Your ads" gives nobody anything to act on |
| Show purchase share next to ratio | Cutting a weak-ratio ad that brings half the orders halves sales |
| Treat one or two purchases as a signal only | Small numbers swing wildly |
| ROAS measures sales; margin decides profit | The brand's margin decides profit |
| Every finding has a 48-hour action | Findings with no action get read and forgotten |

## Common traps

- Using Meta's total "clicks", which include likes and photo opens. Use link clicks.
- Calling a 1-purchase ad a winner.
- Recommending "test more creatives" with no creative named and no reason.
- Writing "consider monitoring" or "may indicate". Say what it shows or leave it out.
- Forgetting the brand's own team. Read the activity log before you blame an ad setting; someone may have changed it last week.
- Missing that a placement with fine ROAS sends half its clicks nowhere.

## Worked example

All numbers are examples.

A jewellery brand, 90 days, Rs 2,10,000 spend.

Tables show: monthly sales per Rs 1 spent fell 2.50, 2.11, 1.30. Facebook Reels took 24% of spend and 11% of purchases, and only 38% of its clicks loaded the page. One active static spent Rs 22,000 with no purchases. The top video brought 56% of purchases. Store data: one waist chain is 38% of orders; 12 products are at zero stock and two active ads link to them. Comments on the top video: "price is too high for plated silver", "does it tarnish after a month?".

Report, findings section:
1. **Two active ads send buyers to sold-out products.** "Gift set static" and "Earrings carousel" link to products at zero stock since 12 Oct. Pause both today.
2. **Facebook Reels spends a quarter of the budget and brings a tenth of the orders.** 62% of its clicks never loaded the page. Remove Facebook Reels from the three prospecting ad sets this week and compare cost per purchase after 7 days.
3. **October fell to Rs 1.30 in sales for every Rs 1 spent.** It fell the week the waist chain went out of stock in two sizes. Restock dates decide when to raise budget again.
4. **Buyers doubt the finish and the price.** 2 of the 3 comments on the top video question the plating or the price. Add a care and plating line to the product page and one ad that answers it.

48-hour actions: pause the two ads, remove Facebook Reels, send the restock question to the brand, brief the tarnish-answer ad.

## What good output looks like

- One page of findings a founder can read in three minutes, then an appendix.
- Every finding: plain title, number with date range, named object, one action.
- A clear line on what is already off and what to restart.
- A "could not check" list with the access each item needs.
- If the report is read aloud on a call, run it through the [`plain-english-copy-gate`](https://github.com/vishant-art/plain-english-copy-gate) skill first.

## Related skills

- [`meta-api-safe-ops`](https://github.com/vishant-art/meta-api-safe-ops) for token, rate-limit and async-job details.
- [`shopify-sales-and-stock`](https://github.com/vishant-art/shopify-sales-and-stock) for store orders and the stock check per ad.
- [`competitor-ad-research`](https://github.com/vishant-art/competitor-ad-research) if the brand wants a view of what others in the category run.
- The public `claude-ads` `ads-audit` skill runs a setup checklist (pixel, conversions API, structure). Use it for the appendix; this skill covers the findings that sit above it.
