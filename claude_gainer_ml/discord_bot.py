#!/usr/bin/env python3
"""
Claude Gainer Discord Bot — Enhanced v2.0
==========================================
Commands:
  !refresh    — Request an on-demand scan (lock-safe, shows ETA)
  !dashboard  — Link to the live web dashboard
  !status     — Show current picks summary + next scheduled run
  !update     — Trigger dashboard update via GitHub Actions dispatch
  !fc-pro     — Show FC-CRYPTO PRO top actionable picks (all pages, no truncation)
  !fc-bundle  — Show top performing Bundle Babies with forward test data
  !fc-baby    — Show forward-testing baby strategies (usage: !fc-baby 2 for page 2, !fc-baby all)
  !fc-fresh   — Show active picks with live prices + Room to TP (usage: !fc-fresh 2, !fc-fresh all)

Run with: python discord_bot.py
Requires: DISCORD_BOT_TOKEN, DISCORD_ML_CHANNEL_ID env vars
Optional: GITHUB_TOKEN (for !update dispatch)
"""

import discord
from discord.ext import commands
import asyncio
import subprocess
import sys
import json
import time
import os
import requests
from datetime import datetime, timezone, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
TRACKER_DIR = BASE_DIR / "tracker"
LOCK_FILE = TRACKER_DIR / "refresh_lock.json"
LIVE_PICKS_FILE = TRACKER_DIR / "claude_live_picks.json"
SCAN_LOG_FILE = TRACKER_DIR / "claude_scan_log.json"
STATUS_FILE = TRACKER_DIR / "dashboard_status.json"
LIVE_SCANNER = BASE_DIR / "live_scanner.py"

DASHBOARD_URL = "https://findtorontoevents.ca/updates/antigravity-ml-gainer.html"
GITHUB_REPO = "eltonaguiar/findtorontoevents_antigravity.ca"
GITHUB_WORKFLOW = "claude-gainer-tracker.yml"

DISCORD_BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN")
ML_CHANNEL_ID = int(os.environ.get("DISCORD_ML_CHANNEL_ID", 0)) or None
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

# Estimated scan time in seconds (adjusts based on history)
EST_SCAN_TIME = 900  # 15 minutes default

if not DISCORD_BOT_TOKEN:
    print("[ERROR] DISCORD_BOT_TOKEN env var required")
    sys.exit(1)

# Try with message_content intent first; fall back to mention-only if not enabled
intents = discord.Intents.default()
intents.message_content = True

def _make_bot(prefix='!'):
    return commands.Bot(command_prefix=prefix, intents=intents)

bot = _make_bot('!')


def get_lock_info():
    """Check if a refresh is currently in progress."""
    if not LOCK_FILE.exists():
        return None
    try:
        with open(LOCK_FILE, 'r') as f:
            lock_data = json.load(f)
        elapsed = time.time() - lock_data.get('timestamp', 0)
        if elapsed < 1200:  # 20 min max lock
            return lock_data
    except Exception:
        pass
    return None


