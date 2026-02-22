#!/usr/bin/env python3
"""
Claude Gainer Discord Bot — Enhanced v2.0
==========================================
Commands:
  !refresh   — Request an on-demand scan (lock-safe, shows ETA)
  !dashboard — Link to the live web dashboard
  !status    — Show current picks summary + next scheduled run
  !update    — Trigger dashboard update via GitHub Actions dispatch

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

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)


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
    print(f'Commands: !refresh, !dashboard, !status, !update')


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


if __name__ == "__main__":
    bot.run(DISCORD_BOT_TOKEN)