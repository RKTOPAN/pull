import secrets
import asyncio
import threading
import uvicorn
import discord
from discord import app_commands
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse 
import httpx
import json
import os

# ── Config ────────────────────────────────────────────────────────────────────
CLIENT_ID     = "1484562135680815155"
CLIENT_SECRET = "2o508sIYizrhQ_Ip6H-PWRCwgH3Uzie4"
BOT_TOKEN     = "MTQ4NDU2MjEzNTY4MDgxNTE1NQ.GwwcFG.iQIQ-KTQm76troMdKSLJ4A44hsRqF0lYF8Adms"
GUILD_ID      = 1244199149126291477
REDIRECT_URI  = "http://localhost:8000/callback"
DISCORD_API   = "https://discord.com/api/v10"

# ── Persistent storage ────────────────────────────────────────────────────────
STORAGE_FILE = "verified_users.json"

def load_verified() -> list[dict]:
    if os.path.exists(STORAGE_FILE):
        with open(STORAGE_FILE, "r") as f:
            return json.load(f)
    return []

def save_verified(data: list[dict]):
    with open(STORAGE_FILE, "w") as f:
        json.dump(data, f, indent=2)

all_verified: list[dict] = load_verified()
pending_states: dict[str, int] = {}
verified_states: dict[str, str] = {}

# ── FastAPI ───────────────────────────────────────────────────────────────────
api = FastAPI()