def get_eta_string(lock_data):
    """Calculate ETA string based on lock start time."""
    elapsed = time.time() - lock_data.get('timestamp', 0)
    remaining = max(0, EST_SCAN_TIME - elapsed)
    if remaining <= 0:
        return "any moment now"
    minutes = int(remaining // 60)
    seconds = int(remaining % 60)
    if minutes > 0:
        return f"~{minutes}m {seconds}s"
    return f"~{seconds}s"


def get_picks_summary():
    """Get current picks summary for status display."""
    if not LIVE_PICKS_FILE.exists():
        return None
    try:
        with open(LIVE_PICKS_FILE) as f:
            data = json.load(f)
        picks = data.get("picks", [])
        active = [p for p in picks if p.get("status") == "ACTIVE"]
        resolved = [p for p in picks if p.get("status") != "ACTIVE"]
        tp_hits = sum(1 for p in resolved if p.get("tp1_hit") or p.get("exit_reason") == "TP1_HIT")
        sl_hits = sum(1 for p in resolved if p.get("sl_hit") or p.get("exit_reason") == "SL_HIT")
        return {
            "active": len(active),
            "resolved": len(resolved),
            "tp_hits": tp_hits,
            "sl_hits": sl_hits,
            "updated_at": data.get("updated_at", ""),
            "active_picks": active[:5],
        }
    except Exception:
        return None


def get_last_scan_time():
    """Get the last scan timestamp from scan log."""
    if not SCAN_LOG_FILE.exists():
        return None
    try:
        with open(SCAN_LOG_FILE) as f:
            logs = json.load(f)
        if logs:
            return logs[-1].get("scan_time", "")
    except Exception:
        pass
    return None


def get_next_scheduled_run():
    """Calculate next scheduled run (every 4h at :15)."""
    now = datetime.now(timezone.utc)
    hours = [1, 5, 9, 13, 17, 21]  # :15 past these hours
    for h in sorted(hours):
        candidate = now.replace(hour=h, minute=15, second=0, microsecond=0)
        if candidate > now:
            return candidate
    # Next day first run
    tomorrow = now + timedelta(days=1)
    return tomorrow.replace(hour=1, minute=15, second=0, microsecond=0)


def update_status(status, message="", eta_seconds=0):
    """Update the dashboard status file for the web UI to read."""
    try:
        TRACKER_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "status": status,
            "message": message,
            "eta_seconds": eta_seconds,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "triggered_by": "discord_bot",
        }
        with open(STATUS_FILE, 'w') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[BOT] Status update error: {e}")


@bot.event
async def on_ready():
    print(f'{bot.user} logged in | ML Channel: {ML_CHANNEL_ID}')
    print(f'Commands: !refresh, !dashboard, !status, !update, !fc-pro, !fc-bundle, !fc-baby, !fc-fresh')


