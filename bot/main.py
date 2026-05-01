"""Hunt: Showdown lobby bot.

Spawns an ephemeral voice channel for whoever joins the hub channel,
deletes it when everyone leaves, and writes the current Hunt: Showdown
lobby code into the voice channel's "voice status" line. Codes arrive
either from the companion app (HTTP API) or from /setcode.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from typing import Optional

import aiohttp
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from storage import Storage


load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("huntbot")


DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
GUILD_ID = int(os.environ["GUILD_ID"])
HUB_CHANNEL_ID = int(os.environ["HUB_CHANNEL_ID"])
CATEGORY_ID = int(os.environ["CATEGORY_ID"]) if os.environ.get("CATEGORY_ID") else None
API_HOST = os.environ.get("API_HOST", "0.0.0.0")
API_PORT = int(os.environ.get("API_PORT", "8765"))
PUBLIC_API_URL = os.environ.get("PUBLIC_API_URL", f"http://127.0.0.1:{API_PORT}")
LOBBY_NAME_TEMPLATE = os.environ.get("LOBBY_NAME_TEMPLATE", "Лобби ({nick})")
EMPTY_GRACE_SECONDS = int(os.environ.get("EMPTY_GRACE_SECONDS", "15"))

CODE_RE = re.compile(r"^\d{4,8}$")
STORAGE = Storage(os.path.join(os.path.dirname(__file__), "state.json"))

# Pending deletion timers, keyed by channel id, so we don't delete a lobby
# the instant the last person disconnects (gives a grace window).
_pending_delete: dict[int, asyncio.Task] = {}


intents = discord.Intents.default()
intents.guilds = True
intents.voice_states = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)


# ---------- Discord helpers ----------

async def _set_voice_status(channel_id: int, status: str) -> bool:
    """Set the channel's voice status via raw HTTP (not in discord.py yet)."""
    url = f"https://discord.com/api/v10/channels/{channel_id}/voice-status"
    headers = {
        "Authorization": f"Bot {DISCORD_TOKEN}",
        "Content-Type": "application/json",
    }
    async with aiohttp.ClientSession() as session:
        async with session.put(url, headers=headers, json={"status": status}) as resp:
            if resp.status in (200, 204):
                return True
            body = await resp.text()
            log.warning("voice-status PUT failed: %s %s", resp.status, body)
            return False


def _lobby_name(member: discord.Member) -> str:
    nick = member.display_name
    name = LOBBY_NAME_TEMPLATE.format(nick=nick)
    return name[:100]  # Discord channel name limit


async def _create_lobby(member: discord.Member) -> Optional[discord.VoiceChannel]:
    guild = member.guild
    hub = guild.get_channel(HUB_CHANNEL_ID)
    if not isinstance(hub, discord.VoiceChannel):
        log.error("Hub channel %s is not a voice channel", HUB_CHANNEL_ID)
        return None

    category = guild.get_channel(CATEGORY_ID) if CATEGORY_ID else hub.category
    overwrites = {
        member: discord.PermissionOverwrite(manage_channels=True, move_members=True),
    }
    channel = await guild.create_voice_channel(
        name=_lobby_name(member),
        category=category if isinstance(category, discord.CategoryChannel) else None,
        overwrites=overwrites,
        bitrate=hub.bitrate,
        user_limit=hub.user_limit or 0,
        reason=f"Hunt lobby for {member} ({member.id})",
    )
    STORAGE.set_lobby(member.id, channel.id)
    log.info("Created lobby %s for %s", channel.id, member)
    return channel


async def _delete_lobby_now(channel: discord.VoiceChannel) -> None:
    if channel.members:
        return  # someone re-joined during the grace window
    owner_id = STORAGE.owner_of(channel.id)
    try:
        await channel.delete(reason="Hunt lobby empty")
        log.info("Deleted empty lobby %s", channel.id)
    except discord.NotFound:
        pass
    except discord.HTTPException as e:
        log.warning("Failed to delete lobby %s: %s", channel.id, e)
        return
    if owner_id is not None:
        STORAGE.clear_lobby(owner_id)


async def _schedule_delete(channel: discord.VoiceChannel) -> None:
    existing = _pending_delete.get(channel.id)
    if existing and not existing.done():
        return

    async def _runner():
        try:
            await asyncio.sleep(EMPTY_GRACE_SECONDS)
            fresh = bot.get_channel(channel.id)
            if isinstance(fresh, discord.VoiceChannel) and not fresh.members:
                await _delete_lobby_now(fresh)
        finally:
            _pending_delete.pop(channel.id, None)

    _pending_delete[channel.id] = asyncio.create_task(_runner())


def _cancel_delete(channel_id: int) -> None:
    task = _pending_delete.pop(channel_id, None)
    if task and not task.done():
        task.cancel()


# ---------- Discord events ----------

@bot.event
async def on_ready():
    log.info("Logged in as %s (%s)", bot.user, bot.user.id if bot.user else "?")
    try:
        guild = discord.Object(id=GUILD_ID)
        bot.tree.copy_global_to(guild=guild)
        synced = await bot.tree.sync(guild=guild)
        log.info("Synced %d guild commands", len(synced))
    except Exception as e:
        log.exception("Slash command sync failed: %s", e)


