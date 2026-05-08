#!/usr/bin/env python3
"""
#24 Discord Community Bot - Posts updates and responds to commands.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "orchestrator"))

import discord
from discord.ext import commands, tasks
from agent_cms import ContentRegistry

TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
PREFIX = os.getenv("DISCORD_PREFIX", "!")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=PREFIX, intents=intents)
registry = ContentRegistry()


@bot.event
async def on_ready():
    print(f"Discord bot logged in as {bot.user}")
    auto_post.start()


@bot.command()
async def latest(ctx):
    """Show latest content."""
    articles = registry.find(content_type="article", status="published", limit=3)
    chapters = registry.find(content_type="novel_chapter", status="published", limit=2)

    msg = "📚 **Nội dung mới nhất:**\n\n"
    msg += "📝 **Bài viết:**\n"
    for a in articles:
        msg += f"• [{a['title']}](https://tuzy.vn{a['url_path']})\n"

    msg += "\n📖 **Chương truyện:**\n"
    for c in chapters:
        msg += f"• {c['title']} - {c['word_count']} chữ\n"

    await ctx.send(msg)


@bot.command()
async def novel(ctx, *, name: str = ""):
    """Show novel info."""
    if not name:
        chapters = registry.find(content_type="novel_chapter", limit=5)
        msg = "📖 **Truyện gần đây:**\n"
        for c in chapters:
            msg += f"• {c['title']}\n"
        await ctx.send(msg)
        return

    # Find by character name or title
    await ctx.send(f"🔍 Tìm kiếm truyện: {name}")


@bot.command()
async def character(ctx, *, name: str):
    """Show character info."""
    await ctx.send(f"👤 Thông tin nhân vật: {name} (đang phát triển)")


@tasks.loop(minutes=30)
async def auto_post():
    """Auto-post new content to announcement channel."""
    channel_id = os.getenv("DISCORD_ANNOUNCE_CHANNEL")
    if not channel_id:
        return

    channel = bot.get_channel(int(channel_id))
    if not channel:
        return

    # Check for new content in last 30 minutes
    # This is a simplified version
    pass


if __name__ == "__main__":
    if not TOKEN:
        print("ERROR: DISCORD_BOT_TOKEN not set")
        sys.exit(1)
    bot.run(TOKEN)