@bot.command(name='refresh')
async def refresh(ctx):
    """Request an on-demand ML scan with lock safety and ETA."""
    if ML_CHANNEL_ID and ctx.channel.id != ML_CHANNEL_ID:
        await ctx.send("❌ Use this command in the ML channel only!", delete_after=10)
        return

    # Check lock
    lock_info = get_lock_info()
    if lock_info:
        eta = get_eta_string(lock_info)
        triggered_by = lock_info.get('triggered_by', 'auto_scan')
        started = datetime.fromtimestamp(lock_info['timestamp'], tz=timezone.utc).strftime('%H:%M UTC')

        embed = discord.Embed(
            title="⏳ Refresh Already In Progress",
            description=f"A scan is currently running (started **{started}** by `{triggered_by}`).",
            color=0xf59e0b,
        )
        embed.add_field(name="⏱️ ETA", value=f"**{eta}**", inline=True)
        embed.add_field(name="📊 Dashboard", value=f"[View Live]({DASHBOARD_URL})", inline=True)
        embed.set_footer(text="CLAUDE CODE ML v2.0 | The dashboard will auto-update when complete")
        await ctx.reply(embed=embed, mention_author=False)
        return

    # Start refresh
    embed_start = discord.Embed(
        title="🔄 Starting On-Demand Refresh",
        description="Scanning top 100 coins with ML ensemble prediction...",
        color=0x3b82f6,
    )
    embed_start.add_field(name="⏱️ Estimated Time", value=f"**~{EST_SCAN_TIME // 60} minutes**", inline=True)
    embed_start.add_field(name="📊 Dashboard", value=f"[Watch Live]({DASHBOARD_URL})", inline=True)
    embed_start.add_field(name="🔔 Notification", value="You'll be notified when picks are ready", inline=False)
    embed_start.set_footer(text="CLAUDE CODE ML v2.0 | Dashboard will show progress")
    msg = await ctx.reply(embed=embed_start)

    update_status("scanning", "On-demand refresh triggered via Discord", EST_SCAN_TIME)

    # Run scanner
    cmd = [sys.executable, str(LIVE_SCANNER), "--top", "100", "--max-picks", "8"]
    scan_start = time.time()
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(BASE_DIR),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=1800)  # 30 min max

        elapsed = time.time() - scan_start
        elapsed_str = f"{int(elapsed // 60)}m {int(elapsed % 60)}s"

        if proc.returncode == 0:
            # Success - get picks count
            summary = get_picks_summary()
            new_picks = 0
            try:
                output = stdout.decode()
                for line in output.split('\n'):
                    if 'new picks' in line.lower():
                        import re
                        m = re.search(r'(\d+)\s+new picks', line)
                        if m:
                            new_picks = int(m.group(1))
            except Exception:
                pass

            embed_done = discord.Embed(
                title="✅ Refresh Complete!",
                description=f"Scan finished in **{elapsed_str}**",
                color=0x22c55e,
            )
            embed_done.add_field(name="📈 New Picks", value=f"**{new_picks}**", inline=True)
            if summary:
                embed_done.add_field(name="📊 Active", value=f"**{summary['active']}**", inline=True)
                embed_done.add_field(name="📋 Total Resolved", value=f"**{summary['resolved']}**", inline=True)
            embed_done.add_field(name="🔗 Dashboard", value=f"[View Updated Picks]({DASHBOARD_URL})", inline=False)
            embed_done.set_footer(text="CLAUDE CODE ML v2.0 | Not financial advice")
            await ctx.reply(embed=embed_done)
            update_status("idle", f"Last refresh completed in {elapsed_str}")
        else:
            error = stderr.decode()[:800]
            embed_fail = discord.Embed(
                title="❌ Refresh Failed",
                description=f"Process exited with code {proc.returncode} after {elapsed_str}",
                color=0xef4444,
            )
            embed_fail.add_field(name="Error", value=f"```\n{error[:500]}\n```", inline=False)
            embed_fail.set_footer(text="Check logs for details")
            await ctx.reply(embed=embed_fail)
            update_status("error", f"Refresh failed: {error[:200]}")

    except asyncio.TimeoutError:
        embed_timeout = discord.Embed(
            title="⏰ Refresh Timed Out",
            description="Scan exceeded 30 minute limit. This may indicate API issues.",
            color=0xef4444,
        )
        embed_timeout.add_field(name="🔗 Dashboard", value=f"[Check Status]({DASHBOARD_URL})", inline=False)
        await ctx.reply(embed=embed_timeout)
        update_status("error", "Refresh timed out after 30 minutes")

    except Exception as e:
        await ctx.reply(f"❌ Unexpected error: {str(e)}")
        update_status("error", str(e))


@bot.command(name='dashboard')
async def dashboard(ctx):
    """Post the live dashboard link with current stats."""
    summary = get_picks_summary()
    last_scan = get_last_scan_time()
    next_run = get_next_scheduled_run()

    embed = discord.Embed(
        title="📊 Claude Code ML — Live Dashboard",
        description=f"Real-time crypto gainer predictions with tracked TP/SL outcomes.\n\n🔗 **[Open Dashboard]({DASHBOARD_URL})**",
        color=0x6366f1,
    )

    if summary:
        embed.add_field(name="📈 Active Picks", value=f"**{summary['active']}**", inline=True)
        embed.add_field(name="📋 Resolved", value=f"**{summary['resolved']}**", inline=True)
        wr = f"{summary['tp_hits']}/{summary['tp_hits'] + summary['sl_hits']}" if (summary['tp_hits'] + summary['sl_hits']) > 0 else "N/A"
        embed.add_field(name="🎯 Win Rate", value=f"**{wr}**", inline=True)

    if last_scan:
        embed.add_field(name="🕐 Last Scan", value=last_scan[:19].replace('T', ' ') + " UTC", inline=True)

    embed.add_field(name="⏭️ Next Scheduled", value=next_run.strftime('%H:%M UTC'), inline=True)
    embed.add_field(name="🔄 On-Demand", value="Type `!refresh`", inline=True)

    # Show active picks
    if summary and summary.get('active_picks'):
        picks_text = ""
        for p in summary['active_picks'][:5]:
            sym = p.get('symbol', '?')
            prob = p.get('pump_probability', 0)
            conf = p.get('confidence', 'LOW')
            picks_text += f"**{sym}** — {conf} ({prob:.0%})\n"
        if picks_text:
            embed.add_field(name="🎯 Current Picks", value=picks_text, inline=False)

    embed.set_footer(text="CLAUDE CODE - REVERSE ENGINEERED DAILY TOP GAINERS STRAT | Not financial advice")
    await ctx.send(embed=embed)