@bot.event
async def on_voice_state_update(
    member: discord.Member,
    before: discord.VoiceState,
    after: discord.VoiceState,
):
    before_id = before.channel.id if before.channel else None
    after_id = after.channel.id if after.channel else None

    # Joined the hub: spawn a lobby and move them.
    if after_id == HUB_CHANNEL_ID and before_id != HUB_CHANNEL_ID:
        existing = STORAGE.get_lobby(member.id)
        target = bot.get_channel(existing) if existing else None
        if not isinstance(target, discord.VoiceChannel):
            target = await _create_lobby(member)
        if target is not None:
            try:
                await member.move_to(target, reason="Hunt lobby spawn")
            except discord.HTTPException as e:
                log.warning("Failed to move %s to %s: %s", member, target, e)

    # Re-entered an existing lobby: cancel any pending deletion.
    if after_id is not None and after_id in _pending_delete:
        _cancel_delete(after_id)

    # Left a lobby that's now empty: schedule deletion.
    if before_id is not None and before_id != after_id and before_id != HUB_CHANNEL_ID:
        owner_id = STORAGE.owner_of(before_id)
        if owner_id is None:
            return  # not a lobby we own
        ch = bot.get_channel(before_id)
        if isinstance(ch, discord.VoiceChannel) and not ch.members:
            await _schedule_delete(ch)


# ---------- Slash commands ----------

@bot.tree.command(name="link", description="Получить токен для companion-приложения")
async def link_cmd(interaction: discord.Interaction):
    token = STORAGE.issue_token(interaction.user.id)
    msg = (
        "Токен для Hunt Code Fetcher (companion):\n"
        f"```\n{token}\n```"
        f"API endpoint: `{PUBLIC_API_URL}`\n\n"
        "Открой companion-приложение → иконка в трее → **Settings** и вставь оба значения. "
        "Токен одноразовый: повторный `/link` его перевыпустит."
    )
    try:
        await interaction.user.send(msg)
        await interaction.response.send_message(
            "Отправил токен в личные сообщения.", ephemeral=True
        )
    except discord.Forbidden:
        await interaction.response.send_message(msg, ephemeral=True)


@bot.tree.command(name="unlink", description="Отозвать токен companion-приложения")
async def unlink_cmd(interaction: discord.Interaction):
    STORAGE.revoke_token(interaction.user.id)
    await interaction.response.send_message("Токен отозван.", ephemeral=True)


@bot.tree.command(name="setcode", description="Вручную записать код лобби в статус канала")
@app_commands.describe(code="Код лобби Hunt: Showdown (4-8 цифр)")
async def setcode_cmd(interaction: discord.Interaction, code: str):
    code = code.strip()
    if not CODE_RE.match(code):
        await interaction.response.send_message(
            "Код должен состоять из 4-8 цифр.", ephemeral=True
        )
        return
    channel_id = STORAGE.get_lobby(interaction.user.id)
    if not channel_id:
        await interaction.response.send_message(
            "У тебя нет активного лобби. Зайди в hub-канал, чтобы создать его.",
            ephemeral=True,
        )
        return
    ok = await _set_voice_status(channel_id, f"Код лобби: {code}")
    await interaction.response.send_message(
        f"{'Готово' if ok else 'Не удалось'}: код `{code}`.", ephemeral=True
    )


@bot.tree.command(name="clearcode", description="Очистить статус канала-лобби")
async def clearcode_cmd(interaction: discord.Interaction):
    channel_id = STORAGE.get_lobby(interaction.user.id)
    if not channel_id:
        await interaction.response.send_message("Нет активного лобби.", ephemeral=True)
        return
    ok = await _set_voice_status(channel_id, "")
    await interaction.response.send_message(
        "Готово." if ok else "Не удалось.", ephemeral=True
    )


# ---------- HTTP API for companion ----------

async def http_post_code(request: web.Request) -> web.Response:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return web.json_response({"error": "missing bearer token"}, status=401)
    token = auth.removeprefix("Bearer ").strip()
    user_id = STORAGE.user_for_token(token)
    if user_id is None:
        return web.json_response({"error": "invalid token"}, status=401)

    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "bad json"}, status=400)

    code = str(data.get("code", "")).strip()
    if not CODE_RE.match(code):
        return web.json_response({"error": "code must be 4-8 digits"}, status=400)

    channel_id = STORAGE.get_lobby(user_id)
    if not channel_id:
        return web.json_response({"error": "no active lobby"}, status=409)

    ok = await _set_voice_status(channel_id, f"Код лобби: {code}")
    if not ok:
        return web.json_response({"error": "discord rejected status update"}, status=502)
    return web.json_response({"ok": True, "channel_id": channel_id, "code": code})


async def http_health(_: web.Request) -> web.Response:
    return web.json_response({"ok": True})


def build_http_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/health", http_health)
    app.router.add_post("/code", http_post_code)
    return app


async def run_http():
    app = build_http_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, API_HOST, API_PORT)
    await site.start()
    log.info("HTTP API listening on %s:%s", API_HOST, API_PORT)
    # Keep running until cancelled
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await runner.cleanup()


# ---------- Entrypoint ----------

async def main():
    async with bot:
        asyncio.create_task(run_http())
        await bot.start(DISCORD_TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
