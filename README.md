# d2c-meta-account-audit

Audits a brand's Meta account and Shopify store. Each finding names the ad or product, gives the number and says what to do within 48 hours.

A Claude Code skill. It is part of [cosmisk-skills](https://github.com/vishant-art/cosmisk-skills), a set of skills for running Meta ads for D2C brands. The lessons come from Smashed, our performance marketing agency. Published by [Cosmisk](https://cosmisk.com).

## Install

```bash
git clone https://github.com/vishant-art/d2c-meta-account-audit ~/.claude/skills/d2c-meta-account-audit
```

Start a new Claude Code session and the skill loads. To use it in one project only, clone it into that project's `.claude/skills/` folder.

## Needs

- Python 3 (standard library only).
- For a real audit: a Meta token with `ads_read` in `META_ACCESS_TOKEN`, and optionally a Page token in `META_PAGE_TOKEN` to read ad comments. Set `META_API_VERSION` to a current version; the script falls back to `v21.0`.
- Store orders and stock for the same period (Shopify or similar). See the `shopify-sales-and-stock` skill.
- The report step needs no token and works offline.

## First run

```bash
cd ~/.claude/skills/d2c-meta-account-audit
python3 scripts/audit_pull.py report --dir examples/sample_pull
```

You should see 11 numbered sections of Markdown tables for an example jewellery account (identical to `examples/sample_report.md`): 4 active and 1 paused ad, monthly sales per 1 spent falling 2.50, 2.11, 1.30, a "Gift set static" flagged with no purchases past the cut line, and Facebook Reels flagged as spending far more than it sells (24% of spend, 11% of purchases). Then pull your own account with `audit_pull.py pull` as shown in SKILL.md. In Claude Code, say "audit this Meta ad account with our Shopify data".

## Inside

- `SKILL.md`: the method and the rules, with the reason for each.
- `scripts/`: helper scripts. Run any of them with `--help` first.

- `examples/`: sample data to try the scripts on.

## Use with care

Read the rules in SKILL.md before letting Claude change a live ad account. Start with dry runs and check every change it reports. Example numbers are labelled as examples. Nothing here promises a result.

## Licence

MIT. See [LICENSE](LICENSE).