@bot.command(name='status')
async def status(ctx):
    """Show current system status including lock state and next run."""
    lock_info = get_lock_info()
    summary = get_picks_summary()
    next_run = get_next_scheduled_run()
    time_to_next = next_run - datetime.now(timezone.utc)
    minutes_until = int(time_to_next.total_seconds() // 60)

    if lock_info:
        eta = get_eta_string(lock_info)
        status_text = f"🔄 **SCANNING** — ETA: {eta}"
        status_color = 0xf59e0b
    else:
        status_text = "🟢 **IDLE** — Ready for refresh"
        status_color = 0x22c55e

    embed = discord.Embed(
        title="⚡ System Status",
        description=status_text,
        color=status_color,
    )

    if summary:
        embed.add_field(name="Active Picks", value=str(summary['active']), inline=True)
        embed.add_field(name="Resolved", value=str(summary['resolved']), inline=True)
        embed.add_field(name="TP Hits", value=str(summary['tp_hits']), inline=True)
        embed.add_field(name="SL Hits", value=str(summary['sl_hits']), inline=True)

    embed.add_field(name="⏭️ Next Auto-Run", value=f"{next_run.strftime('%H:%M UTC')} ({minutes_until}m)", inline=True)
    embed.add_field(name="📊 Dashboard", value=f"[View]({DASHBOARD_URL})", inline=True)
    embed.set_footer(text="CLAUDE CODE ML v2.0")
    await ctx.send(embed=embed)


@bot.command(name='update')
async def update_dashboard(ctx):
    """Trigger a GitHub Actions workflow dispatch to update the dashboard."""
    if ML_CHANNEL_ID and ctx.channel.id != ML_CHANNEL_ID:
        await ctx.send("❌ Use this command in the ML channel only!", delete_after=10)
        return

    if not GITHUB_TOKEN:
        embed = discord.Embed(
            title="⚠️ GitHub Token Not Configured",
            description="Cannot trigger workflow dispatch without `GITHUB_TOKEN` env var.\n\nAlternatively, use `!refresh` to run a local scan.",
            color=0xf59e0b,
        )
        await ctx.reply(embed=embed)
        return

    # Trigger GitHub Actions
    url = f"https://api.github.com/repos/{GITHUB_REPO}/actions/workflows/{GITHUB_WORKFLOW}/dispatches"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }
    data = {
        "ref": "main",
        "inputs": {"mode": "predict"},
    }

    try:
        r = requests.post(url, json=data, headers=headers, timeout=15)
        if r.status_code in (204, 200):
            embed = discord.Embed(
                title="🚀 Dashboard Update Triggered",
                description="GitHub Actions workflow dispatched successfully!",
                color=0x22c55e,
            )
            embed.add_field(name="⏱️ ETA", value="**~18-25 minutes**", inline=True)
            embed.add_field(name="📊 Dashboard", value=f"[Watch Live]({DASHBOARD_URL})", inline=True)
            embed.add_field(
                name="📝 What Happens",
                value="1️⃣ Track active TP/SL outcomes\n2️⃣ Run new ML predictions\n3️⃣ Self-improvement feedback loop\n4️⃣ Update dashboard data\n5️⃣ Send Discord notification",
                inline=False,
            )
            embed.set_footer(text="You'll receive a notification when the updated picks notification arrives")
            await ctx.reply(embed=embed)
            update_status("github_dispatch", "Dashboard update triggered via Discord !update command", 1500)
        else:
            await ctx.reply(f"❌ GitHub dispatch failed: {r.status_code}\n```\n{r.text[:300]}\n```")
    except Exception as e:
        await ctx.reply(f"❌ Error triggering workflow: {e}")