async def refresh_token(user: dict) -> str | None:
    async with httpx.AsyncClient() as client:
        res = await client.post(
            f"{DISCORD_API}/oauth2/token",
            data={
                "client_id":     CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "grant_type":    "refresh_token",
                "refresh_token": user["refresh_token"],
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if res.status_code == 200:
            data = res.json()
            user["access_token"]  = data["access_token"]
            user["refresh_token"] = data["refresh_token"]
            save_verified(all_verified)
            return data["access_token"]
    return None


@api.get("/callback")
async def callback(code: str, state: str = None):
    try:
        async with httpx.AsyncClient() as client:
            token_res = await client.post(
                f"{DISCORD_API}/oauth2/token",
                data={
                    "client_id":     CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                    "grant_type":    "authorization_code",
                    "code":          code,
                    "redirect_uri":  REDIRECT_URI,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            token_res.raise_for_status()
            token_data        = token_res.json()
            access_token      = token_data["access_token"]
            refresh_token_val = token_data["refresh_token"]

            user_res = await client.get(
                f"{DISCORD_API}/users/@me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            user_res.raise_for_status()
            user_data = user_res.json()
            user_id   = user_data["id"]
            username  = user_data.get("username", "Unknown")

            existing = next((u for u in all_verified if u["user_id"] == user_id), None)
            if existing:
                existing["access_token"]  = access_token
                existing["refresh_token"] = refresh_token_val
            else:
                all_verified.append({
                    "user_id":       user_id,
                    "username":      username,
                    "access_token":  access_token,
                    "refresh_token": refresh_token_val,
                })
            save_verified(all_verified)

            await client.put(
                f"{DISCORD_API}/guilds/{GUILD_ID}/members/{user_id}",
                json={"access_token": access_token},
                headers={
                    "Authorization": f"Bot {BOT_TOKEN}",
                    "Content-Type":  "application/json",
                },
            )

            # Assign verified role
            role_res = await client.put(
                f"{DISCORD_API}/guilds/1244199149126291477/members/{user_id}/roles/1465409871817080863",
                headers={
                    "Authorization": f"Bot {BOT_TOKEN}",
                    "Content-Type":  "application/json",
                },
            )
            print(f"Role assign: {role_res.status_code} - {role_res.text}")

        if state:
            verified_states[state] = user_id

    except Exception as e:
        print(f"❌ Callback error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    return HTMLResponse(content=f"""
<!DOCTYPE html>
<html>
<head>
    <title>Verified!</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background: #313338;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            font-family: 'gg sans', 'Noto Sans', Arial, sans-serif;
        }}
        .card {{
            background: #2b2d31;
            border-radius: 16px;
            padding: 48px 40px;
            text-align: center;
            width: 420px;
            box-shadow: 0 8px 32px rgba(0,0,0,0.4);
        }}
        .icon {{ font-size: 48px; margin-bottom: 16px; }}
        h1 {{ color: #fff; font-size: 22px; margin-bottom: 8px; }}
        p {{ color: #b5bac1; font-size: 14px; line-height: 1.6; margin-bottom: 16px; }}
        .btn {{
            display: inline-block;
            background: #5865F2;
            color: #fff;
            font-size: 14px;
            font-weight: 600;
            padding: 12px 24px;
            border-radius: 8px;
            text-decoration: none;
            margin-top: 8px;
            cursor: pointer;
            border: none;
        }}
        .btn:hover {{ background: #4752c4; }}
        .skip {{
            color: #6d6f78;
            font-size: 12px;
            margin-top: 16px;
            cursor: pointer;
            display: block;
        }}
        .skip:hover {{ color: #b5bac1; }}
        .divider {{
            border: none;
            border-top: 1px solid #3f4147;
            margin: 24px 0;
        }}
        .step {{
            display: flex;
            align-items: center;
            gap: 12px;
            text-align: left;
            margin-bottom: 12px;
        }}
        .step-num {{
            background: #5865F2;
            color: #fff;
            width: 24px;
            height: 24px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 700;
            flex-shrink: 0;
        }}
        .step-num.done {{ background: #248046; }}
        .step-text {{ color: #b5bac1; font-size: 13px; }}
        .step-text.done {{ color: #57F287; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="icon">🎉</div>
        <h1>Almost done!</h1>
        <p>You've been added to the server. Now add the app to use commands anywhere.</p>
        <div class="step">
            <div class="step-num done">✓</div>
            <div class="step-text done">Joined the server</div>
        </div>
        <div class="step">
            <div class="step-num">2</div>
            <div class="step-text">Add app to your Discord account</div>
        </div>
        <hr class="divider">
        <a class="btn" href="https://discord.com/oauth2/authorize?client_id={CLIENT_ID}&scope=applications.commands&integration_type=1" target="_blank">
            ➕ Add App to My Account
        </a>
        <span class="skip" onclick="window.close()">Skip and close tab</span>
    </div>
</body>
</html>
""")

# ── Discord Bot ───────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.members = True
bot = discord.Client(intents=intents)
tree = app_commands.CommandTree(bot)


@bot.event
async def on_ready():
    try:
        synced = await tree.sync()
        print(f"✅ Bot ready: {bot.user}")
        print(f"✅ Synced {len(synced)} commands globally")
        print(f"📋 Loaded {len(all_verified)} verified users from storage")
    except Exception as e:
        print(f"❌ Sync failed: {e}")

# ── /setup ────────────────────────────────────────────────────────────────────
@tree.command(name="setup", description="Post the verification panel in this channel")
@app_commands.checks.has_permissions(administrator=True)
async def setup(interaction: discord.Interaction):
    state = secrets.token_urlsafe(16)
    oauth_url = (
    f"https://discord.com/oauth2/authorize"
    f"?client_id={CLIENT_ID}"
    f"&redirect_uri={REDIRECT_URI}"
    "&response_type=code"
    "&scope=identify%20guilds.join"
    "&disable_guild_select=true"
    f"&state={state}"
)

    guild = interaction.guild
    embed = discord.Embed(
        title="🔐 Verify to Access the Server",
        description=(
            "Welcome! To gain access to the server you need to verify your Discord account.\n\n"
            "**How to verify:**\n"
            "1. Click the button below\n"
            "2. Authorize with Discord\n"
            "3. You'll be added instantly\n\n"
            "✔️ **VERIFY NOW!**"
        ),
        color=0x5865F2
    )
    if guild and guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
        embed.set_footer(text=f"{guild.name} • Verification System", icon_url=guild.icon.url)
    else:
        embed.set_footer(text="Verification System")

    embed.set_image(url="https://media.discordapp.net/attachments/1465410281596256411/1481412375235006606/IMG_4167.png?ex=69be6d09&is=69bd1b89&hm=e7f5cdb9ca55e4b83a98dc504566140b89c827637a4a9712f34cf4a8df0907f6&=&format=webp&quality=lossless&width=1043&height=695")

    view = VerifyView(oauth_url)
    await interaction.channel.send(embed=embed, view=view)
    await interaction.response.send_message("✅ Verification panel posted!", ephemeral=True)


# ── /bring ────────────────────────────────────────────────────────────────────
@tree.command(name="bring", description="Bring verified members to the server")
@app_commands.describe(amount="How many verified members to bring (e.g. 50)")
@app_commands.checks.has_permissions(administrator=True)
async def bring(interaction: discord.Interaction, amount: int):
    await interaction.response.defer(ephemeral=True)

    guild_id = interaction.guild.id  # ← uses the server the command was run in

    if not all_verified:
        await interaction.followup.send("❌ No verified users to bring.", ephemeral=True)
        return

    if amount > len(all_verified):
        amount = len(all_verified)

    to_bring  = all_verified[:amount]
    success   = 0
    failed    = 0
    refreshed = 0

    progress_embed = discord.Embed(
        title="⏳ Bringing Members...",
        description=f"Adding **{amount}** members, please wait...",
        color=0xFEE75C
    )
    await interaction.followup.send(embed=progress_embed, ephemeral=True)

    async with httpx.AsyncClient() as client:
        for user in to_bring:
            add_res = await client.put(
                f"{DISCORD_API}/guilds/{guild_id}/members/{user['user_id']}",  # ← guild_id not GUILD_ID
                json={"access_token": user["access_token"]},
                headers={
                    "Authorization": f"Bot {BOT_TOKEN}",
                    "Content-Type":  "application/json",
                },
            )
            print(f"👤 User {user['user_id']}: {add_res.status_code} - {add_res.text}")

            if add_res.status_code == 401:
                new_token = await refresh_token(user)
                if new_token:
                    refreshed += 1
                    retry = await client.put(
                        f"{DISCORD_API}/guilds/{guild_id}/members/{user['user_id']}",
                        json={"access_token": new_token},
                        headers={
                            "Authorization": f"Bot {BOT_TOKEN}",
                            "Content-Type":  "application/json",
                        },
                    )
                    if retry.status_code in (201, 204):
                        success += 1
                    else:
                        failed += 1
                else:
                    failed += 1
            elif add_res.status_code in (201, 204):
                success += 1
            else:
                failed += 1

            await asyncio.sleep(0.5)

    guild = bot.get_guild(guild_id)
    member_count = guild.member_count if guild else "?"

    result_embed = discord.Embed(
        title="✅ Bring Complete",
        description=(
            f"Attempted to bring **{len(to_bring)}** members.\n\n"
            f"✅ Successfully added: **{success}**\n"
            f"🔄 Tokens refreshed: **{refreshed}**\n"
            f"❌ Failed: **{failed}**\n\n"
            f"👥 Server now at **{member_count:,} members**"
        ),
        color=0x57F287
    )
    await interaction.edit_original_response(embed=result_embed)
# ── /stats ────────────────────────────────────────────────────────────────────
@tree.command(name="stats", description="Show how many users are verified")
@app_commands.checks.has_permissions(administrator=True)
async def stats(interaction: discord.Interaction):
    guild = bot.get_guild(GUILD_ID)
    member_count = guild.member_count if guild else "?"

    embed = discord.Embed(
        title="📊 Stats",
        description=(
            f"📋 Verified users stored: **{len(all_verified):,}**\n"
            f"👥 Current server members: **{member_count:,}**"
        ),
        color=0x5865F2
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ── Button view ───────────────────────────────────────────────────────────────
class VerifyView(discord.ui.View):
    def __init__(self, oauth_url: str):
        super().__init__(timeout=None)
        self.add_item(discord.ui.Button(
            label="✅ Verify & Join",
            style=discord.ButtonStyle.link,
            url=oauth_url,
            emoji="🔗"
        ))


# ── Wait for verify task ──────────────────────────────────────────────────────
async def wait_for_verify(state: str, interaction: discord.Interaction, target: discord.User):
    for _ in range(300):
        await asyncio.sleep(1)
        if state in verified_states:
            guild = bot.get_guild(GUILD_ID)
            member_count = guild.member_count if guild else "?"
            success_embed = discord.Embed(
                title="✅ Verified!",
                description=(
                    f"{target.mention} has been added to the server!\n\n"
                    f"👥 Now at **{member_count:,} members**"
                ),
                color=0x57F287
            )
            await interaction.edit_original_response(embed=success_embed, view=None)
            verified_states.pop(state, None)
            pending_states.pop(state, None)
            return

    expired_embed = discord.Embed(
        title="❌ Link Expired",
        description="The verification link expired. Run `/setup` again to get a new panel.",
        color=0xED4245
    )
    await interaction.edit_original_response(embed=expired_embed, view=None)
    pending_states.pop(state, None)


# ── Run both together ─────────────────────────────────────────────────────────
def run_api():
    uvicorn.run(api, host="0.0.0.0", port=8000)

async def main():
    thread = threading.Thread(target=run_api, daemon=True)
    thread.start()
    async with bot:
        await bot.start(BOT_TOKEN)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"Error: {e}")
        input("Press Enter to exit...")