@bot.command(name='fc-pro', aliases=['fcpro', 'pro'])
async def fc_pro(ctx):
    """Show FC-CRYPTO PRO top actionable picks from all trading systems."""
    FC_PRO_FILE = BASE_DIR.parent / "data" / "fc_crypto_pro_picks.json"
    FC_PRO_RAW_URL = "https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/data/fc_crypto_pro_picks.json"

    data = None
    # Try fetching latest from GitHub first (always up to date)
    try:
        resp = requests.get(FC_PRO_RAW_URL, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
    except Exception:
        pass

    # Fallback to local file
    if data is None and FC_PRO_FILE.exists():
        try:
            with open(FC_PRO_FILE) as f:
                data = json.load(f)
        except Exception:
            pass

    if data is None:
        await ctx.reply("❌ No FC-PRO data yet. Waiting for first scan cycle.")
        return

    picks = data.get("picks", [])
    generated = data.get("generated_at", "")
    system_wrs = data.get("system_wrs", {})
    filters = data.get("filters", {})

    if not picks:
        embed = discord.Embed(
            title="FC-CRYPTO PRO — No Qualifying Picks",
            description="All systems scanned. No picks pass the quality filter right now.",
            color=0x888888,
        )
        embed.set_footer(text=f"Last scan: {generated[:19].replace('T', ' ')} UTC")
        await ctx.send(embed=embed)
        return

    qualified = [f"{v['name']} ({v['wins']}W/{v['losses']}L, {v['wr']*100:.0f}%)" for v in system_wrs.values() if v.get("qualified")]

    def _fmt_price(val):
        """Format price without scientific notation."""
        if val is None or val == 0:
            return "$0"
        val = float(val)
        if val >= 1000:
            return f"${val:,.2f}"
        elif val >= 1:
            return f"${val:.4f}"
        elif val >= 0.001:
            return f"${val:.6f}"
        else:
            return f"${val:.10f}"

    def _fmt_time(iso_str):
        """Convert UTC ISO string to EST display."""
        try:
            from datetime import datetime, timezone, timedelta
            EST = timezone(timedelta(hours=-5))
            dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
            return dt.astimezone(EST).strftime("%b %d, %Y %I:%M %p EST")
        except Exception:
            return iso_str[:16].replace("T", " ") + " UTC"

    gen_display = _fmt_time(generated)

    # Build embeds — pack picks into pages, each under 4096 char limit
    pages = []
    current_lines = []
    current_len = 0
    MAX_DESC = 3800

    for p in picks:
        emoji = "\U0001f4c8" if p["direction"] == "LONG" else "\U0001f4c9"
        room_pct = p.get("entry_room_pct", 0)
        room_bar = "\u2588" * int(room_pct / 10) + "\u2591" * (10 - int(room_pct / 10))
        conflict_line = f"\n  \u2694\ufe0f *{p['conflict_warning']}*" if p.get("conflict_warning") else ""
        tier_badge = " \U0001f3c6" if p.get("tier") == "pro" else ""

        # System W/L
        sys_data = system_wrs.get(p.get("system_id", ""), {})
        sys_w = sys_data.get("wins", 0)
        sys_l = sys_data.get("losses", 0)
        sys_wr_str = f"{sys_w}W/{sys_l}L, {p['system_wr']}% WR"

        # Strategy W/L
        strat_w = p.get("strat_wins", 0)
        strat_l = p.get("strat_losses", 0)
        strat_total = p.get("strat_total", 0)
        strat_name = p.get("strategy", "?")[:25]
        if strat_total > 0:
            strat_wr = p.get("strat_wr", 0)
            strat_str = f"`{strat_name}` {strat_wr}% ({strat_w}W/{strat_l}L)"
        else:
            strat_str = f"`{strat_name}` *(new)*"

        line = (
            f"**{emoji} {p['symbol']}** {p['direction']} \u2014 {p['system']}{tier_badge} ({sys_wr_str})\n"
            f"  Entry: {_fmt_price(p['entry_price'])} \u2192 TP: {_fmt_price(p['tp_price'])} (+{p['tp_pct']}%)\n"
            f"  Now: {_fmt_price(p['current_price'])} | Room to TP: {room_bar} {room_pct}%\n"
            f"  SL: {_fmt_price(p['sl_price'])} (-{p['sl_pct']}%) | R:R {p['risk_reward']} | {strat_str}"
            f"{conflict_line}"
        )
        line_len = len(line) + 2
        if current_len + line_len > MAX_DESC and current_lines:
            pages.append(current_lines)
            current_lines = []
            current_len = 0
        current_lines.append(line)
        current_len += line_len

    if current_lines:
        pages.append(current_lines)

    # Send first page as reply
    first_desc = "\n\n".join(pages[0])
    embed = discord.Embed(
        title=f"🏆 FC-CRYPTO PRO v2.0 — {len(picks)} Quality Picks",
        description=first_desc[:4090],
        color=0x22c55e,  # Green — conflicts are now auto-resolved
    )
    if len(pages) > 1:
        embed.set_footer(text=f"Page 1/{len(pages)} \u2014 showing {len(pages[0])}/{len(picks)} picks")
    else:
        embed.set_footer(text=f"Showing all {len(picks)} picks | {gen_display}")
    msg = await ctx.reply(embed=embed)

    # Send remaining pages as follow-up messages
    for i, page in enumerate(pages[1:], start=2):
        desc = "\n\n".join(page)
        embed = discord.Embed(
            title=f"📋 FC-PRO v2.0 — Page {i}/{len(pages)}",
            description=desc[:4090],
            color=0x22c55e if i % 2 == 1 else 0x3b82f6,
        )
        if i == len(pages):
            # Last page — add summary footer
            min_wr = filters.get("min_system_wr", 0.5)
            summary = f"**Filters:** WR>{min_wr*100:.0f}% | Qualified: {', '.join(qualified) or 'None'}"
            embed.description = desc[:3900] + f"\n\n━━━━━━━━━━━━\n{summary}"
            embed.set_footer(text=f"FC-PRO v2.0 | Quality Gates + Auto-Resolution | {gen_display}")
        else:
            embed.set_footer(text=f"Page {i}/{len(pages)} \u2014 scroll down for more")
        await ctx.send(embed=embed)

    # Summary line
    longs = sum(1 for p in picks if p["direction"] == "LONG")
    shorts = len(picks) - longs
    resolved = sum(1 for p in picks if p.get("conflict_warning"))
    resolved_str = f"\n\u2694\ufe0f {resolved} conflicts auto-resolved (higher WR system wins)" if resolved else ""
    await ctx.send(f"\U0001f4ca **Summary:** {len(picks)} quality picks ({longs} LONG, {shorts} SHORT) from {', '.join(qualified) or 'no qualified systems'}. Data from {gen_display}.{resolved_str}")


# ─── !fc-bundle command ───

@bot.command(name='fc-bundle', aliases=['fcbundle', 'bundle'])
async def fc_bundle(ctx):
    """Show top performing Bundle Babies with forward test data."""
    loading = await ctx.send("Loading bundle data...")

    try:
        # Import the bundle message generator
        sys.path.insert(0, str(BASE_DIR.parent))
        from discord_bundle_baby import generate_discord_message as gen_bundle_msg
        msg = gen_bundle_msg()
    except Exception as e:
        await loading.edit(content=f"Error loading bundles: {e}")
        return

    await loading.delete()

    # Send in chunks (Discord 2000 char limit)
    while msg:
        if len(msg) <= 2000:
            await ctx.send(msg)
            break
        split = msg.rfind('\n\n', 0, 2000)
        if split == -1:
            split = msg.rfind('\n', 0, 2000)
        if split == -1:
            split = 2000
        await ctx.send(msg[:split])
        msg = msg[split:]


# ─── !fc-baby command ───
# Usage: !fc-baby        → page 1 (picks 1-10)
#        !fc-baby 2      → page 2 (picks 11-20)
#        !fc-baby all    → all picks across multiple messages

@bot.command(name='fc-baby', aliases=['fcbaby', 'baby'])
async def fc_baby(ctx, page: str = "1"):
    """Show forward-testing baby strategies. Use !fc-baby 2 for page 2, !fc-baby all for everything."""
    loading = await ctx.send(":mag: Loading baby strat data...")

    try:
        sys.path.insert(0, str(BASE_DIR.parent))
        from discord_baby_forward_test import generate_messages
        all_msgs = generate_messages()
    except Exception as e:
        await loading.edit(content=f"Error loading baby strats: {e}")
        return

    await loading.delete()

    if page.lower() == "all":
        for msg in all_msgs:
            await ctx.send(msg)
    else:
        try:
            pg = max(1, int(page))
        except ValueError:
            pg = 1
        # Each message is roughly one "page" — show requested page
        total_pages = len(all_msgs)
        if pg > total_pages:
            await ctx.send(f"Page {pg} doesn't exist. There are {total_pages} page(s). Use `!fc-baby all` for everything.")
            return
        await ctx.send(all_msgs[pg - 1])
        if total_pages > 1:
            await ctx.send(f"*Page {pg}/{total_pages} — use `!fc-baby {pg+1 if pg < total_pages else 'all'}` for more*")


# ─── !fc-fresh command ───
# Usage: !fc-fresh       → page 1
#        !fc-fresh 2     → page 2
#        !fc-fresh all   → all picks

@bot.command(name='fc-fresh', aliases=['fcfresh', 'fresh', 'freshpicks'])
async def fc_fresh(ctx, page: str = "1"):
    """Show active baby-bundle picks with live prices + Room to TP. Use !fc-fresh 2 for page 2."""
    loading = await ctx.send(":mag: Loading freshpicks...")

    try:
        sys.path.insert(0, str(BASE_DIR.parent))
        from discord_freshpicks_baby import generate_plain_messages
        all_msgs = generate_plain_messages()
    except Exception as e:
        await loading.edit(content=f"Error loading freshpicks: {e}")
        return

    await loading.delete()

    if page.lower() == "all":
        for msg in all_msgs:
            await ctx.send(msg)
    else:
        try:
            pg = max(1, int(page))
        except ValueError:
            pg = 1
        total_pages = len(all_msgs)
        if pg > total_pages:
            await ctx.send(f"Page {pg} doesn't exist. There are {total_pages} page(s). Use `!fc-fresh all` for everything.")
            return
        await ctx.send(all_msgs[pg - 1])
        if total_pages > 1:
            await ctx.send(f"*Page {pg}/{total_pages} — use `!fc-fresh {pg+1 if pg < total_pages else 'all'}` for more*")


if __name__ == "__main__":
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except discord.errors.PrivilegedIntentsRequired:
        print("[WARN] Message Content Intent not enabled — falling back to mention prefix (@bot command)")
        print("[WARN] Enable Message Content Intent at https://discord.com/developers/applications/ for ! prefix commands")
        intents.message_content = False
        # Recreate bot without privileged intent — users must @mention the bot
        bot2 = commands.Bot(command_prefix=commands.when_mentioned, intents=intents)

        # Re-register all commands on the fallback bot
        import copy
        for cmd in list(bot.commands):
            bot2.add_command(copy.copy(cmd))

        @bot2.event
        async def on_ready():
            print(f'{bot2.user} logged in (MENTION-ONLY MODE) | ML Channel: {ML_CHANNEL_ID}')
            print(f'Commands: @{bot2.user.name} fc-pro, @{bot2.user.name} refresh, etc.')

        bot2.run(DISCORD_BOT_TOKEN)