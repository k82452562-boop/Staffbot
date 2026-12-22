import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import os
import time
import asyncio
import re
from datetime import datetime, timedelta
from flask import Flask, render_template  # أضف هذا السطر
from threading import Thread              # وأضف هذا السطر


# ----------------------------------------------------
# 1. إعدادات بوت ديسكورد الأساسية والصلاحيات المطلقة
# ----------------------------------------------------
TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = ("!", ".")

# الأونرات والمسؤولون بصلاحيات كاملة على كل شيء
OWNER_IDS = [
    391638472022163456,  # الأيدي الأول
    1451727924293275679 # الأيدي الثاني
]

PROMOTION_ALERT_USER_IDS = [
    1583896258660270260,
    391638472022163456
]

POINTS_CONTROL_ROLE_ID = 1583896273222770701

ALLOWED_ROLE_IDS = [
    1583896258660270260,  
    1583896273222770701,  
    1583896324573757694   
]

TEAM_1_ROLE_ID = 0  # نظام التيم ملغي
TEAM_2_ROLE_ID = 0  # نظام التيم ملغي

LOG_CHANNEL_ID = 1583896719622414488
NOTIFICATION_CHANNEL_ID = 0   
TICKET_LOG_CHANNEL_ID = 1583896767957704814  
BAN_MODEL_CHANNEL_ID = 1583896698835439758
TIMEOUT_MODEL_CHANNEL_ID = 1583896660189257888
APPLY_SUBMIT_CHANNEL_ID = 1583896324573757694  
APPLY_REVIEW_CHANNEL_ID = 1583896556057399306   # روم مراجعة التقديمات (يُحدد أيديه بشكل مستقل)
IDENTITY_RESULTS_CHANNEL_ID = 1583896556057399306  # روم نتائج الهوية
WARN_CHANNEL_ID = 1583896658348081235           
ADMIN_ROLE_PENG_ID = 1583896324573757694        
EVENT_ANNOUNCE_CHANNEL_ID = 1583896593910857778
DISMISS_LOG_CHANNEL_ID = 0

UNVERIFIED_ROLE_ID = 1583905996227481681      
VERIFIED_ROLE_ID = 1583905995304869989        
BAN_ROLE_ID =  1583896454626279505        

NICKNAME_CHANNEL_ID = 1583896700236337324
NICKNAME_ROLE_ID = 1583906026514681917

WARN_1_ID = 1583896450604204233
WARN_2_ID = 1583896452072079410
WARN_3_ID = 1583896453275844739

BACKUP_CHANNEL_ID = 1583896719622414488

# إعدادات لوحة الرول والتصويت وكود السيرفر والتقييم
ROLEPLAY_PANEL_ROLE_ID = 1583896364184502333
ROLEPLAY_VOTE_CHANNEL_ID = 1583896722327863420
ROLEPLAY_ANNOUNCE_CHANNEL_ID = 1583896587728588900
ROLEPLAY_RATING_CHANNEL_ID = 0
MILITARY_ROLE_ID = 1583896380139638994
ROLEPLAY_MENTION_1_ID = 1583906026514681917
ROLEPLAY_MENTION_2_ID = 1583896380139638994

POINTS_CONFIG = {
    "ticket": 1,
    "warn": 1,
    "timeout": 1,
    "ban": 2,          
    "apply_accept": 1 
}

SPECIAL_PROMOTION_ROLE_ID = 1583896273222770701
NEW_HIRE_EXTRA_ROLE_ID = 0

# سلم الترقيات الإداري المعتمد في منتدى اكسل (من الأدنى إلى الأعلى)
PROMOTION_ROLES = [
    {"role_id": 1583896315736100875, "name": "Admin / +A", "points": 0},
    {"role_id": 1583896289094148399, "name": "Admin / ++A", "points": 100},
    {"role_id": 1583896287575539816, "name": "Admin / +++A", "points": 150},
    {"role_id": 1583896286799597641, "name": "Admin / +B", "points": 200},
    {"role_id": 1583896285532913754, "name": "Admin / ++B", "points": 250},
    {"role_id": 1583896283914182727, "name": "Admin / +C", "points": 300},
    {"role_id": 1583896279237533767, "name": "Admin / ++C", "points": 350},
]
HIGH_COMMAND_ROLE_ID = 1583896273222770701
HIGH_COMMAND_POINTS = 500
JUNIOR_ROLES_LIST = [r["role_id"] for r in PROMOTION_ROLES[:3]]
MIDDLE_ROLES_LIST = [r["role_id"] for r in PROMOTION_ROLES[3:]]
SENIOR_HIGHER_ROLES = [{"role_id": HIGH_COMMAND_ROLE_ID, "points": HIGH_COMMAND_POINTS, "name": "HIGH COMMAND"}]
IDENTITIES_FILE = "identities.json"

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)
DATA_FILE = "points.json"
COOLDOWN_FILE = "cooldowns.json"
BANS_FILE = "active_bans.json"
TEAMS_RESET_FILE = "teams_reset.json"
TEAM_BONUS_FILE = "team_bonuses.json"
TEAM_PERSISTENT_FILE = "team_persistent_scores.json"
TEAM_STATS_RESET_FILE = "team_stats_resets.json"
RATINGS_FILE = "ratings.json"

double_points_end_time = 0
processed_tickets = set()

roleplay_votes_store = {}
server_codes_store = {}
roleplay_ratings_store = {}
last_vote_message_store = {}

active_event = {
    "running": False,
    "activity_type": "",
    "total_pool_points": 0,
    "description": "",
    "end_time": 0,
    "participants": {}
}

def is_admin_or_owner(ctx_or_interaction):
    author = ctx_or_interaction.author if hasattr(ctx_or_interaction, 'author') else ctx_or_interaction.user
    if has_owner_or_control_role(author):
        return True
    return author.guild_permissions.administrator

def is_bot_owner(ctx_or_interaction):
    author = ctx_or_interaction.author if hasattr(ctx_or_interaction, 'author') else ctx_or_interaction.user
    return author.id in OWNER_IDS

def has_owner_or_control_role(member):
    """الأونرات الحاليون أو حامل رتبة الصلاحيات الإدارية الشاملة."""
    return (
        member.id in OWNER_IDS
        or any(role.id == 1583896239471075540 for role in getattr(member, "roles", []))
    )

def can_manage_points(ctx_or_interaction):
    author = ctx_or_interaction.author if hasattr(ctx_or_interaction, 'author') else ctx_or_interaction.user
    if has_owner_or_control_role(author) or author.guild_permissions.administrator:
        return True
    return any(role.id == POINTS_CONTROL_ROLE_ID for role in getattr(author, 'roles', []))

def can_use_roleplay_panel(member: discord.Member) -> bool:
    if member.id in OWNER_IDS or member.guild_permissions.administrator:
        return True
    return any(r.id == ROLEPLAY_PANEL_ROLE_ID for r in getattr(member, 'roles', []))

def load_json(filename):
    if os.path.exists(filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_json(filename, data):
    try:
        temp_file = filename + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_file, filename)
    except Exception as e:
        print(f"❌ خطأ بالحفظ الآمن لملف {filename}: {e}")

def load_data():
    return load_json(DATA_FILE)

def save_data(data, guild=None):
    save_json(DATA_FILE, data)
    if guild:
        bot.loop.create_task(save_file_to_discord(guild, DATA_FILE, "points_backup.json", "النقاط الشخصية"))

def load_ratings():
    return load_json(RATINGS_FILE)

def save_ratings(data, guild=None):
    save_json(RATINGS_FILE, data)
    if guild:
        bot.loop.create_task(save_file_to_discord(guild, RATINGS_FILE, "ratings_backup.json", "سجل التقييمات"))

def load_teams_reset():
    return load_json(TEAMS_RESET_FILE)

def save_teams_reset(data):
    save_json(TEAMS_RESET_FILE, data)

def load_team_bonuses():
    return load_json(TEAM_BONUS_FILE)

def save_team_bonuses(data):
    save_json(TEAM_BONUS_FILE, data)

def load_team_persistent():
    return load_json(TEAM_PERSISTENT_FILE)

def save_team_persistent(data, guild=None):
    save_json(TEAM_PERSISTENT_FILE, data)
    if guild:
        bot.loop.create_task(save_file_to_discord(guild, TEAM_PERSISTENT_FILE, "team_persistent_scores.json", "نقاط التيمات الإجمالية"))
    else:
        for g in bot.guilds:
            bot.loop.create_task(save_file_to_discord(g, TEAM_PERSISTENT_FILE, "team_persistent_scores.json", "نقاط التيمات الإجمالية"))
            break

def load_team_stats_reset():
    return load_json(TEAM_STATS_RESET_FILE)

def save_team_stats_reset(data):
    save_json(TEAM_STATS_RESET_FILE, data)

def load_cooldowns():
    return load_json(COOLDOWN_FILE)

def save_cooldowns(data):
    save_json(COOLDOWN_FILE, data)

def load_bans():
    return load_json(BANS_FILE)

def save_bans(data):
    save_json(BANS_FILE, data)

def parse_duration_to_seconds(duration_str: str) -> int:
    duration_str = duration_str.strip().lower()
    numbers = re.findall(r'\d+', duration_str)
    if not numbers:
        return 86400
    
    val = int(numbers[0])
    if "دقيقة" in duration_str or "دقائق" in duration_str or "m" in duration_str:
        return val * 60
    elif "ساعة" in duration_str or "ساعات" in duration_str or "h" in duration_str:
        return val * 3600
    elif "يوم" in duration_str or "ايام" in duration_str or "أيام" in duration_str or "d" in duration_str:
        return val * 86400
    elif "شهر" in duration_str or "اشهر" in duration_str:
        return val * 86400 * 30
    return val * 86400

async def fetch_data_from_discord():
    try:
        for guild in bot.guilds:
            channel = guild.get_channel(BACKUP_CHANNEL_ID)
            if not channel:
                continue
            async for message in channel.history(limit=50):
                if message.attachments:
                    for att in message.attachments:
                        if att.filename == "points_backup.json" and not os.path.exists(DATA_FILE):
                            await att.save(DATA_FILE)
                        elif att.filename == "team_persistent_scores.json" and not os.path.exists(TEAM_PERSISTENT_FILE):
                            await att.save(TEAM_PERSISTENT_FILE)
                        elif att.filename == "ratings_backup.json" and not os.path.exists(RATINGS_FILE):
                            await att.save(RATINGS_FILE)
        print("✅ تم استرجاع النسخ الاحتياطية السحابية بنجاح تام!")
    except Exception as e:
        print(f"⚠️ خطأ أثناء استرجاع النسخة الاحتياطية: {e}")

async def save_file_to_discord(guild, local_path, target_filename, label_name):
    try:
        channel = guild.get_channel(BACKUP_CHANNEL_ID)
        if not channel:
            return
        if os.path.exists(local_path):
            async for message in channel.history(limit=20):
                if message.author == bot.user and message.attachments:
                    for att in message.attachments:
                        if att.filename == target_filename:
                            try:
                                await message.delete()
                            except:
                                pass
            file = discord.File(local_path, filename=target_filename)
            await channel.send(f"💾 **[حفظ سحابي خارق] تم تأمين نسخة {label_name}:**", file=file)
    except Exception as e:
        print(f"⚠️ خطأ أثناء رفع نسخة {label_name} سحابياً: {e}")

async def send_unified_log(guild, title, description, color=discord.Color.from_rgb(30, 144, 255), fields=None):
    log_channel = guild.get_channel(LOG_CHANNEL_ID)
    if log_channel:
        embed = discord.Embed(title=title, description=description, color=color, timestamp=discord.utils.utcnow())
        if fields:
            for name, value, inline in fields:
                embed.add_field(name=name, value=value, inline=inline)
        await log_channel.send(embed=embed)

def get_member_promotion_index(member: discord.Member):
    for index in range(len(PROMOTION_ROLES) - 1, -1, -1):
        if any(role.id == PROMOTION_ROLES[index]["role_id"] for role in member.roles):
            return index
    return -1

async def get_promotion_progress(member: discord.Member, current_pts: int):
    if any(r.id == HIGH_COMMAND_ROLE_ID for r in member.roles):
        return HIGH_COMMAND_POINTS, 0, 100, "🟩" * 10
    index = get_member_promotion_index(member)
    if index < 0:
        required_points = PROMOTION_ROLES[0]["points"]
    elif index == len(PROMOTION_ROLES) - 1:
        required_points = HIGH_COMMAND_POINTS
    else:
        required_points = PROMOTION_ROLES[index + 1]["points"]
    remaining = max(0, required_points - current_pts)
    percent = min(100, int(current_pts / required_points * 100)) if required_points else 100
    bar = "🟩" * (percent // 10) + "⬛" * (10 - percent // 10)
    return required_points, remaining, percent, bar

async def check_and_promote(ctx_or_guild, member: discord.Member, current_pts: int):
    guild = ctx_or_guild.guild if hasattr(ctx_or_guild, 'guild') else ctx_or_guild
    if any(r.id == HIGH_COMMAND_ROLE_ID for r in member.roles):
        return
    index = get_member_promotion_index(member)
    if index < 0:
        return  # التوظيف يمنح +A، ولا تُمنح رتبة البداية بالنقاط
    if index < len(PROMOTION_ROLES) - 1:
        target_info = PROMOTION_ROLES[index + 1]
        required_points = target_info["points"]
    else:
        target_info = {"role_id": HIGH_COMMAND_ROLE_ID, "name": "HIGH COMMAND"}
        required_points = HIGH_COMMAND_POINTS
    if current_pts < required_points:
        return
    target_role = guild.get_role(target_info["role_id"])
    if not target_role:
        print(f"رتبة الترقية غير موجودة: {target_info['role_id']}")
        return
    try:
        managed_ids = [r["role_id"] for r in PROMOTION_ROLES] + [HIGH_COMMAND_ROLE_ID]
        old_roles = [r for r in member.roles if r.id in managed_ids and r.id != target_role.id]
        if old_roles:
            await member.remove_roles(*old_roles, reason="ترقية تلقائية حسب سلم اكسل")
        await member.add_roles(target_role, reason="ترقية تلقائية حسب سلم اكسل")
        data = load_data()
        uid = str(member.id)
        if uid not in data or not isinstance(data[uid], dict):
            data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
        user = data[uid]
        user["points"] = 0
        user["total_promotions"] = user.get("total_promotions", 0) + 1
        history = user.setdefault("promotion_history", [])
        history.append({"from": PROMOTION_ROLES[index]["name"], "to": target_info["name"], "required_points": required_points, "at": datetime.utcnow().isoformat()})
        save_data(data, guild)
        channel = guild.get_channel(LOG_CHANNEL_ID)
        if channel:
            await channel.send(f"👑 **ترقية تلقائية**\n{member.mention} تمت ترقيته إلى **{target_info['name']}** بعد إكمال `{required_points}` نقطة.\nتم تصفير رصيد النقاط وبدء مرحلة جديدة.")
    except Exception as e:
        print(f"خطأ أثناء الترقية: {e}")


async def add_points_direct(guild, staff: discord.Member, base_points: int, action_name: str, target_type: str = None):
    global double_points_end_time, active_event
    
    is_double_active = time.time() < double_points_end_time
    actual_points = (base_points * 2) if is_double_active else base_points
    
    data = load_data()
    user_id = str(staff.id)

    if user_id not in data or not isinstance(data[user_id], dict):
        old_pts = data.get(user_id, 0) if isinstance(data.get(user_id), int) else 0
        data[user_id] = {"points": old_pts, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}

    user_data = data[user_id]
    user_data["points"] = user_data.get("points", 0) + actual_points
    current_pts = user_data["points"]

    if target_type == "ticket":
        user_data["tickets"] = user_data.get("tickets", 0) + 1
    elif target_type == "identity":
        user_data["identities"] = user_data.get("identities", 0) + 1

    save_data(data, guild)

    if active_event["running"]:
        match_type = active_event["activity_type"]
        if match_type == "all" or target_type == match_type:
            active_event["participants"][staff.id] = active_event["participants"].get(staff.id, 0) + 1

    guild_id_str = str(guild.id)
    persistent = load_team_persistent()
    if guild_id_str not in persistent:
        persistent[guild_id_str] = {"t1_total": 0, "t2_total": 0}

    team_1_role = guild.get_role(TEAM_1_ROLE_ID)
    team_2_role = guild.get_role(TEAM_2_ROLE_ID)

    if team_1_role and team_1_role in staff.roles:
        persistent[guild_id_str]["t1_total"] = persistent[guild_id_str].get("t1_total", 0) + actual_points
    elif team_2_role and team_2_role in staff.roles:
        persistent[guild_id_str]["t2_total"] = persistent[guild_id_str].get("t2_total", 0) + actual_points
    
    save_team_persistent(persistent, guild)
    
    double_text = " 🔥 **(مضاعفة النقاط مفعّلة ×2)**" if is_double_active else ""
    await send_unified_log(
        guild, 
        "📊 | رصد وتوثيق نقاط إدارية", 
        f"تمت إضافة `{actual_points}` نقطة إلى رصيد الإداري {staff.mention}{double_text}\n📌 **السبب:** {action_name}\n📈 **رصيده الإجمالي الآن:** `{current_pts}` نقطة",
        discord.Color.from_rgb(46, 204, 113) if not is_double_active else discord.Color.from_rgb(241, 196, 15)
    )
    
    await check_and_promote(guild, staff, current_pts)

async def calculate_teams_performance(guild: discord.Guild):
    reset_data = load_teams_reset()
    bonuses = load_team_bonuses()
    persistent = load_team_persistent()
    stats_resets = load_team_stats_reset()
    
    guild_id_str = str(guild.id)
    team_1_role = guild.get_role(TEAM_1_ROLE_ID)
    team_2_role = guild.get_role(TEAM_2_ROLE_ID)
    
    t1_members = [m for m in guild.members if team_1_role in m.roles] if team_1_role else []
    t2_members = [m for m in guild.members if team_2_role in m.roles] if team_2_role else []

    guild_persistent = persistent.get(guild_id_str, {"t1_total": 0, "t2_total": 0})
    t1_points = guild_persistent.get("t1_total", 0)
    t2_points = guild_persistent.get("t2_total", 0)

    guild_stats_reset = stats_resets.get(guild_id_str, {
        "t1_tickets_base": 0, "t1_identities_base": 0, "t1_promotions_base": 0,
        "t2_tickets_base": 0, "t2_identities_base": 0, "t2_promotions_base": 0
    })

    data = load_data()
    t1_promotions_raw = t1_tickets_raw = t1_identities_raw = 0
    for m in t1_members:
        u_info = data.get(str(m.id), {})
        if isinstance(u_info, dict):
            t1_promotions_raw += u_info.get("total_promotions", 0)
            t1_tickets_raw += u_info.get("tickets", 0)
            t1_identities_raw += u_info.get("identities", 0)

    t2_promotions_raw = t2_tickets_raw = t2_identities_raw = 0
    for m in t2_members:
        u_info = data.get(str(m.id), {})
        if isinstance(u_info, dict):
            t2_promotions_raw += u_info.get("total_promotions", 0)
            t2_tickets_raw += u_info.get("tickets", 0)
            t2_identities_raw += u_info.get("identities", 0)

    t1_tickets = max(0, t1_tickets_raw - guild_stats_reset.get("t1_tickets_base", 0))
    t1_identities = max(0, t1_identities_raw - guild_stats_reset.get("t1_identities_base", 0))
    t1_promotions = max(0, t1_promotions_raw - guild_stats_reset.get("t1_promotions_base", 0))

    t2_tickets = max(0, t2_tickets_raw - guild_stats_reset.get("t2_tickets_base", 0))
    t2_identities = max(0, t2_identities_raw - guild_stats_reset.get("t2_identities_base", 0))
    t2_promotions = max(0, t2_promotions_raw - guild_stats_reset.get("t2_promotions_base", 0))

    guild_bonus = bonuses.get(guild_id_str, {"t1_extra": 0, "t2_extra": 0})
    t1_points += guild_bonus.get("t1_extra", 0)
    t2_points += guild_bonus.get("t2_extra", 0)

    reset_info = reset_data.get(guild_id_str, {"t1_base": 0, "t2_base": 0, "time": 0})
    if isinstance(reset_info, dict):
        t1_competitive = max(0, t1_points - reset_info.get("t1_base", 0))
        t2_competitive = max(0, t2_points - reset_info.get("t2_base", 0))
        last_reset_time = reset_info.get("time", 0)
    else:
        t1_competitive = t1_points
        t2_competitive = t2_points

    if t1_competitive > t2_competitive:
        best_team = f"🏆 التيم الأول ({team_1_role.name if team_1_role else 'فريق 1'}) متصدر المنافسة الأسبوعية!"
    elif t2_competitive > t1_competitive:
        best_team = f"🏆 التيم الثاني ({team_2_role.name if team_2_role else 'فريق 2'}) متصدر المنافسة الأسبوعية!"
    else:
        best_team = "🤝 تعادل تام بين الفريقين في النقاط التنافسية الأسبوعية!"

    reset_date_str = datetime.fromtimestamp(last_reset_time).strftime('%Y-%m-%d %H:%M') if last_reset_time else "من البداية"

    embed = discord.Embed(
        title="⚔️ | تقرير أداء الفرق ومقارنة المنافسة الأسبوعية",
        description=f"إليك تفاصيل أداء ومقارنة الفريقين (منذ تصفير الأسبوع: `{reset_date_str}`):\n\n{best_team}",
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    
    embed.add_field(
        name=f"🛡️ التيم الأول: {team_1_role.name if team_1_role else 'غير موجودة'}",
        value=(
            f"👥 **عدد الأعضاء:** `{len(t1_members)}` عضواً\n"
            f"💳 **المجموع التنافسي الأسبوعي:** `{t1_competitive}` نقطة\n"
            f"👑 **إجمالي الترقيات:** `{t1_promotions}` مرة\n"
            f"🎫 **التكتات المنجزة:** `{t1_tickets}`\n"
            f"🪪 **الهويات المفعلة:** `{t1_identities}`"
        ),
        inline=False
    )
    
    embed.add_field(
        name=f"🛡️ التيم الثاني: {team_2_role.name if team_2_role else 'غير موجودة'}",
        value=(
            f"👥 **عدد الأعضاء:** `{len(t2_members)}` عضواً\n"
            f"💳 **المجموع التنافسي الأسبوعي:** `{t2_competitive}` نقطة\n"
            f"👑 **إجمالي الترقيات:** `{t2_promotions}` مرة\n"
            f"🎫 **التكتات المنجزة:** `{t2_tickets}`\n"
            f"🪪 **الهويات المفعلة:** `{t2_identities}`"
        ),
        inline=False
    )
    
    embed.set_footer(text="منتدى اكسل | نظام تقييم الأداء الموحد")
    return embed

# ----------------------------------------------------
# 🎮 نظام لوحة الرول والتصويت وبدء الرول وكود السيرفر والتقييم والمصوتين
# ----------------------------------------------------
def build_vote_message_text(host: discord.abc.User, citizen_req: str, military_req: str, citizen_count: int, military_count: int) -> str:
    mention_1 = f"<@&{ROLEPLAY_MENTION_1_ID}>"
    mention_2 = f"<@&{ROLEPLAY_MENTION_2_ID}>"
    return (
        "╭━━━━━━━━━━━━━━━━━━━━━━╮\n"
        "🎮 تـصـويـت  مـنـتـدى اكسل\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
        f"الهوست : {host.mention}\n\n"
        "✅ مواطن\n"
        "تفاعل بالزر  ✅ للتصويت.\n\n"
        f"عددٍ المواطنين المطلوب : {citizen_req} *(المصوتون: {citizen_count})*\n\n"
        " 🚓عسكري\n"
        "تفاعل بالزر🚓 للتصويت.\n\n"
        f"عدد العسكر المطلوب : {military_req} *(المصوتون: {military_count})*\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🤍 صوتك يهمنا، ونبي نشوف العدد فقط!\n\n"
        "⚠️ مـلاحـظـة مـهـمـة\n\n"
        "التصويت يُعتبر تأكيدًا على حضورك واستلامك للرول، وفي حال التصويت وعدم الحضور سيتم تسجيل تحذير إداري بحقك.\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"{mention_1}\n"
        f"{mention_2}"
    )

def build_roleplay_rating_text(yes_count: int, no_count: int) -> str:
    mention_1 = f"<@&{ROLEPLAY_MENTION_1_ID}>"
    mention_2 = f"<@&{ROLEPLAY_MENTION_2_ID}>"
    return (
        "📋・تقييم الرول\n\n"
        "نرجو منكم تقييم الرول الحالي بكل مصداقية وشفافية، وذلك لمساعدتنا في تطوير الرتب وتحسين تجربة الأعضاء.\n\n"
        "يرجى اختيار التقييم المناسب لكم، مع ذكر أي ملاحظات أو اقتراحات ترونها مهمة.\n\n"
        "رأيكم يهمنا، وتقييمكم يساعدنا على الأفضل. ✨\n\n"
        f"• عدد المقيمين (صح ✅): `{yes_count}`\n"
        f"• عدد المقيمين (خطأ ❌): `{no_count}`\n\n"
        f"{mention_1}\n"
        f"{mention_2}"
    )

def build_voters_list_text(guild: discord.Guild, vote_data: dict) -> str:
    citizens = vote_data.get("citizen", set())
    military = vote_data.get("military", set())

    citizen_lines = []
    for uid in citizens:
        member = guild.get_member(uid)
        citizen_lines.append(f"• {member.mention} (`{uid}`)" if member else f"• <@{uid}> (`{uid}`)")

    military_lines = []
    for uid in military:
        member = guild.get_member(uid)
        military_lines.append(f"• {member.mention} (`{uid}`)" if member else f"• <@{uid}> (`{uid}`)")

    citizens_str = "\n".join(citizen_lines) if citizen_lines else "لا يوجد مصوتون مواطنون."
    military_str = "\n".join(military_lines) if military_lines else "لا يوجد مصوتون عسكر."

    return (
        "📋 **قائمة المصوتين في آخر رول:**\n\n"
        f"✅ **المواطنون ({len(citizens)}):**\n{citizens_str}\n\n"
        f"🚓 **العسكر ({len(military)}):**\n{military_str}"
    )

class RoleplayRatingButtonsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="صح", style=discord.ButtonStyle.success, emoji="✅", custom_id="rp_rating_yes_btn_v1")
    async def rating_yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        msg_id = interaction.message.id
        if msg_id not in roleplay_ratings_store:
            roleplay_ratings_store[msg_id] = {"yes": set(), "no": set()}

        data = roleplay_ratings_store[msg_id]
        uid = interaction.user.id

        data["no"].discard(uid)
        if uid in data["yes"]:
            data["yes"].remove(uid)
            msg = "🔄 تم إلغاء تقييمك بـ **صح ✅**."
        else:
            data["yes"].add(uid)
            msg = "✅ تم تسجيل تقييمك بـ **صح** بنجاح."

        updated_text = build_roleplay_rating_text(len(data["yes"]), len(data["no"]))
        await interaction.message.edit(content=updated_text, view=self)
        await interaction.response.send_message(msg, ephemeral=True)

    @discord.ui.button(label="خطأ", style=discord.ButtonStyle.danger, emoji="❌", custom_id="rp_rating_no_btn_v1")
    async def rating_no(self, interaction: discord.Interaction, button: discord.ui.Button):
        msg_id = interaction.message.id
        if msg_id not in roleplay_ratings_store:
            roleplay_ratings_store[msg_id] = {"yes": set(), "no": set()}

        data = roleplay_ratings_store[msg_id]
        uid = interaction.user.id

        data["yes"].discard(uid)
        if uid in data["no"]:
            data["no"].remove(uid)
            msg = "🔄 تم إلغاء تقييمك بـ **خطأ ❌**."
        else:
            data["no"].add(uid)
            msg = "❌ تم تسجيل تقييمك بـ **خطأ** بنجاح."

        updated_text = build_roleplay_rating_text(len(data["yes"]), len(data["no"]))
        await interaction.message.edit(content=updated_text, view=self)
        await interaction.response.send_message(msg, ephemeral=True)

class RoleplayVoteButtonsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="مواطن", style=discord.ButtonStyle.success, emoji="✅", custom_id="rp_vote_citizen_btn_v1")
    async def vote_citizen(self, interaction: discord.Interaction, button: discord.ui.Button):
        msg_id = interaction.message.id
        if msg_id not in roleplay_votes_store:
            roleplay_votes_store[msg_id] = {
                "citizen": set(),
                "military": set(),
                "citizen_req": "غير محدد",
                "military_req": "غير محدد",
                "host_id": interaction.user.id
            }

        data = roleplay_votes_store[msg_id]
        uid = interaction.user.id

        data["military"].discard(uid)
        if uid in data["citizen"]:
            data["citizen"].remove(uid)
            status_msg = "🔄 تم إلغاء تصويتك كـ **مواطن ✅**."
        else:
            data["citizen"].add(uid)
            status_msg = "✅ تم تسجيل تصويتك كـ **مواطن** بنجاح."

        host_user = interaction.guild.get_member(data["host_id"]) or interaction.user
        updated_content = build_vote_message_text(
            host=host_user,
            citizen_req=data["citizen_req"],
            military_req=data["military_req"],
            citizen_count=len(data["citizen"]),
            military_count=len(data["military"])
        )

        await interaction.message.edit(content=updated_content, view=self)
        await interaction.response.send_message(status_msg, ephemeral=True)

    @discord.ui.button(label="عسكري", style=discord.ButtonStyle.danger, emoji="🚓", custom_id="rp_vote_military_btn_v1")
    async def vote_military(self, interaction: discord.Interaction, button: discord.ui.Button):
        has_military_role = any(r.id == MILITARY_ROLE_ID for r in interaction.user.roles)
        if not has_military_role and interaction.user.id not in OWNER_IDS:
            await interaction.response.send_message(
                f"❌ عذراً، للتصويت كـ **عسكري 🚓** يجب أن تملك رتبة <@&{MILITARY_ROLE_ID}>. المواطن لا يمكنه التصويت عسكري.",
                ephemeral=True
            )
            return

        msg_id = interaction.message.id
        if msg_id not in roleplay_votes_store:
            roleplay_votes_store[msg_id] = {
                "citizen": set(),
                "military": set(),
                "citizen_req": "غير محدد",
                "military_req": "غير محدد",
                "host_id": interaction.user.id
            }

        data = roleplay_votes_store[msg_id]
        uid = interaction.user.id

        data["citizen"].discard(uid)
        if uid in data["military"]:
            data["military"].remove(uid)
            status_msg = "🔄 تم إلغاء تصويتك كـ **عسكري 🚓**."
        else:
            data["military"].add(uid)
            status_msg = "🚓 تم تسجيل تصويتك كـ **عسكري** بنجاح."

        host_user = interaction.guild.get_member(data["host_id"]) or interaction.user
        updated_content = build_vote_message_text(
            host=host_user,
            citizen_req=data["citizen_req"],
            military_req=data["military_req"],
            citizen_count=len(data["citizen"]),
            military_count=len(data["military"])
        )

        await interaction.message.edit(content=updated_content, view=self)
        await interaction.response.send_message(status_msg, ephemeral=True)

class RoleplayVoteModal(discord.ui.Modal, title="إعداد تصويت الرول"):
    citizen_count_input = discord.ui.TextInput(
        label="عدد المواطنين المطلوب",
        placeholder="مثال: 10",
        required=True,
        max_length=20
    )
    military_count_input = discord.ui.TextInput(
        label="عدد العسكر المطلوب",
        placeholder="مثال: 6",
        required=True,
        max_length=20
    )

    async def on_submit(self, interaction: discord.Interaction):
        vote_channel = interaction.guild.get_channel(ROLEPLAY_VOTE_CHANNEL_ID)
        if not vote_channel:
            await interaction.response.send_message(
                f"❌ لم يتم العثور على روم التصويت (`{ROLEPLAY_VOTE_CHANNEL_ID}`).",
                ephemeral=True
            )
            return

        citizen_req = self.citizen_count_input.value.strip()
        military_req = self.military_count_input.value.strip()

        content = build_vote_message_text(
            host=interaction.user,
            citizen_req=citizen_req,
            military_req=military_req,
            citizen_count=0,
            military_count=0
        )

        sent_msg = await vote_channel.send(content=content, view=RoleplayVoteButtonsView())
        last_vote_message_store[vote_channel.id] = sent_msg.id
        roleplay_votes_store[sent_msg.id] = {
            "citizen": set(),
            "military": set(),
            "citizen_req": citizen_req,
            "military_req": military_req,
            "host_id": interaction.user.id
        }

        await interaction.response.send_message(
            f"✅ تم إرسال تصويت الرول بنجاح في {vote_channel.mention}.",
            ephemeral=True
        )

class StartRoleplayModal(discord.ui.Modal, title="بدء الرول"):
    roblox_user_input = discord.ui.TextInput(
        label="يوزرك روبلوكس",
        placeholder="اكتب يوزرك في روبلوكس",
        required=True,
        max_length=50
    )
    co_host_input = discord.ui.TextInput(
        label="مساعد الهوست",
        placeholder="اكتب اسم أو منشن مساعد الهوست",
        required=True,
        max_length=80
    )
    roleplay_voice_input = discord.ui.TextInput(
        label="فويس الرول",
        placeholder="اكتب اسم أو رابط فويس الرول",
        required=True,
        max_length=80
    )

    async def on_submit(self, interaction: discord.Interaction):
        announce_channel = interaction.guild.get_channel(ROLEPLAY_ANNOUNCE_CHANNEL_ID)
        if not announce_channel:
            await interaction.response.send_message(
                f"❌ لم يتم العثور على روم بدء الرول (`{ROLEPLAY_ANNOUNCE_CHANNEL_ID}`).",
                ephemeral=True
            )
            return

        roblox_user = self.roblox_user_input.value.strip()
        co_host = self.co_host_input.value.strip()
        roleplay_voice = self.roleplay_voice_input.value.strip()

        roleplay_message = (
            "**__\n"
            "```نـمـوذج رول مـنـتـدى الـنـظـيـم 🎮```\n\n"
            f"— الهوست: {interaction.user.mention}\n\n"
            f"— يوزر الهوست : {roblox_user} المساعد : {co_host}\n"
            "— نوع الرول : فره\n\n\n\n"
            f"— فويس الرول : {roleplay_voice}\n"
            "__**\n"
            "```        الـقـوانـيـن    📜             ```\n"
            "**__\n"
            "الرجاء من الجميع قرأت <#1583896563321798768> والالتزام بها .\n\n"
            "وكذالك <#1583896564512989359>\n"
            "__**\n"
            "```        تـنـبـيـه مـهـم    📢             ```\n"
            "**__\n"
            "في حال رغبتك بإضافة الهوست ، يرجى التوجه إلى روم <#0> وتعبئة النموذج ، وسيتم مراجعة الطلب من قبل \n"
            "<@&0>\n"
            "__**\n"
            "<@&1583906026514681917>"
        )

        await announce_channel.send(content=roleplay_message)
        await interaction.response.send_message(
            f"✅ تم إرسال نموذج بدء الرول بنجاح في {announce_channel.mention}.",
            ephemeral=True
        )

class RevealServerCodeView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="عرض الكود وكلمة السر", style=discord.ButtonStyle.primary, emoji="🔐", custom_id="rp_reveal_code_btn_v1")
    async def reveal_code_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = interaction.user.id
        has_voted = any(
            uid in v_data.get("citizen", set()) or uid in v_data.get("military", set())
            for v_data in roleplay_votes_store.values()
        )

        if not has_voted and interaction.user.id not in OWNER_IDS:
            await interaction.response.send_message(
                "❌ لا يمكنك رؤية كود السيرفر وكلمة السر لأنك لم تختر أحد أزرار التصويت (**✅ مواطن** أو **🚓 عسكري**).",
                ephemeral=True
            )
            return

        code_info = server_codes_store.get(interaction.guild.id)
        if not code_info:
            await interaction.response.send_message("❌ لا يوجد كود سيرفر مسجل حالياً.", ephemeral=True)
            return

        await interaction.response.send_message(
            f"🔓 **بيانات دخول السيرفر:**\n"
            f"• **كود السيرفر:** `{code_info['code']}`\n"
            f"• **كلمة السر:** `{code_info['password']}`",
            ephemeral=True
        )

class ServerCodeModal(discord.ui.Modal, title="إعداد كود السيرفر"):
    server_code_input = discord.ui.TextInput(
        label="كود السيرفر",
        placeholder="اكتب كود السيرفر هنا",
        required=True,
        max_length=50
    )
    server_password_input = discord.ui.TextInput(
        label="كلمة السر",
        placeholder="اكتب كلمة السر هنا",
        required=True,
        max_length=50
    )

    async def on_submit(self, interaction: discord.Interaction):
        code_channel = interaction.guild.get_channel(ROLEPLAY_ANNOUNCE_CHANNEL_ID)
        if not code_channel:
            await interaction.response.send_message(
                f"❌ لم يتم العثور على روم كود السيرفر (`{ROLEPLAY_ANNOUNCE_CHANNEL_ID}`).",
                ephemeral=True
            )
            return

        code_val = self.server_code_input.value.strip()
        pass_val = self.server_password_input.value.strip()

        server_codes_store[interaction.guild.id] = {
            "code": code_val,
            "password": pass_val,
            "host_id": interaction.user.id
        }

        embed = discord.Embed(
            title="🔒 | كود السيرفر جاهز للمصوتين",
            description=(
                f"تم تحديد كود السيرفر وكلمة السر بواسطة {interaction.user.mention}.\n"
                "لرؤية الكود وكلمة السر، يجب أن تكون قد اخترت أحد أزرار التصويت (**✅ مواطن** أو **🚓 عسكري**) ثم اضغط الزر بالأسفل."
            ),
            color=discord.Color.from_rgb(241, 196, 15),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text="منتدى اكسل | نظام كود الرول")

        await code_channel.send(embed=embed, view=RevealServerCodeView())
        await interaction.response.send_message(
            f"✅ تم حفظ كود السيرفر وكلمة السر وإرسال الزر في {code_channel.mention}.",
            ephemeral=True
        )

class RoleplayControlPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not can_use_roleplay_panel(interaction.user):
            await interaction.response.send_message(
                f"❌ هذه اللوحة مخصصة لرتبة <@&{ROLEPLAY_PANEL_ROLE_ID}> فقط.",
                ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="تصويت رول", style=discord.ButtonStyle.blurple, emoji="📊", custom_id="rp_panel_vote_btn_v1", row=0)
    async def panel_vote_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(RoleplayVoteModal())

    @discord.ui.button(label="الغاء تصويت", style=discord.ButtonStyle.danger, emoji="🛑", custom_id="rp_panel_cancel_vote_btn_v1", row=0)
    async def panel_cancel_vote_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        vote_channel = interaction.guild.get_channel(ROLEPLAY_VOTE_CHANNEL_ID)
        if not vote_channel:
            await interaction.response.send_message(
                f"❌ لم يتم العثور على روم التصويت (`{ROLEPLAY_VOTE_CHANNEL_ID}`).",
                ephemeral=True
            )
            return

        last_vote_msg_id = last_vote_message_store.get(vote_channel.id)
        if last_vote_msg_id:
            try:
                vote_msg = await vote_channel.fetch_message(last_vote_msg_id)
                disabled_view = RoleplayVoteButtonsView()
                for child in disabled_view.children:
                    child.disabled = True
                await vote_msg.edit(view=disabled_view)
            except Exception:
                pass

        await vote_channel.send("🛑 **تم إغلاق التصويت لأن الرول انتهى.**")
        await interaction.response.send_message(
            f"✅ تم إرسال إشعار انتهاء التصويت في {vote_channel.mention}.",
            ephemeral=True
        )

    @discord.ui.button(label="بدء الرول", style=discord.ButtonStyle.green, emoji="🎮", custom_id="rp_panel_start_btn_v1", row=1)
    async def panel_start_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(StartRoleplayModal())

    @discord.ui.button(label="الغاء رول", style=discord.ButtonStyle.danger, emoji="✖️", custom_id="rp_panel_cancel_rp_btn_v1", row=1)
    async def panel_cancel_rp_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        rp_channel = interaction.guild.get_channel(ROLEPLAY_ANNOUNCE_CHANNEL_ID)
        if not rp_channel:
            await interaction.response.send_message(
                f"❌ لم يتم العثور على روم الرول بلاي (`{ROLEPLAY_ANNOUNCE_CHANNEL_ID}`).",
                ephemeral=True
            )
            return

        await rp_channel.send("❌ **تم إلغاء الرول.**")
        await interaction.response.send_message(
            f"✅ تم إرسال إشعار إلغاء الرول في {rp_channel.mention}.",
            ephemeral=True
        )

    @discord.ui.button(label="كود السيرفر 🔒", style=discord.ButtonStyle.secondary, custom_id="rp_panel_code_btn_v1", row=2)
    async def panel_code_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ServerCodeModal())

    @discord.ui.button(label="تقييم الرول", style=discord.ButtonStyle.primary, emoji="📋", custom_id="rp_panel_rating_btn_v1", row=2)
    async def panel_rating_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        rating_channel = interaction.guild.get_channel(ROLEPLAY_RATING_CHANNEL_ID)
        if not rating_channel:
            await interaction.response.send_message(
                f"❌ لم يتم العثور على روم تقييم الرول (`{ROLEPLAY_RATING_CHANNEL_ID}`).",
                ephemeral=True
            )
            return

        rating_text = build_roleplay_rating_text(yes_count=0, no_count=0)
        sent_rating_msg = await rating_channel.send(content=rating_text, view=RoleplayRatingButtonsView())
        roleplay_ratings_store[sent_rating_msg.id] = {"yes": set(), "no": set()}

        await interaction.response.send_message(
            f"✅ تم إرسال رسالة تقييم الرول في {rating_channel.mention}.",
            ephemeral=True
        )

    @discord.ui.button(label="المصوتون", style=discord.ButtonStyle.secondary, emoji="👥", custom_id="rp_panel_voters_btn_v1", row=2)
    async def panel_voters_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        last_vote_msg_id = last_vote_message_store.get(ROLEPLAY_VOTE_CHANNEL_ID)
        if not last_vote_msg_id or last_vote_msg_id not in roleplay_votes_store:
            await interaction.response.send_message(
                "❌ لا يوجد تصويت نشط أو مسجل حالياً لعرض المصوتين.",
                ephemeral=True
            )
            return

        vote_data = roleplay_votes_store[last_vote_msg_id]
        voters_text = build_voters_list_text(interaction.guild, vote_data)
        await interaction.response.send_message(voters_text, ephemeral=True)

@bot.command(name="لوحة", aliases=["roleplay_panel"])
async def roleplay_panel_cmd(ctx):
    if not can_use_roleplay_panel(ctx.author):
        await ctx.send(f"❌ هذا الأمر مخصص لرتبة <@&{ROLEPLAY_PANEL_ROLE_ID}> فقط!", delete_after=5)
        return

    try:
        await ctx.message.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="🎛️ | لوحة تحكم الرول",
        description=(
            f"أهلاً بك {ctx.author.mention}، اختر الإجراء المطلوب من الأزرار بالأسفل:\n\n"
            "• **تصويت رول:** تحديد عدد المواطنين والعسكر وإرسال رسالة التصويت.\n"
            "• **الغاء تصويت:** إرسال إشعار انتهاء التصويت في روم التصويت.\n"
            "• **بدء الرول:** إدخال يوزر روبلوكس، مساعد الهوست، وفويس الرول.\n"
            "• **الغاء رول:** إرسال إشعار إلغاء الرول في روم الرول بلاي.\n"
            "• **كود السيرفر 🔒:** إدخال الكود وكلمة السر وإتاحتهم للمصوتين فقط.\n"
            "• **تقييم الرول:** إرسال بانل تقييم الرول مع أزرار (صح / خطأ) وعداد المصوتين.\n"
            "• **المصوتون:** عرض قائمة المصوتين (مواطن / عسكري) في آخر تصويت."
        ),
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="منتدى اكسل | لوحة الرول")

    await ctx.send(embed=embed, view=RoleplayControlPanelView())

# ----------------------------------------------------
# ⭐ نظام التقييم التفاعلي (أزرار أفقية موزعة زوجياً 2 في كل صف + نظام صفحات)
# ----------------------------------------------------
class RatingSelectModal(discord.ui.Modal):
    def __init__(self, staff_member: discord.Member, stars: int):
        super().__init__(title=f"تقييم: {staff_member.display_name[:25]} ({stars} نجوم ⭐)")
        self.staff_member = staff_member
        self.stars = stars

        self.comment_input = discord.ui.TextInput(
            label="سبب أو ملاحظة التقييم (اختياري)",
            placeholder="اكتب رأيك أو سبب التقييم هنا...",
            style=discord.TextStyle.paragraph,
            required=False,
            max_length=200
        )
        self.add_item(self.comment_input)

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        voter = interaction.user
        comment = self.comment_input.value.strip() if self.comment_input.value else "بدون ملاحظة"

        ratings = load_ratings()
        staff_id_str = str(self.staff_member.id)

        if staff_id_str not in ratings:
            ratings[staff_id_str] = {"total_stars": 0, "count": 0, "reviews": []}

        ratings[staff_id_str]["total_stars"] += self.stars
        ratings[staff_id_str]["count"] += 1
        ratings[staff_id_str]["reviews"].append({
            "voter_id": voter.id,
            "voter_name": voter.name,
            "stars": self.stars,
            "comment": comment,
            "time": datetime.now().strftime('%Y-%m-%d %H:%M')
        })
        
        save_ratings(ratings, guild)

        await interaction.response.send_message(
            f"✅ **تم تسجيل تقييمك لـ {self.staff_member.mention} بنجاح (`{self.stars} نجوم`)!**", 
            ephemeral=True
        )

        try:
            stars_str = '⭐' * self.stars
            dm_embed = discord.Embed(
                title="⭐ | وصلك تقييم إداري جديد!",
                description=(
                    f"يا هلا بالإداري **{self.staff_member.display_name}**,\n"
                    f"لقد تلقيت تقييماً جديداً داخل سيرفر **{guild.name}**:\n\n"
                    f"⭐ **التقييم:** `{self.stars}/5` ({stars_str})\n"
                    f"💬 **السبب / الملاحظة:** *{comment}*\n"
                    f"👤 **المُقيِّم:** {voter.mention} (`{voter.name}`)\n"
                    f"⏱️ **الوقت:** `{datetime.now().strftime('%Y-%m-%d %H:%M')}`"
                ),
                color=discord.Color.gold(),
                timestamp=discord.utils.utcnow()
            )
            dm_embed.set_footer(text="منتدى اكسل | نظام تقييم الأداء الإداري")
            await self.staff_member.send(embed=dm_embed)
        except Exception as e:
            print(f"⚠️ تعذر إرسال إشعار التقييم بالخاص للإداري {self.staff_member.name}: {e}")

        await send_unified_log(
            guild,
            "⭐ | تقييم إداري جديد",
            f"👤 **الإداري المُقيَّم:** {self.staff_member.mention}\n"
            f"⭐ **التقييم:** `{'⭐' * self.stars}` ({self.stars}/5)\n"
            f"✍️ **الملاحظة:** `{comment}`\n"
            f"🛡️ **المُقيِّم:** {voter.mention}",
            discord.Color.gold()
        )

class RatingStarsSelect(discord.ui.Select):
    def __init__(self, staff_member: discord.Member):
        self.staff_member = staff_member
        options = [
            discord.SelectOption(label="⭐⭐⭐⭐⭐ 5 نجوم (ممتاز جداً)", value="5", description="أداء فائق وإنجاز رائع"),
            discord.SelectOption(label="⭐⭐⭐⭐ 4 نجوم (جيد جداً)", value="4", description="أداء ممتاز ومميز"),
            discord.SelectOption(label="⭐⭐⭐ 3 نجوم (جيد)", value="3", description="أداء متوسط ومقبول"),
            discord.SelectOption(label="⭐⭐ 2 نجوم (مقبول)", value="2", description="يحتاج تحسين"),
            discord.SelectOption(label="⭐ نجمة واحدة (ضعيف)", value="1", description="أداء ضعيف جداً")
        ]
        super().__init__(placeholder="اختر عدد النجوم من هنا...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        stars = int(self.values[0])
        await interaction.response.send_modal(RatingSelectModal(self.staff_member, stars))

class RatingStarsView(discord.ui.View):
    def __init__(self, staff_member: discord.Member):
        super().__init__(timeout=None)
        self.add_item(RatingStarsSelect(staff_member))

class DirectStaffRatingButton(discord.ui.Button):
    def __init__(self, staff_member: discord.Member, row_idx: int):
        label_text = f"تقييم | {staff_member.display_name[:18]}"
        super().__init__(
            label=label_text,
            style=discord.ButtonStyle.secondary,
            emoji="⭐",
            custom_id=f"direct_rate_btn_{staff_member.id}",
            row=row_idx
        )
        self.staff_member_id = staff_member.id

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        staff_member = guild.get_member(self.staff_member_id)
        if not staff_member:
            try:
                staff_member = await guild.fetch_member(self.staff_member_id)
            except:
                pass

        if not staff_member:
            await interaction.response.send_message("❌ عذراً، هذا الإداري غير موجود بالسيرفر حالياً.", ephemeral=True)
            return

        if staff_member.id == interaction.user.id:
            await interaction.response.send_message("❌ لا يمكنك تقييم نفسك.", ephemeral=True)
            return

        view = RatingStarsView(staff_member)
        await interaction.response.send_message(
            content=f"⭐ **تقييم الإداري:** {staff_member.mention}\nاختر عدد النجوم المناسبة لأدائه من القائمة أدناه:",
            view=view,
            ephemeral=True
        )

class PaginatedStaffRatingView(discord.ui.View):
    def __init__(self, guild: discord.Guild, staff_members: list, page: int = 0):
        super().__init__(timeout=None)
        self.guild = guild
        self.staff_members = staff_members
        self.page = page
        self.per_page = 6
        
        self.setup_page()

    def setup_page(self):
        self.clear_items()
        
        start_idx = self.page * self.per_page
        end_idx = start_idx + self.per_page
        current_batch = self.staff_members[start_idx:end_idx]
        
        for idx, member in enumerate(current_batch):
            row_idx = idx // 2  
            self.add_item(DirectStaffRatingButton(member, row_idx))
            
        total_pages = (len(self.staff_members) + self.per_page - 1) // self.per_page
        
        if total_pages > 1:
            prev_button = discord.ui.Button(
                label="السابق", 
                style=discord.ButtonStyle.secondary, 
                emoji="◀️", 
                disabled=(self.page == 0),
                row=3,
                custom_id="rating_prev_page_btn"
            )
            prev_button.callback = self.prev_page_callback
            self.add_item(prev_button)
            
            page_indicator = discord.ui.Button(
                label=f"الصفحة {self.page + 1} من {total_pages}", 
                style=discord.ButtonStyle.blurple, 
                disabled=True,
                row=3,
                custom_id="rating_page_indicator_btn"
            )
            self.add_item(page_indicator)
            
            next_button = discord.ui.Button(
                label="التالي", 
                style=discord.ButtonStyle.secondary, 
                emoji="▶️", 
                disabled=(self.page >= total_pages - 1),
                row=3,
                custom_id="rating_next_page_btn"
            )
            next_button.callback = self.next_page_callback
            self.add_item(next_button)

    async def prev_page_callback(self, interaction: discord.Interaction):
        if self.page > 0:
            self.page -= 1
            self.setup_page()
            await interaction.response.edit_message(view=self)
        else:
            await interaction.response.defer()

    async def next_page_callback(self, interaction: discord.Interaction):
        total_pages = (len(self.staff_members) + self.per_page - 1) // self.per_page
        if self.page < total_pages - 1:
            self.page += 1
            self.setup_page()
            await interaction.response.edit_message(view=self)
        else:
            await interaction.response.defer()

@bot.command(name="بانل_تقييم", aliases=["rating_panel"])
async def rating_panel_cmd(ctx):
    if not is_admin_or_owner(ctx):
        await ctx.send("❌ مخصص للأدمنستريتر والأونرات فقط!", delete_after=5)
        return
    try: await ctx.message.delete()
    except: pass

    guild = ctx.guild
    staff_role_id = ADMIN_ROLE_PENG_ID
    staff_role = guild.get_role(staff_role_id)
    
    staff_members = []
    if staff_role:
        for member in guild.members:
            if staff_role in member.roles and not member.bot:
                staff_members.append(member)

    if not staff_members:
        await ctx.send("❌ لا يوجد أعضاء طاقم إداري مسجلين حالياً.", delete_after=5)
        return

    embed = discord.Embed(
        title="⭐ | تقييم الإدارة والدعم الفني",
        description=(
            "**اختر زر تقييم بجانب اسم الإداري، ثم اختر من ⭐ إلى ⭐⭐⭐⭐⭐.**\n"
            "بعد اختيار النجوم، يمكنك كتابة سبب التقييم (اختياري).\n\n"
            "👇 **أزرار تقييم أعضاء طاقم الإدارة (مرتبة زوجياً وبنظام الصفحات):**"
        ),
        color=discord.Color.gold(),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="منتدى اكسل | نظام تقييم الأداء الإداري الموحد")

    view = PaginatedStaffRatingView(guild, staff_members, page=0)
    await ctx.send(embed=embed, view=view)

# ----------------------------------------------------
# ⭐ نظام استعراض تقييمات الإدارة التفصيلي (بحث فوري)
# ----------------------------------------------------
class AdminLookupUserSelect(discord.ui.UserSelect):
    def __init__(self):
        super().__init__(
            placeholder="اختر الإداري أو اكتب اسمه لعرض سجل تقييماته...",
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        selected_user = self.values[0]
        staff_id_str = str(selected_user.id)
        ratings = load_ratings()

        if staff_id_str not in ratings or ratings[staff_id_str].get("count", 0) == 0:
            await interaction.followup.send(
                f"📊 لا توجد أي تقييمات مسجلة للإداري {selected_user.mention} حتى الآن.", 
                ephemeral=True
            )
            return

        staff_data = ratings[staff_id_str]
        count = staff_data["count"]
        total = staff_data["total_stars"]
        avg = round(total / count, 1) if count > 0 else 0
        stars_str = '⭐' * round(avg)

        embed = discord.Embed(
            title=f"📊 | سجل تقييمات: {selected_user.display_name}",
            description=(
                f"👤 **الإداري:** {selected_user.mention}\n"
                f"⭐ **متوسط التقييم العام:** `{avg} / 5` {stars_str}\n"
                f"📈 **إجمالي عدد المُقيمين:** `{count}` شخص\n\n"
                f"📜 **آخر 10 تقييمات وملاحظات:**"
            ),
            color=discord.Color.gold(),
            timestamp=discord.utils.utcnow()
        )

        reviews = staff_data.get("reviews", [])
        if reviews:
            for idx, rev in enumerate(reviews[-10:], 1):
                voter_name = rev.get("voter_name", "مستخدم مجهول")
                rev_stars = rev.get("stars", 0)
                rev_comment = rev.get("comment", "بدون ملاحظة")
                rev_time = rev.get("time", "وقت غير محدد")
                
                embed.add_field(
                    name=f"#{idx} | {voter_name} ({'⭐' * rev_stars})",
                    value=f"💬 **الملاحظة:** *{rev_comment}*\n⏱️ **الوقت:** `{rev_time}`",
                    inline=False
                )

        embed.set_footer(text="منتدى اكسل | لوحة تفاصيل تقييمات الإدارة")
        await interaction.followup.send(embed=embed, ephemeral=True)

class AdminLookupView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(AdminLookupUserSelect())

@bot.command(name="تقييمات", aliases=["ratings", "تقييم"])
async def show_ratings_cmd(ctx, member: discord.Member = None):
    if not is_admin_or_owner(ctx):
        await ctx.send("❌ عذراً، هذا الأمر مخصص للأدمنستريتر والأونرات فقط!", delete_after=5)
        return

    try: await ctx.message.delete()
    except: pass

    ratings = load_ratings()
    if not ratings:
        await ctx.send("📊 **لا توجد أي تقييمات مسجلة في السيرفر حتى الآن.**", delete_after=10)
        return

    if member:
        staff_id_str = str(member.id)
        if staff_id_str not in ratings or ratings[staff_id_str].get("count", 0) == 0:
            await ctx.send(f"📊 لا توجد تقييمات مسجلة للإداري {member.mention}.", delete_after=10)
            return
        
        staff_data = ratings[staff_id_str]
        count = staff_data["count"]
        total = staff_data["total_stars"]
        avg = round(total / count, 1)
        embed = discord.Embed(
            title=f"📊 | سجل تقييمات: {member.display_name}",
            description=f"👤 **الإداري:** {member.mention}\n⭐ **المتوسط:** `{avg} / 5` ({'⭐' * round(avg)})\n📈 **عدد المقيمين:** `{count}`",
            color=discord.Color.gold()
        )
        for idx, rev in enumerate(staff_data.get("reviews", [])[-10:], 1):
            embed.add_field(
                name=f"#{idx} | {rev.get('voter_name')} ({'⭐' * rev.get('stars', 0)})",
                value=f"💬 *{rev.get('comment')}* | `{rev.get('time')}`",
                inline=False
            )
        await ctx.send(embed=embed)
        return

    embed = discord.Embed(
        title="📊 | استعراض تقييمات طاقم الإدارة",
        description="اكتب اسم الإداري في خانة البحث أدناه (أو استخدم `.تقييمات @منشن`) لعرض جميع تقييماته وملاحظاته:",
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="منتدى اكسل | لوحة الرقابة الإدارية")
    await ctx.send(embed=embed, view=AdminLookupView())

# ----------------------------------------------------
# 🎲 نظام اختيار العضو عشوائياً (عبر الروم السري مع ميزة البحث الشامل)
# ----------------------------------------------------
SECRET_SELECTION_CHANNEL_ID = 0

class SecretRandomSelect(discord.ui.UserSelect):
    def __init__(self, target_channel: discord.TextChannel, author_id: int):
        self.target_channel = target_channel
        self.author_id = author_id
        super().__init__(
            placeholder="ابحث واختر الفائز من قائمة أعضاء السيرفر...",
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ هذه القائمة مخصصة للشخص اللي طلب الأمر فقط!", ephemeral=True)
            return

        chosen_member = self.values[0]
        
        if chosen_member.bot:
            await interaction.response.send_message("❌ لا يمكن اختيار حساب بوت. يرجى اختيار عضو فعلي.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        guild = interaction.guild
        target_role = guild.get_role(1583906026514681917)
        role_mention = target_role.mention if target_role else "<@&1583906026514681917>"

        await interaction.followup.send(
            f"✅ **تم اختيار الفائز:** {chosen_member.mention}\n*(تم إرسال الإعلان في روم {self.target_channel.mention})*", 
            ephemeral=True
        )
        try:
            await interaction.message.delete()
        except:
            pass

        announcement_msg = (
            f"🎉 إعلان تحديد الفائز العشوائي 🎉\n\n"
            f"يعطيكم العافية جميعًا على مشاركتكم ❤️\n\n"
            f"تم اختيار الفائز بشكل عشوائي من بين جميع المشاركين والمتفاعلين مع الرياكشن، والفائز هو:\n\n"
            f"🏆 الفائز: {chosen_member.mention}\n\n"
            f"ألف مبروك للفائز، وحظ أوفر للبقية في المرات القادمة! ❤️\n\n"
            f"شكرًا لكل من شارك، والقادم أجمل بإذن الله.\n\n"
            f"{role_mention}"
        )
        
        await self.target_channel.send(announcement_msg)

class SecretRandomView(discord.ui.View):
    def __init__(self, target_channel: discord.TextChannel, author_id: int):
        super().__init__(timeout=120)
        self.add_item(SecretRandomSelect(target_channel, author_id))

@bot.command(name="عشوائي", aliases=["random_member"])
async def random_member_cmd(ctx):
    if not is_admin_or_owner(ctx):
        await ctx.send("❌ عذراً، هذا الأمر مخصص للمسؤولين المخولين فقط.", delete_after=5)
        return

    try:
        await ctx.message.delete()
    except:
        pass

    secret_channel = ctx.guild.get_channel(SECRET_SELECTION_CHANNEL_ID)
    if not secret_channel:
        await ctx.send("❌ خطأ: لم يتم العثور على الروم السري المخصص للاختيار!", delete_after=5)
        return

    embed = discord.Embed(
        title="🎲 | لوحة اختيار الفائز العشوائي",
        description=(
            f"مرحباً {ctx.author.mention}، يرجى البحث عن اسم العضو واختياره من القائمة أدناه.\n"
            f"📍 **سيتم نشر الإعلان تلقائياً في روم:** {ctx.channel.mention}"
        ),
        color=discord.Color.from_rgb(241, 196, 15)
    )
    
    await secret_channel.send(content=ctx.author.mention, embed=embed, view=SecretRandomView(ctx.channel, ctx.author.id), delete_after=120)

class TeamPointsModal(discord.ui.Modal):
    def __init__(self, team_id: int, action_type: str, team_name: str):
        super().__init__(title=f"إدارة نقاط: {team_name}")
        self.team_id = team_id
        self.action_type = action_type
        self.team_name = team_name

        self.amount_input = discord.ui.TextInput(
            label="عدد النقاط",
            placeholder="اكتب عدد النقاط هنا (مثال: 50)",
            min_length=1,
            max_length=5,
            required=True
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        if not has_owner_or_control_role(interaction.user):
            await interaction.response.send_message("❌ هذه اللوحة مخصصة للأونرات فقط!", ephemeral=True)
            return

        try:
            val = int(self.amount_input.value.strip())
        except ValueError:
            await interaction.response.send_message("❌ يرجى إدخال رقم صحيح.", ephemeral=True)
            return

        guild = interaction.guild
        guild_id_str = str(guild.id)
        bonuses = load_team_bonuses()
        if guild_id_str not in bonuses:
            bonuses[guild_id_str] = {"t1_extra": 0, "t2_extra": 0}

        key = "t1_extra" if self.team_id == 1 else "t2_extra"

        if self.action_type == "add":
            bonuses[guild_id_str][key] += val
            msg = f"✨ تم إضافة `{val}` نقطة إلى **{self.team_name}** بنجاح!"
        elif self.action_type == "remove":
            bonuses[guild_id_str][key] -= val
            msg = f"📉 تم خصم `{val}` نقطة من **{self.team_name}** بنجاح!"

        save_team_bonuses(bonuses)
        await interaction.response.send_message(msg, ephemeral=True)

class TeamsControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not has_owner_or_control_role(interaction.user):
            await interaction.response.send_message("❌ هذه الأزرار مخصصة للأونرات فقط!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="➕ إضافة (تيم 1)", style=discord.ButtonStyle.green, custom_id="t1_add_btn_v30", row=0)
    async def t1_add(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        t1_role = guild.get_role(TEAM_1_ROLE_ID)
        name = t1_role.name if t1_role else "التيم الأول"
        await interaction.response.send_modal(TeamPointsModal(team_id=1, action_type="add", team_name=name))

    @discord.ui.button(label="➖ خصم (تيم 1)", style=discord.ButtonStyle.blurple, custom_id="t1_remove_btn_v30", row=0)
    async def t1_remove(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        t1_role = guild.get_role(TEAM_1_ROLE_ID)
        name = t1_role.name if t1_role else "التيم الأول"
        await interaction.response.send_modal(TeamPointsModal(team_id=1, action_type="remove", team_name=name))

    @discord.ui.button(label="🔄 تصفير (تيم 1)", style=discord.ButtonStyle.danger, custom_id="t1_reset_btn_v30", row=0)
    async def t1_reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        guild_id_str = str(guild.id)
        bonuses = load_team_bonuses()
        if guild_id_str not in bonuses:
            bonuses[guild_id_str] = {"t1_extra": 0, "t2_extra": 0}
        bonuses[guild_id_str]["t1_extra"] = 0
        save_team_bonuses(bonuses)
        
        t1_role = guild.get_role(TEAM_1_ROLE_ID)
        name = t1_role.name if t1_role else "التيم الأول"
        await interaction.response.send_message(f"🔄 تم تصفير نقاط **{name}** الإضافية بنجاح!", ephemeral=True)

    @discord.ui.button(label="➕ إضافة (تيم 2)", style=discord.ButtonStyle.green, custom_id="t2_add_btn_v30", row=1)
    async def t2_add(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        t2_role = guild.get_role(TEAM_2_ROLE_ID)
        name = t2_role.name if t2_role else "التيم الثاني"
        await interaction.response.send_modal(TeamPointsModal(team_id=2, action_type="add", team_name=name))

    @discord.ui.button(label="➖ خصم (تيم 2)", style=discord.ButtonStyle.blurple, custom_id="t2_remove_btn_v30", row=1)
    async def t2_remove(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        t2_role = guild.get_role(TEAM_2_ROLE_ID)
        name = t2_role.name if t2_role else "التيم الثاني"
        await interaction.response.send_modal(TeamPointsModal(team_id=2, action_type="remove", team_name=name))

    @discord.ui.button(label="🔄 تصفير (تيم 2)", style=discord.ButtonStyle.danger, custom_id="t2_reset_btn_v30", row=1)
    async def t2_reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        guild_id_str = str(guild.id)
        bonuses = load_team_bonuses()
        if guild_id_str not in bonuses:
            bonuses[guild_id_str] = {"t1_extra": 0, "t2_extra": 0}
        bonuses[guild_id_str]["t2_extra"] = 0
        save_team_bonuses(bonuses)
        
        t2_role = guild.get_role(TEAM_2_ROLE_ID)
        name = t2_role.name if t2_role else "التيم الثاني"
        await interaction.response.send_message(f"🔄 تم تصفير نقاط **{name}** الإضافية بنجاح!", ephemeral=True)

class TeamsResetView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="تصفير تنافس الفرق الأسبوعي", style=discord.ButtonStyle.danger, emoji="🔄", custom_id="reset_teams_weekly_virtual_v30")
    async def reset_teams_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin_or_owner(interaction):
            await interaction.response.send_message("❌ هذه اللوحة مخصصة للأدمنستريتر فقط!", ephemeral=True)
            return

        guild = interaction.guild
        guild_id_str = str(guild.id)
        bonuses = load_team_bonuses()
        persistent = load_team_persistent()
        
        guild_persistent = persistent.get(guild_id_str, {"t1_total": 0, "t2_total": 0})
        t1_base = guild_persistent.get("t1_total", 0)
        t2_base = guild_persistent.get("t2_total", 0)

        guild_bonus = bonuses.get(guild_id_str, {"t1_extra": 0, "t2_extra": 0})
        t1_base += guild_bonus.get("t1_extra", 0)
        t2_base += guild_bonus.get("t2_extra", 0)

        reset_data = load_teams_reset()
        reset_data[guild_id_str] = {
            "t1_base": t1_base,
            "t2_base": t2_base,
            "time": time.time()
        }
        save_teams_reset(reset_data)

        team_1_role = guild.get_role(TEAM_1_ROLE_ID)
        team_2_role = guild.get_role(TEAM_2_ROLE_ID)
        t1_members = [m for m in guild.members if team_1_role in m.roles] if team_1_role else []
        t2_members = [m for m in guild.members if team_2_role in m.roles] if team_2_role else []
        data = load_data()

        t1_t_sum = t1_i_sum = t1_p_sum = 0
        for m in t1_members:
            u_info = data.get(str(m.id), {})
            if isinstance(u_info, dict):
                t1_t_sum += u_info.get("tickets", 0)
                t1_i_sum += u_info.get("identities", 0)
                t1_p_sum += u_info.get("total_promotions", 0)

        t2_t_sum = t2_i_sum = t2_p_sum = 0
        for m in t2_members:
            u_info = data.get(str(m.id), {})
            if isinstance(u_info, dict):
                t2_t_sum += u_info.get("tickets", 0)
                t2_i_sum += u_info.get("identities", 0)
                t2_p_sum += u_info.get("total_promotions", 0)

        stats_resets = load_team_stats_reset()
        stats_resets[guild_id_str] = {
            "t1_tickets_base": t1_t_sum, "t1_identities_base": t1_i_sum, "t1_promotions_base": t1_p_sum,
            "t2_tickets_base": t2_t_sum, "t2_identities_base": t2_i_sum, "t2_promotions_base": t2_p_sum
        }
        save_team_stats_reset(stats_resets)

        await interaction.response.send_message("🔄 **تم تصفير المجموع التنافسي وإحصائيات التكتات والترقيات الأسبوعية للفرق بالكامل!** 🎉", ephemeral=True)
        await send_unified_log(guild, "🔄 | تصفير تنافس وإحصائيات الفرق", f"قام الأدمن {interaction.user.mention} بتصفير التنافس وإحصائيات التكتات والترقيات للفرق أسبوعياً.", discord.Color.from_rgb(231, 76, 60))

class EventSetupModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="إنشاء وإطلاق فعالية إدارية جديدة")

        self.activity_input = discord.ui.TextInput(
            label="نوع النشاط (تكتات / هويات / تحذيرات / الكل)",
            placeholder="اكتب: تكتات، هويات، أو الكل",
            required=True,
            max_length=20
        )
        self.total_pool_input = discord.ui.TextInput(
            label="إجمالي النقاط الكاملة للفعالية",
            placeholder="مثال: 30",
            required=True,
            max_length=5
        )
        self.duration_input = discord.ui.TextInput(
            label="المدة بالدقائق",
            placeholder="مثال: 30",
            required=True,
            max_length=5
        )
        self.title_input = discord.ui.TextInput(
            label="عنوان أو وصف الفعالية",
            placeholder="مثال: فعالية إغلاق التكتات الكبرى",
            required=True,
            max_length=100
        )

        self.add_item(self.activity_input)
        self.add_item(self.total_pool_input)
        self.add_item(self.duration_input)
        self.add_item(self.title_input)

    async def on_submit(self, interaction: discord.Interaction):
        if not has_owner_or_control_role(interaction.user):
            await interaction.response.send_message("❌ هذه اللوحة مخصصة للأونرات فقط!", ephemeral=True)
            return

        valid_types = {
            "تكتات": "ticket", "ticket": "ticket",
            "هويات": "identity", "identity": "identity",
            "تحذيرات": "warn", "warn": "warn",
            "تايم": "timeout", "timeout": "timeout",
            "حرمان": "ban", "ban": "ban",
            "الكل": "all", "all": "all"
        }

        act_raw = self.activity_input.value.strip().lower()
        if act_raw not in valid_types:
            await interaction.response.send_message("❌ نوع النشاط غير صحيح! اكتب (تكتات، هويات، تحذيرات، تايم، حرمان، أو الكل).", ephemeral=True)
            return

        try:
            pool_pts = int(self.total_pool_input.value.strip())
            duration_mins = int(self.duration_input.value.strip())
        except ValueError:
            await interaction.response.send_message("❌ يرجى إدخال أرقام صحيحة في خانة النقاط والمدة!", ephemeral=True)
            return

        mapped_type = valid_types[act_raw]
        title_text = self.title_input.value.strip()

        global active_event
        if active_event["running"]:
            await interaction.response.send_message("⚠️ فيه فعالية شغال حالياً! انتظر لين تنتهي.", ephemeral=True)
            return

        guild = interaction.guild
        announce_channel = guild.get_channel(EVENT_ANNOUNCE_CHANNEL_ID)
        staff_ping_role = guild.get_role(1583896258660270260)
        ping_str = staff_ping_role.mention if staff_ping_role else "<@&1583896258660270260>"

        active_event = {
            "running": True,
            "activity_type": mapped_type,
            "total_pool_points": pool_pts,
            "description": title_text,
            "end_time": time.time() + (duration_mins * 60),
            "participants": {}
        }

        embed = discord.Embed(
            title="🎉 | إطلاق فعالية إدارية كبرى جديدة!",
            description=(
                f"السادة أعضاء الطاقم الإداري في منتدى اكسل،\n\n"
                f"🏆 **اسم الفعالية / المطلوب:**\n`{title_text}`\n\n"
                f"📌 **نوع النشاط المستهدف:** `{mapped_type}`\n"
                f"💎 **إجمالي نقاط الفعالية الكلية:** `{pool_pts} نقطة`\n"
                f"⏱️ **الوقت المحدد:** `{duration_mins} دقيقة`\n"
                f"🎁 **طريقة التتويج:** عند انتهاء الوقت، سيظهر ترتيب التوب تلقائياً في روم الإعلانات لتوزيع النقاط وفق الآلية المعتمدة!\n\n"
                f"👇 **يرجى الالتزام بمتطلبات الفعالية، وسيتم رصد الأداء طوال مدتها.**"
            ),
            color=discord.Color.from_rgb(241, 196, 15),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text="منتدى اكسل | فعاليات الإدارة الكبرى")

        if announce_channel:
            await announce_channel.send(content=f"🔔 {ping_str} **تنبيه ببدء الفعالية الرسمية!**", embed=embed)
        
        await interaction.response.send_message(f"✅ **تم إطلاق الفعالية وإرسال الإعلان إلى القناة المحددة بنجاح.**", ephemeral=True)

        async def finish_event_after_delay():
            global active_event
            await asyncio.sleep(duration_mins * 60)
            
            if not active_event["running"]:
                return

            active_event["running"] = False
            participants = active_event["participants"]

            if participants:
                sorted_participants = sorted(participants.items(), key=lambda x: x[1], reverse=True)
                
                result_desc = "🏁 **انتهت الفعالية الإدارية! إليكم ترتيب التوب التلقائي حسب الأداء:**\n\n"
                for idx, (uid, count) in enumerate(sorted_participants, 1):
                    member = guild.get_member(uid)
                    member_str = member.mention if member else f"<@{uid}>"
                    result_desc += f"`#{idx}` {member_str} — العمليات المنجزة: `{count}`\n"
                
                result_desc += f"\n👇 **يرجى الضغط على الزر أدناه لتوزيع نقاط الفعالية ({pool_pts} نقطة إجمالية) على المراكز حسب احتياجك!**"

                control_embed = discord.Embed(
                    title="📊 | تقرير نتائج الفعالية وجهوزية التوزيع",
                    description=result_desc,
                    color=discord.Color.from_rgb(52, 152, 219),
                    timestamp=discord.utils.utcnow()
                )
                control_embed.set_footer(text="منتدى اكسل | لوحة تحكم الفعاليات")

                view = EventDistributeView(sorted_participants, guild, ping_str, announce_channel)
                
                if announce_channel:
                    await announce_channel.send(content=f"📢 {ping_str} **انتهت الفعالية! بانتظار توزيع الجوائز:**", embed=control_embed, view=view)
            else:
                if announce_channel:
                    await announce_channel.send(content=f"📢 {ping_str} **انتهت الفعالية:** للأسف لم يشارك أحد أو يسجل أي إنجاز خلال هذه الفترة.")

            active_event["participants"] = {}

        bot.loop.create_task(finish_event_after_delay())

class EventRewardModal(discord.ui.Modal):
    def __init__(self, sorted_participants, guild, ping_str, announce_channel):
        super().__init__(title="توزيع جوائز ونقاط الفعالية")
        self.sorted_participants = sorted_participants
        self.guild = guild
        self.ping_str = ping_str
        self.announce_channel = announce_channel

        self.rank1_input = discord.ui.TextInput(
            label="المركز الأول (نقاط)",
            placeholder="مثال: 15",
            required=True,
            max_length=4
        )
        self.rank2_input = discord.ui.TextInput(
            label="المركز الثاني (نقاط)",
            placeholder="مثال: 10",
            required=False,
            max_length=4
        )
        self.rank3_input = discord.ui.TextInput(
            label="المركز الثالث (نقاط)",
            placeholder="مثال: 5",
            required=False,
            max_length=4
        )
        self.rest_input = discord.ui.TextInput(
            label="باقي المشاركين (نقاط لكل شخص)",
            placeholder="مثال: 1",
            required=False,
            max_length=4
        )

        self.add_item(self.rank1_input)
        self.add_item(self.rank2_input)
        self.add_item(self.rank3_input)
        self.add_item(self.rest_input)

    async def on_submit(self, interaction: discord.Interaction):
        if not has_owner_or_control_role(interaction.user):
            await interaction.response.send_message("❌ مخصص للأونرات فقط!", ephemeral=True)
            return

        try:
            r1_pts = int(self.rank1_input.value.strip()) if self.rank1_input.value else 0
            r2_pts = int(self.rank2_input.value.strip()) if self.rank2_input.value else 0
            r3_pts = int(self.rank3_input.value.strip()) if self.rank3_input.value else 0
            rest_pts = int(self.rest_input.value.strip()) if self.rest_input.value else 0
        except ValueError:
            await interaction.response.send_message("❌ يرجى إدخال أرقام صحيحة في خانات النقاط!", ephemeral=True)
            return

        data = load_data()
        guild_id_str = str(self.guild.id)
        persistent = load_team_persistent()
        if guild_id_str not in persistent:
            persistent[guild_id_str] = {"t1_total": 0, "t2_total": 0}

        team_1_role = self.guild.get_role(TEAM_1_ROLE_ID)
        team_2_role = self.guild.get_role(TEAM_2_ROLE_ID)

        result_desc = "🏁 **تم إعلان نتائج الفعالية وتوزيع النقاط على المراكز حسب اختيار الأونر:**\n\n"

        for idx, (uid, count) in enumerate(self.sorted_participants):
            member = self.guild.get_member(uid)
            member_str = member.mention if member else f"<@{uid}>"

            if idx == 0:
                awarded = r1_pts
                medal = "🥇 المركز الأول"
            elif idx == 1:
                awarded = r2_pts
                medal = "🥈 المركز الثاني"
            elif idx == 2:
                awarded = r3_pts
                medal = "🥉 المركز الثالث"
            else:
                awarded = rest_pts
                medal = f"🏅 المركز #{idx+1}"

            result_desc += f"{medal} — {member_str} (العمليات المنجزة: `{count}`) ➔ **+{awarded} نقطة**\n"

            if awarded > 0:
                uid_str = str(uid)
                if uid_str not in data or not isinstance(data[uid_str], dict):
                    data[uid_str] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
                
                data[uid_str]["points"] += awarded

                if member:
                    if team_1_role and team_1_role in member.roles:
                        persistent[guild_id_str]["t1_total"] = persistent[guild_id_str].get("t1_total", 0) + awarded
                    elif team_2_role and team_2_role in member.roles:
                        persistent[guild_id_str]["t2_total"] = persistent[guild_id_str].get("t2_total", 0) + awarded
                
                save_data(data, self.guild)

        save_team_persistent(persistent, self.guild)

        result_embed = discord.Embed(
            title="🏆 | نتائج الفعالية وتتويج الأبطال",
            description=result_desc,
            color=discord.Color.from_rgb(241, 196, 15),
            timestamp=discord.utils.utcnow()
        )
        result_embed.set_footer(text="منتدى اكسل | لوحة الفعاليات الكبرى")

        if self.announce_channel:
            await self.announce_channel.send(content=f"📢 {self.ping_str} **إعلان نتائج وتتويج الفعالية:**", embed=result_embed)
        
        await interaction.response.send_message("✅ **تم توزيع النقاط على المشاركين وإضافتها إلى أرصدتهم بنجاح.**", ephemeral=True)

class EventDistributeView(discord.ui.View):
    def __init__(self, sorted_participants, guild, ping_str, announce_channel):
        super().__init__(timeout=None)
        self.sorted_participants = sorted_participants
        self.guild = guild
        self.ping_str = ping_str
        self.announce_channel = announce_channel

    @discord.ui.button(label="🎁 توزيع النقاط والجوائز حسب المراكز (توب)", style=discord.ButtonStyle.green, custom_id="distribute_event_rewards_btn_v11")
    async def distribute_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not has_owner_or_control_role(interaction.user):
            await interaction.response.send_message("❌ هذا الزر مخصص للأونرات فقط!", ephemeral=True)
            return

        await interaction.response.send_modal(EventRewardModal(self.sorted_participants, self.guild, self.ping_str, self.announce_channel))

class StartEventPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🚀 بدء فعالية جديدة", style=discord.ButtonStyle.green, custom_id="open_event_setup_modal_btn_v7")
    async def open_modal_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not has_owner_or_control_role(interaction.user):
            await interaction.response.send_message("❌ هذا الزر مخصص للأونرات فقط!", ephemeral=True)
            return
        await interaction.response.send_modal(EventSetupModal())

@bot.event
async def on_message(message):
    await bot.process_commands(message)

    if message.channel.id == NICKNAME_CHANNEL_ID and not message.author.bot:
        try:
            await message.delete()
        except Exception:
            pass

        guild = message.guild
        member = message.author
        raw_name = message.content.strip()

        if raw_name:
            new_nickname = f"XL | {raw_name}"
            if len(new_nickname) > 32:
                new_nickname = new_nickname[:32]

            try:
                await member.edit(nick=new_nickname, reason="تغيير الاسم تلقائياً")
                role_to_add = guild.get_role(NICKNAME_ROLE_ID)
                if role_to_add and role_to_add not in member.roles:
                    await member.add_roles(role_to_add, reason="منح رتبة اسم الحساب تلقائياً")
                try:
                    await member.send(f"✅ **مرحباً بك،** تم تعديل اسمك بالسيرفر إلى: `{new_nickname}` ونزلت رتبتك بنجاح.")
                except Exception:
                    pass
            except Exception as e:
                print(f"خطأ في تعديل الاسم: {e}")


class ApplyReviewView(discord.ui.View):
    def __init__(self, applicant: discord.Member, guild: discord.Guild):
        super().__init__(timeout=None)
        self.applicant = applicant
        self.guild = guild
        self.is_completed = False
        
        for child in self.children:
            child.disabled = True

    @discord.ui.button(label="قبول التقديم", style=discord.ButtonStyle.green, custom_id="accept_apply_persistent_v22")
    async def accept_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin_or_owner(interaction) and not any(r.id in ALLOWED_ROLE_IDS for r in interaction.user.roles):
            await interaction.response.send_message("❌ ما عندك صلاحية تقبل التقديمات .", ephemeral=True)
            return

        if self.is_completed:
            await interaction.response.send_message("⚠️ سبق أحد الإداريين وحسم الطلب خلاص!", ephemeral=True)
            return

        self.is_completed = True
        staff = interaction.user

        for child in self.children:
            child.disabled = True
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass

        unverified_role = self.guild.get_role(UNVERIFIED_ROLE_ID)
        verified_role = self.guild.get_role(VERIFIED_ROLE_ID)

        try:
            if unverified_role and unverified_role in self.applicant.roles:
                await self.applicant.remove_roles(unverified_role, reason="قبول تقديم الهوية")
            if verified_role and verified_role not in self.applicant.roles:
                await self.applicant.add_roles(verified_role, reason="قبول تقديم الهوية")
        except Exception as e:
            print(f"خطأ في تعديل رتب التقديم: {e}")

        try:
            await self.applicant.send(f"🎉 **يا كفو ويا هلا بك!** تم قبول تقديمك في سيرفر **{self.guild.name}** ونزلت رتبة الهوية.")
        except:
            pass

        await add_points_direct(self.guild, staff, 1, f"قبول تقديم هوية العضو ({self.applicant.name})", target_type="identity")

        # توثيق نتيجة قبول الهوية في الروم المخصص للنتائج.
        results_channel = self.guild.get_channel(IDENTITY_RESULTS_CHANNEL_ID)
        if results_channel:
            result_embed = discord.Embed(
                title="✅ | نتيجة تقديم الهوية",
                description=(
                    f"تم قبول هوية العضو {self.applicant.mention} بنجاح.\\n"
                    f"**بواسطة الإداري:** {staff.mention}"
                ),
                color=discord.Color.from_rgb(46, 204, 113),
                timestamp=discord.utils.utcnow()
            )
            result_embed.set_footer(text="منتدى اكسل | نظام توثيق الهويات")
            await results_channel.send(embed=result_embed)

        await interaction.response.send_message(f"✅ **كفو والله! تم قبول التقديم بواسطة الإداري {staff.mention} ونزلت النقاط برصيده!**")

        try:
            embed = interaction.message.embeds[0]
            embed.set_field_at(0, name="👤 المتقدم", value=f"{self.applicant.mention}\n✅ **تم القبول بواسطة:** {staff.mention}", inline=False)
            await interaction.message.edit(embed=embed, view=self)
        except Exception:
            pass

    @discord.ui.button(label="رفض التقديم", style=discord.ButtonStyle.red, custom_id="reject_apply_persistent_v22")
    async def reject_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin_or_owner(interaction) and not any(r.id in ALLOWED_ROLE_IDS for r in interaction.user.roles):
            await interaction.response.send_message("❌ ما عندك صلاحية ترفض التقديمات.", ephemeral=True)
            return

        if self.is_completed:
            await interaction.response.send_message("⚠️ سبق أحد الإداريين وحسم الطلب خلاص!", ephemeral=True)
            return

        self.is_completed = True
        staff = interaction.user

        for child in self.children:
            child.disabled = True
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass

        cooldowns = load_cooldowns()
        cooldowns[str(self.applicant.id)] = time.time()
        save_cooldowns(cooldowns)
        
        embed = discord.Embed(
            title="❌ | رفض تقديم",
            description=f"للأسف تم رفض تقديم العضو {self.applicant.mention} بواسطة الإداري {staff.mention}.\n⏳ **طبقنا عليه فترة انتظار 10 دقائق قبل يقدر يرجع يقدم مرة ثانية.**",
            color=discord.Color.from_rgb(231, 76, 60)
        )
        await interaction.channel.send(embed=embed)
        try:
            await self.applicant.send(f"❌ نعتذر منك، تم رفض تقديمك في **{self.guild.name}**. تقدر ترجع تقدم بعد 10 دقائق.")
        except:
            pass

class ApplyButtonView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="تقديم الهوية", style=discord.ButtonStyle.blurple, emoji="📝", custom_id="start_apply_persistent_view_v22")
    async def start_apply(self, interaction: discord.Interaction, button: discord.ui.Button):
        user_id = str(interaction.user.id)
        cooldowns = load_cooldowns()
        
        if user_id in cooldowns:
            elapsed = time.time() - cooldowns[user_id]
            if elapsed < 600:
                remaining = int(600 - elapsed)
                mins = remaining // 60
                secs = remaining % 60
                await interaction.response.send_message(f"⏳ ** اركد شوي!** باقي معك `{mins} دقيقة و {secs} ثانية` عشان تقدر تقدم ثانية.", ephemeral=True)
                return

        cooldowns[user_id] = time.time()
        save_cooldowns(cooldowns)

        await interaction.response.defer(ephemeral=True)
        
        try:
            await interaction.user.send("✨ **يا هلا بك في نظام التقديم الرسمي!** رد على الأسئلة بالترتيب وناخذك خطوة بخطوة .")
        except discord.Forbidden:
            await interaction.followup.send("❌ **افتح الخاص حقك أول (DM)** عشان أقدر أرسل لك أسئلة التقديم !", ephemeral=True)
            return

        questions = [
            "**1. اسمك الكريم ؟**",
            "**2. كم عمرك ؟**",
            "**3. وش اسم حسابك المستعار في روبلوكس ؟**",
            "**4. وش اسم حسابك الأساسي في روبلوكس ؟**",
            "**5. الحلف - أقسم بالله العظيم أنا فلان الفلان لا أخرب رولات منتدى اكسل ولا أضرهم بأي شكل من الأشكال ولا أدمر سمعته (اكتب: أقسم بالله)**"
        ]

        answers = []
        def check(m):
            return m.author.id == interaction.user.id and isinstance(m.channel, discord.DMChannel)

        for q in questions:
            await interaction.user.send(q)
            try:
                msg = await bot.wait_for('message', timeout=120.0, check=check)
                answers.append(msg.content)
            except Exception:
                await interaction.user.send("⌛ تأخرت بالرد والوقت خلص. اضغط زر التقديم بالسيرفر وارجع حاول من جديد.")
                return

        review_channel = interaction.guild.get_channel(APPLY_REVIEW_CHANNEL_ID)
        if review_channel:
            embed = discord.Embed(
                title="📥 | تقديم هوية جديد بالخاص",
                description="⏳ **اقرأ إجابات المتقدم كويس... (الأزرار بتفتح تلقائياً بعد 5 ثوانٍ)**",
                color=discord.Color.from_rgb(241, 196, 15),
                timestamp=discord.utils.utcnow()
            )
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            embed.add_field(name="👤 المتقدم", value=interaction.user.mention, inline=False)
            embed.add_field(name="1. الاسم", value=answers[0], inline=False)
            embed.add_field(name="2. العمر", value=answers[1], inline=False)
            embed.add_field(name="3. الحساب المستعار (روبلوكس)", value=answers[2], inline=False)
            embed.add_field(name="4. الحساب الأساسي (روبلوكس)", value=answers[3], inline=False)
            embed.add_field(name="5. حلف اليمين", value=answers[4], inline=False)
            embed.set_footer(text=f"معرف العضو: {interaction.user.id}")

            admin_role_mention = f"<@&{ADMIN_ROLE_PENG_ID}>"
            view = ApplyReviewView(applicant=interaction.user, guild=interaction.guild)
            
            sent_message = await review_channel.send(content=f"🔔 {admin_role_mention} فيه تقديم هوية جديد جاهز للمراجعة!", embed=embed, view=view)
            
            async def enable_buttons_after_delay(msg, v):
                await asyncio.sleep(5)
                if not v.is_completed:
                    for child in v.children:
                        child.disabled = False
                    try:
                        emb = msg.embeds[0]
                        emb.description = "✅ **اتفتحت الأزرار! راجع وقرر (أول إداري يتصرف بياخذ النقاط ويحسم الطلب).**"
                        await msg.edit(embed=emb, view=v)
                    except Exception:
                        pass

            bot.loop.create_task(enable_buttons_after_delay(sent_message, view))
        
        await interaction.user.send("✅ **وصلت إجاباتك للإدارة بنجاح!** أول ما يراجعونها بيجيك العلم.")

@bot.command(name="بانل_تقديم", aliases=["panel_apply"])
async def panel_apply(ctx):
    if not is_admin_or_owner(ctx):
        await ctx.send("❌ هذا الأمر مخصص للأدمنستريتر فقط!")
        return
    try: await ctx.message.delete()
    except: pass
    embed = discord.Embed(
        title="📋 | نظام تقديم الهوية الرسمي",
        description="تبي تطلع الهوية وتفعل حسابك بالسيرفر؟ اضغط على الزر تحت وبيجيك البوت في الخاص مباشرة يدردش معك ويأخذ بياناتك بكل سهولة.",
        color=discord.Color.from_rgb(52, 152, 219)
    )
    embed.set_footer(text="منتدى اكسل | قيادة السيرفر العليا")
    await ctx.send(embed=embed, view=ApplyButtonView())

@bot.command(name="فحص_الرتب", aliases=["فحص", "check_roles"])
async def check_roles_cmd(ctx):
    if not has_owner_or_control_role(ctx.author):
        await ctx.send("❌ عذراً، هذا الأمر مخصص للأونرات فقط!", delete_after=5)
        return

    msg = await ctx.send("🔍 **جاري فحص جميع أعضاء السيرفر وتوزيع الرتب على من ليس لديهم أي رتبة... انتظر شوي!**")
    
    guild = ctx.guild
    target_role = guild.get_role(UNVERIFIED_ROLE_ID)
    
    if not target_role:
        await msg.edit(content="❌ خطأ: الرتبة المستهدفة غير موجودة بالسيرفر!")
        return

    count = 0
    for member in guild.members:
        if member.bot:
            continue
        
        if len(member.roles) <= 1:
            try:
                await member.add_roles(target_role, reason="فحص تلقائي: منح الرتبة للأعضاء الذين بلا رتب")
                count += 1
                await asyncio.sleep(0.5)
            except Exception as e:
                print(f"خطأ في إعطاء الرتبة لـ {member.name}: {e}")

    await msg.edit(content=f"✅ **تم الانتهاء من الفحص بنجاح!**\nتم إعطاء رتبة العضو غير الموثق لـ **`{count}`** عضو ممن لم يكونوا يمتلكون أي رتبة.")

@bot.command(name="تفعيل_الكل", aliases=["تفعيل", "verify_all"])
async def verify_all_cmd(ctx):
    if not has_owner_or_control_role(ctx.author):
        await ctx.send("❌ عذراً، هذا الأمر مخصص للأونرات فقط!", delete_after=5)
        return

    msg = await ctx.send("⚡ **جاري منح رتبة التفعيل لكل من يمتلك رتبة الاسم... انتظر لحظات!**")

    guild = ctx.guild
    source_role_id = 1583906026514681917  
    target_role_id = 1583905995304869989  

    source_role = guild.get_role(source_role_id)
    target_role = guild.get_role(target_role_id)

    if not source_role or not target_role:
        await msg.edit(content="❌ خطأ: إحدى الرتبتين غير موجودة بالسيرفر وتأكد من الآديات!")
        return

    count = 0
    for member in guild.members:
        if member.bot:
            continue
        
        if source_role in member.roles and target_role not in member.roles:
            try:
                await member.add_roles(target_role, reason="تفعيل جماعي: منح رتبة التفعيل")
                count += 1
                await asyncio.sleep(0.5)
            except Exception as e:
                print(f"خطأ في تفعيل العضو {member.name}: {e}")

    await msg.edit(content=f"✅ **تم إتمام التفعيل الجماعي بنجاح!**\nتم منح رتبة التفعيل لـ **`{count}`** عضو.")

def load_identities():
    data = load_json(IDENTITIES_FILE)
    return data if isinstance(data, dict) else {}

def save_identity_for_member(member_id: int, identity_number: int):
    identities = load_identities()
    identities[str(member_id)] = int(identity_number)
    save_json(IDENTITIES_FILE, identities)

def get_or_assign_identity(member: discord.Member):
    identities = load_identities()
    uid = str(member.id)
    if uid in identities:
        return int(identities[uid])
    # استيراد رقم XL الحالي للمحافظة على الهويات الموجودة قبل تشغيل النظام.
    match = re.search(r"XL\s*﹝(\d+)﹞", member.display_name, re.IGNORECASE)
    used = {int(v) for v in identities.values() if str(v).isdigit()}
    if match and int(match.group(1)) not in used:
        number = int(match.group(1))
    else:
        number = max(used, default=9) + 1
        while number in used:
            number += 1
    identities[uid] = number
    save_json(IDENTITIES_FILE, identities)
    return number

def format_identity_nickname(member: discord.Member, number: int):
    name = re.sub(r"XL\s*﹝\d+﹞\s*", "", member.display_name, flags=re.IGNORECASE).strip()
    name = re.sub(r"^XL\s*\|\s*", "", name, flags=re.IGNORECASE).strip()
    prefix = f"XL ﹝{number}﹞"
    return (prefix + (" " + name if name else ""))[:32]

@bot.command(name="هويات")
async def identities_cmd(ctx):
    if not is_admin_or_owner(ctx):
        return await ctx.send("❌ هذا الأمر مخصص للإدارة المخولة.")
    guild = ctx.guild
    role_order = [r["role_id"] for r in reversed(PROMOTION_ROLES)]
    entries = []
    updated = 0
    for member in guild.members:
        if member.bot or not any(role.id in role_order for role in member.roles):
            continue
        number = get_or_assign_identity(member)
        new_name = format_identity_nickname(member, number)
        if member.display_name != new_name:
            try:
                await member.edit(nick=new_name, reason="توحيد الهوية الإدارية الثابتة")
                updated += 1
            except discord.Forbidden:
                pass
            except discord.HTTPException:
                pass
        rank_index = max((i for i, rid in enumerate(role_order) if any(r.id == rid for r in member.roles)), default=len(role_order))
        entries.append((rank_index, number, member, new_name))
        await asyncio.sleep(0.15)
    entries.sort(key=lambda x: (x[0], x[1]))
    if not entries:
        return await ctx.send("لا يوجد إداريون يحملون إحدى رتب سلم الترقيات المحدد.")
    lines = [f"`{name}` — {member.mention}" for _, _, member, name in entries]
    chunks = [lines[i:i + 35] for i in range(0, len(lines), 35)]
    for page, chunk in enumerate(chunks, 1):
        embed = discord.Embed(title="XL | سجل الهويات الإدارية", description="\n".join(chunk), color=discord.Color.from_rgb(52, 152, 219))
        embed.set_footer(text=f"عدد الإداريين: {len(entries)} | تم تحديث الأسماء: {updated} | الصفحة {page}/{len(chunks)}")
        await ctx.send(embed=embed)

@bot.command(name="توظيف", aliases=["hire"])
async def hire_staff_cmd(ctx, member: discord.Member, *, identity_number: str):
    if not has_owner_or_control_role(ctx.author):
        await ctx.send("❌ عذراً، هذا الأمر مخصص للأونرات فقط!", delete_after=5)
        return

    guild = ctx.guild
    staff_role = guild.get_role(ADMIN_ROLE_PENG_ID) 
    first_junior_role = guild.get_role(PROMOTION_ROLES[0]["role_id"]) 
    extra_role = guild.get_role(NEW_HIRE_EXTRA_ROLE_ID) 

    if not staff_role or not first_junior_role or not extra_role:
        await ctx.send("❌ خطأ: إحدى رتب التوظيف الأساسية أو الإضافية غير موجودة بالسيرفر وتأكد من الآديات!")
        return

    current_nick = member.display_name
    clean_name = current_nick
    if "XL |" in clean_name:
        clean_name = clean_name.replace("XL |", "").strip()
    elif clean_name.startswith("XL"):
        clean_name = clean_name[3:].strip()

    identity_value = int(re.search(r"\d+", identity_number).group()) if re.search(r"\d+", identity_number) else (max([int(v) for v in load_identities().values() if str(v).isdigit()] or [9]) + 1)
    save_identity_for_member(member.id, identity_value)
    new_nickname = f"XL ﹝{identity_value}﹞ {clean_name}"
    if len(new_nickname) > 32:
        new_nickname = new_nickname[:32]

    try:
        await member.edit(nick=new_nickname, reason=f"توظيف إداري برقم الهوية بواسطة الأونر {ctx.author.name}")

        roles_to_add = []
        if staff_role not in member.roles:
            roles_to_add.append(staff_role)
        if first_junior_role not in member.roles:
            roles_to_add.append(first_junior_role)
        if extra_role not in member.roles:
            roles_to_add.append(extra_role)

        if roles_to_add:
            await member.add_roles(*roles_to_add, reason=f"توظيف إداري بواسطة الأونر {ctx.author.name}")

        await ctx.send(f"🎉 **مبروك للإداري {member.mention}!** تم تعيينه إدارياً وتحديث اسمه إلى `{new_nickname}` وإسناد الرتب الإدارية المطلوبة بنجاح.")

        log_channel = guild.get_channel(LOG_CHANNEL_ID)
        if log_channel:
            embed = discord.Embed(
                title="💼 | توظيف إداري جديد",
                description=f"**الأونر المسؤول:** {ctx.author.mention}\n**العضو المُوَظَّف:** {member.mention}\n**الاسم الجديد:** `{new_nickname}`\n**الرتب الممنوحة:**\n▫️ {staff_role.mention}\n▫️ {first_junior_role.mention}\n▫️ {extra_role.mention}",
                color=discord.Color.from_rgb(46, 204, 113),
                timestamp=discord.utils.utcnow()
            )
            await log_channel.send(embed=embed)

        try:
            await member.send(f"🎉 **مرحباً بك،** تم قبولك وتوظيفك في الإدارة بـ **{guild.name}** وتم تعديل اسمك إلى `{new_nickname}` ونزلت رتبك بنجاح.")
        except:
            pass

    except Exception as e:
        await ctx.send(f"❌ حدث خطأ أثناء توظيف العضو: {e}")

@bot.tree.command(name="فصل", description="[فصل إداري] سحب الرتب الإدارية وإزالة رقم الهوية وتوثيق نموذج الفصل")
@app_commands.describe(member="اختر العضو المراد فصله", reason="سبب الفصل الإداري")
async def dismiss_slash(interaction: discord.Interaction, member: discord.Member, reason: str):
    if not is_admin_or_owner(interaction):
        return await interaction.response.send_message("❌ ما عندك صلاحية لتنفيذ هذا الأمر!", ephemeral=True)

    guild = interaction.guild
    admin = interaction.user
    admin_highest_role = admin.top_role.name

    all_managed_ids = [r["role_id"] for r in PROMOTION_ROLES] + [HIGH_COMMAND_ROLE_ID, ADMIN_ROLE_PENG_ID, NEW_HIRE_EXTRA_ROLE_ID]
    target_staff_roles = [r for r in member.roles if r.id in all_managed_ids]
    
    if target_staff_roles:
        highest_target_role = max(target_staff_roles, key=lambda r: r.position)
        role_mention_str = highest_target_role.mention
    else:
        role_mention_str = "لا توجد رتب إدارية مسجلة"

    try:
        roles_to_remove = [r for r in member.roles if r.id in all_managed_ids and not r.is_default()]
        if roles_to_remove:
            await member.remove_roles(*roles_to_remove, reason=f"فصل إداري بواسطة {admin.name}: {reason}")
    except Exception as e:
        print(f"خطأ في سحب رتب الفصل: {e}")

    current_nick = member.display_name
    clean_name = current_nick
    clean_name = re.sub(r'XL\s*﹝.*?﹞', '', clean_name).strip()
    if clean_name.startswith("|"):
        clean_name = clean_name[1:].strip()
    if "XL |" in clean_name:
        clean_name = clean_name.replace("XL |", "").strip()

    new_nickname = f"XL | {clean_name}"
    if len(new_nickname) > 32:
        new_nickname = new_nickname[:32]

    try:
        await member.edit(nick=new_nickname, reason=f"فصل إداري بواسطة {admin.name}")
    except Exception as e:
        print(f"خطأ في تعديل اسم المفصول: {e}")

    dismiss_channel = guild.get_channel(DISMISS_LOG_CHANNEL_ID)
    if dismiss_channel:
        model_text = (
            f"**```نموذج فصل الإدارة```**\n\n"
            f"- **إسمك :** {admin.name}\n\n"
            f"- **رتبتك:** {admin_highest_role}\n\n"
            f"- **إسم الشخص :** {member.mention}\n\n"
            f"- **رتبته:** {role_mention_str}\n\n"
            f"- **سبب الفصل:** {reason}\n"
        )
        await dismiss_channel.send(model_text)

    await interaction.response.send_message(f"✅ **تم فصل العضو {member.mention} بنجاح وإرسال نموذج الفصل في الروم المخصص!**", ephemeral=True)
    try:
        await member.send(f"❌ نعتذر منك، تم فصلك من الإدارة في سيرفر **{guild.name}**.\n📌 **السبب:** {reason}")
    except:
        pass

class ManualPromotionView(discord.ui.View):
    def __init__(self, admin: discord.Member, target: discord.Member, target_role: discord.Role, role_category_name: str):
        super().__init__(timeout=60)
        self.admin = admin
        self.target = target
        self.target_role = target_role
        self.role_category_name = role_category_name
        self.is_handled = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not is_admin_or_owner(interaction):
            await interaction.response.send_message("❌ هذا الزر مخصص للأدمنستريتر فقط!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="نعم، تم أخذ الإذن (ترقية)", style=discord.ButtonStyle.green, emoji="✅")
    async def confirm_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.is_handled:
            await interaction.response.send_message("⚠️ تم إتمام هذه الترقية مسبقاً!", ephemeral=True)
            return

        self.is_handled = True
        for child in self.children:
            child.disabled = True
        
        try:
            await interaction.message.edit(view=self)
        except:
            pass

        guild = interaction.guild

        try:
            all_managed_ids = [r["role_id"] for r in PROMOTION_ROLES] + [HIGH_COMMAND_ROLE_ID]
            roles_to_remove = [
                r for r in self.target.roles 
                if r.id in all_managed_ids and r.id != self.target_role.id
            ]
            if roles_to_remove:
                await self.target.remove_roles(*roles_to_remove, reason=f"ترقية يدوية بواسطة {self.admin.name}")
            
            await self.target.add_roles(self.target_role, reason=f"ترقية يدوية معتمدة بواسطة {self.admin.name}")
            
            data = load_data()
            user_id = str(self.target.id)
            if user_id not in data or not isinstance(data[user_id], dict):
                data[user_id] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
            
            data[user_id]["points"] = 0
            data[user_id]["total_promotions"] = data[user_id].get("total_promotions", 0) + 1
            save_data(data, guild)

            success_text = (
                f"👑 **ترقية إدارية معتمدة وتصفير نقاط شخصية:**\n"
                f"قام الأدمن/الأونر {self.admin.mention} بترقية الإداري {self.target.mention} إلى رتبة `{self.target_role.name}` ضمن **{self.role_category_name}**!\n"
                f"🔄 **ملاحظة:** تم تصفير نقاطه الشخصية لانطلاق تحدٍ جديد، ونقاط فريقه (التيم) محفوظة بالكامل."
            )
            
            await interaction.response.send_message(f"✅ **تمت ترقية العضو {self.target.mention} بنجاح وتم إرسال الإشعارات!**", ephemeral=True)
            
            log_channel = guild.get_channel(LOG_CHANNEL_ID)
            if log_channel:
                await log_channel.send(success_text)

            for owner_id in PROMOTION_ALERT_USER_IDS:
                try:
                    owner_member = guild.get_member(owner_id) or await bot.fetch_user(owner_id)
                    if owner_member:
                        dm_embed = discord.Embed(
                            title="🚨 | إشعار ترقية إدارية قيادية",
                            description=(
                                f"**تفاصيل الترقية في السيرفر ({guild.name}):**\n\n"
                                f"👤 **العضو المُرَقَّى:** {self.target.mention} (`{self.target.id}`)\n"
                                f"🛡️ **الرتبة الجديدة:** `{self.target_role.name}`\n"
                                f"👑 **المشرف/الأدمن المسؤول:** {self.admin.mention} (`{self.admin.id}`)\n"
                                f"📅 **الوقت:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                            ),
                            color=discord.Color.from_rgb(241, 196, 15),
                            timestamp=discord.utils.utcnow()
                        )
                        await owner_member.send(embed=dm_embed)
                except Exception as e:
                    print(f"تعذر إرسال رسالة الترقية الخاصة للأونر {owner_id}: {e}")

            try:
                await self.target.send(f"🎉 **مرحباً بك،** تم ترقيتك في سيرفر **{guild.name}** إلى رتبة `{self.target_role.name}` بمعية الإدارة العليا.")
            except:
                pass

        except Exception as e:
            await interaction.followup.send(f"❌ حدث خطأ أثناء تنفيذ الترقية: {e}", ephemeral=True)

    @discord.ui.button(label="إلغاء الطلب", style=discord.ButtonStyle.red, emoji="❌")
    async def cancel_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.is_handled:
            await interaction.response.send_message("⚠️ تم حسم الطلب مسبقاً!", ephemeral=True)
            return
        
        self.is_handled = True
        for child in self.children:
            child.disabled = True
        
        try:
            await interaction.message.edit(view=self)
        except:
            pass

        await interaction.response.send_message("❌ **تم إلغاء طلب الترقية بنجاح.**", ephemeral=True)

@bot.command(name="ترقية", aliases=["promote"])
async def manual_promote_cmd(ctx, member: discord.Member):
    if not is_admin_or_owner(ctx):
        await ctx.send("❌ عذراً، هذا الأمر مخصص للمسؤولين المخولين فقط.", delete_after=5)
        return

    guild = ctx.guild
    target_role = None
    role_category_name = ""

    if any(r.id == HIGH_COMMAND_ROLE_ID for r in member.roles):
        return await ctx.send(f"❌ العضو {member.mention} وصل إلى HIGH COMMAND وهي أعلى رتبة في السلم.")
    index = get_member_promotion_index(member)
    if index < 0:
        return await ctx.send("❌ العضو لا يحمل رتبة من سلم الترقيات المعتمد.")
    if index < len(PROMOTION_ROLES) - 1:
        next_info = PROMOTION_ROLES[index + 1]
        target_role = guild.get_role(next_info["role_id"])
        role_category_name = f"ترقيات الإدارة — {next_info['name']} ({next_info['points']} نقطة)"
    else:
        target_role = guild.get_role(HIGH_COMMAND_ROLE_ID)
        role_category_name = f"HIGH COMMAND ({HIGH_COMMAND_POINTS} نقطة)"

    if not target_role:
        await ctx.send(f"❌ العضو {member.mention} وصل لأعلى رتبة إدارية موجودة ولا يمكن ترقيته أكثر!")
        return

    embed = discord.Embed(
        title="⚠️ | تأكيد طلب الترقية الإدارية",
        description=(
            f"مرحباً {ctx.author.mention}.\n\n"
            f"أنت على وشك ترقية العضو: {member.mention}\n"
            f"الرتبة القادمة: `{target_role.name}` ضمن **{role_category_name}**.\n\n"
            f"❓ **هل تم أخذ الإذن من مسؤول الإدارة؟**"
        ),
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="منتدى اكسل | نظام اعتمادات الترقيات الآمن")

    view = ManualPromotionView(admin=ctx.author, target=member, target_role=target_role, role_category_name=role_category_name)
    try: await ctx.message.delete()
    except: pass
    await ctx.send(embed=embed, view=view)

@bot.command(name="عقوبات", aliases=["عقوبة", "penalties"])
async def penalties_cmd(ctx):
    embed = discord.Embed(
        title="⚠️ | تنبيه نظام الإدارة وسهولة العقوبات",
        description=(
            "مرحباً بك.\n\n"
            "جميع أوامر العقوبات صارت مبسطة وسريعة **عبر أوامر السلاش (Slash Commands)** لتكون واضحة وفورية:\n\n"
            "🔹 **1. `/تحذير`** - لتسجيل تحذير رسمي على العضو.\n"
            "🔹 **2. `/تايم_أوت`** - لكتم العضو بالدقائق المحددة.\n"
            "🔹 **3. `/حرمان`** - لحرمان العضو مؤقتاً من رتبه مع حفظها وإرجاعها تلقائياً.\n"
            "🔹 **4. `/اعفاء`** - لرفع الحرمان عن العضو وإرجاع رتبه السابقة فوراً.\n\n"
            "اكتب `/` في المحادثة، ثم اختر الأمر المطلوب من القائمة."
        ),
        color=discord.Color.from_rgb(241, 196, 15)
    )
    embed.set_footer(text="منتدى اكسل | النظام الإداري الموحد")
    try: await ctx.message.delete()
    except: pass
    await ctx.send(embed=embed, delete_after=15)

@bot.command(name="حذف", aliases=["delete", "del"])
async def delete_channel_cmd(ctx):
    if not has_owner_or_control_role(ctx.author):
        await ctx.send("❌ عذراً، أمر الحذف مخصص للمالكين المخولين فقط.", delete_after=5)
        return
    try:
        await ctx.send("💥 جارٍ حذف القناة...")
        await asyncio.sleep(1)
        await ctx.channel.delete(reason=f"حذف الروم بأمر الأونر")
    except Exception as e:
        await ctx.send(f"❌ عذراً، ما قدرت أحذف الروم: {e}")

@bot.command(name="اونر", aliases=["owner"])
async def owner_call_cmd(ctx):
    required_staff_role_id = 1583896258660270260
    has_staff_role = any(role.id == required_staff_role_id for role in ctx.author.roles)

    if not has_staff_role and not is_admin_or_owner(ctx):
        try: await ctx.message.delete()
        except: pass
        await ctx.send(f"{ctx.author.mention} ماتقدر تمنشن ياهطف !!!", delete_after=7)
        return

    try: await ctx.message.delete()
    except: pass

    target_role_id = 1583896239471075540
    role = ctx.guild.get_role(target_role_id)
    role_mention = role.mention if role else f"<@&{target_role_id}>"

    channel_name = ctx.channel.name.lower()
    if "تذكرة" in channel_name or "تكت" in channel_name or "ticket" in channel_name:
        try:
            await ctx.channel.edit(name="مطلوب-اونر", reason=f"طلب أونر بواسطة {ctx.author.name}")
        except Exception as e:
            print(f"خطأ في تغيير اسم الروم: {e}")

        embed = discord.Embed(
            title="🚨 | طلب حضور الأونر",
            description=f"الإداري {ctx.author.mention} يطلب حضور الأونر في التكت!\n📌 **تمت تنميش الرتبة:** {role_mention}",
            color=discord.Color.from_rgb(231, 76, 60),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text="منتدى اكسل | نداء الأونرات السريع")
        await ctx.send(content=role_mention, embed=embed)
    else:
        embed = discord.Embed(
            title="⚠️ | تنبيه نداء الأونر",
            description=f"الإداري {ctx.author.mention} قام بنداء الأونرات.\n📌 **الرتبة المستدعية:** {role_mention}\n*(ملاحظة: هذا ليس روم تكت، لذلك لم يتم تغيير اسم الروم).*",
            color=discord.Color.from_rgb(241, 196, 15),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text="منتدى اكسل | نداء الأونرات السريع")
        await ctx.send(content=role_mention, embed=embed)

@bot.command(name="فعاليات", aliases=["فعالية"])
async def events_panel_command(ctx):
    if not has_owner_or_control_role(ctx.author):
        await ctx.send("❌ هذا الأمر مخصص للمالكين المخولين فقط.", delete_after=5)
        return

    try: await ctx.message.delete()
    except: pass

    embed = discord.Embed(
        title="🎉 | لوحة إدارة وتحكم الفعاليات الإدارية",
        description=(
            "مرحباً بك.\n\n"
            "من خلال هذه اللوحة، يمكنك بدء فعالية إدارية جديدة وتحديد (نوع النشاط، إجمالي النقاط، المدة، والعنوان) عبر زر الإعدادات أدناه بكل سهولة وسرعة! 🚀"
        ),
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="منتدى اكسل | لوحة الفعاليات المركزية")
    await ctx.send(embed=embed, view=StartEventPanelView())

@tasks.loop(minutes=1)
async def check_expired_bans():
    bans_data = load_bans()
    if not bans_data:
        return
    
    current_time = time.time()
    updated = False
    
    for guild_id_str, members_dict in list(bans_data.items()):
        guild = bot.get_guild(int(guild_id_str))
        if not guild:
            continue
            
        ban_role = guild.get_role(BAN_ROLE_ID)
        for member_id_str, ban_info in list(members_dict.items()):
            if current_time >= ban_info["expires_at"]:
                member = guild.get_member(int(member_id_str))
                if member:
                    try:
                        if ban_role and ban_role in member.roles:
                            await member.remove_roles(ban_role, reason="انتهت مدة الحرمان - إرجاع الرتب")
                        
                        roles_to_restore = []
                        for rid in ban_info["saved_roles"]:
                            r = guild.get_role(rid)
                            if r and r < guild.me.top_role and not r.is_default() and not r.managed:
                                roles_to_restore.append(r)
                                
                        if roles_to_restore:
                            await member.add_roles(*roles_to_restore, reason="انتهاء الحرمان وإرجاع الرتب السابقة تلقائياً")
                            
                        log_ch = guild.get_channel(LOG_CHANNEL_ID)
                        if log_ch:
                            await log_ch.send(embed=discord.Embed(title="♻️ | انتهاء الحرمان وإرجاع الرتب", description=f"العضو {member.mention} انتهت فترة حرمانه وتم استرجاع رتبه السابقة تلقائياً.", color=discord.Color.green()))
                    except Exception as e:
                        print(f"خطأ في إرجاع رتب العضو بعد انتهاء الحرمان: {e}")
                
                del members_dict[member_id_str]
                updated = True
                
        if not members_dict:
            del bans_data[guild_id_str]
            
    if updated:
        save_bans(bans_data)

@bot.event
async def on_ready():
    await fetch_data_from_discord()

    bot.add_view(TeamsResetView())
    bot.add_view(TeamsControlView())
    bot.add_view(ApplyButtonView())
    bot.add_view(StartEventPanelView())
    bot.add_view(AdminLookupView())
    bot.add_view(RoleplayControlPanelView())
    bot.add_view(RoleplayVoteButtonsView())
    bot.add_view(RevealServerCodeView())
    bot.add_view(RoleplayRatingButtonsView())

    if not check_expired_bans.is_running():
        check_expired_bans.start()
        
    try:
        synced = await bot.tree.sync()
        print(f"✅ تم مزامنة {len(synced)} أمر سلاش عربي بنجاح!")
    except Exception as e:
        print(f"❌ خطأ في مزامنة أوامر السلاش: {e}")
    print(f"🚀 [بوت منتدى اكسل يعمل بنجاح] باسم: {bot.user}")

@bot.tree.command(name="أداء", description="عرض تقارير أداء ومقارنة الفرق ونقاطهم وعدد ترقياتهم")
async def performance_slash(interaction: discord.Interaction):
    await interaction.response.defer()
    embed = await calculate_teams_performance(interaction.guild)
    view = TeamsResetView() if is_admin_or_owner(interaction) else None
    await interaction.followup.send(embed=embed, view=view)

@bot.command(name="تيمات", aliases=["teams_panel"])
async def teams_panel_cmd(ctx):
    if not has_owner_or_control_role(ctx.author):
        await ctx.send("❌ عذراً، هذه القائمة مخصصة للمالكين المخولين فقط.", delete_after=5)
        return
    try: await ctx.message.delete()
    except: pass

    guild = ctx.guild
    t1_role = guild.get_role(TEAM_1_ROLE_ID)
    t2_role = guild.get_role(TEAM_2_ROLE_ID)
    t1_name = t1_role.name if t1_role else "التيم الأول"
    t2_name = t2_role.name if t2_role else "التيم الثاني"

    embed = discord.Embed(
        title="⚔️ | لوحة إدارة وتحكم تيمات منتدى اكسل",
        description=(
            f"مرحباً بك. من خلال هذه اللوحة التفاعلية يمكنك إدارة نقاط الفريقين بكل سهولة:\n\n"
            f"🔹 **التيم الأول:** `{t1_name}`\n"
            f"🔹 **التيم الثاني:** `{t2_name}`\n\n"
            f"👇 **اختر الإجراء المناسب للأزرار بالأسفل:**"
        ),
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="لوحة تحكم الأونر الخاصة | منتدى اكسل")
    await ctx.send(embed=embed, view=TeamsControlView())

@bot.tree.command(name="تحذير", description="[عقوبة سريعة] تطبيق تحذير إداري رسمي على عضو")
@app_commands.describe(member="اختر العضو المخالف", duration="حدد المدة (مثال: 3 ايام)", reason="اكتب سبب التحذير بوضوح", proof="رابط الدليل (اختياري)")
async def warn_slash(interaction: discord.Interaction, member: discord.Member, duration: str, reason: str, proof: str = "لا يوجد"):
    guild = interaction.guild
    r_warn1, r_warn2, r_warn3 = guild.get_role(WARN_1_ID), guild.get_role(WARN_2_ID), guild.get_role(WARN_3_ID)

    assigned_warn_name = "تحذير أول"
    try:
        if r_warn2 and r_warn2 in member.roles:
            if r_warn2: await member.remove_roles(r_warn2)
            if r_warn3: await member.add_roles(r_warn3)
            assigned_warn_name = "تحذير ثالث"
        elif r_warn1 and r_warn1 in member.roles:
            if r_warn1: await member.remove_roles(r_warn1)
            if r_warn2: await member.add_roles(r_warn2)
            assigned_warn_name = "تحذير ثاني"
        else:
            if r_warn1: await member.add_roles(r_warn1)
            assigned_warn_name = "تحذير أول"
    except Exception as e: print(f"خطأ في منح رتبة التحذير: {e}")

    warn_channel = guild.get_channel(WARN_CHANNEL_ID)
    if warn_channel:
        warning_msg = f"__**\n`سجل التحذيرات الرسمي`\n\n- اسـم الإداري : {interaction.user.mention}\n\n- اســم العضو : {member.mention}\n\n- نـوع التـحـذيـر : {assigned_warn_name}\n\n- الـمـده : {duration}\n\n- الـسـبـب: {reason}\n\n- الـدليـل : {proof}\n**__"
        await warn_channel.send(warning_msg)

    data = load_data()
    uid = str(interaction.user.id)
    if uid not in data or not isinstance(data[uid], dict):
        data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
    data[uid]["warns"] += 1
    save_data(data, guild)

    if active_event["running"]:
        if active_event["activity_type"] == "all" or active_event["activity_type"] == "warn":
            active_event["participants"][interaction.user.id] = active_event["participants"].get(interaction.user.id, 0) + 1

    await add_points_direct(guild, interaction.user, 1, f"تطبيق {assigned_warn_name}")
    await interaction.response.send_message(f"✅ **تم تطبيق {assigned_warn_name} على {member.mention} واُضيفت النقاط برصيدك بنجاح!**", ephemeral=True)

@bot.tree.command(name="تايم_أوت", description="[عقوبة سريعة] إسكات عضو لمدة معينة بالدقائق")
@app_commands.describe(member="اختر العضو", minutes="المدة بالدقائق (مثال: 10)", reason="سبب الكتم", proof="رابط الدليل (اختياري)")
async def timeout_slash(interaction: discord.Interaction, member: discord.Member, minutes: int, reason: str, proof: str = "لا يوجد"):
    guild = interaction.guild
    duration_delta = discord.utils.utcnow() + discord.utils.datetime.timedelta(minutes=minutes)
    try:
        await member.timeout(duration_delta, reason=reason)
        timeout_channel = guild.get_channel(TIMEOUT_MODEL_CHANNEL_ID)
        if timeout_channel:
            msg = f"**\n`سجل التايم أوت الرسمي`\n\n اسـم الإداري : {interaction.user.mention}\n\n اسـم العضو : {member.mention}\n\nالـمـده : {minutes} دقيقة\n\nالـسـبـب: {reason}\n\nالـدليـل : {proof}\n**"
            await timeout_channel.send(msg)

        data = load_data()
        uid = str(interaction.user.id)
        if uid not in data or not isinstance(data[uid], dict):
            data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
        data[uid]["timeouts"] += 1
        save_data(data, guild)

        if active_event["running"]:
            if active_event["activity_type"] == "all" or active_event["activity_type"] == "timeout":
                active_event["participants"][interaction.user.id] = active_event["participants"].get(interaction.user.id, 0) + 1

        await add_points_direct(guild, interaction.user, 1, "تطبيق عقوبة تايم أوت")
        await interaction.response.send_message(f"✅ **تم كتم العضو {member.mention} لمدة {minutes} دقيقة بنجاح!**", ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f"❌ تعذر تنفيذ التايم أوت: {e}", ephemeral=True)

@bot.tree.command(name="حرمان", description="[عقوبة سريعة] حرمان عضو من الرتب مع حفظها وإرجاعها تلقائياً")
@app_commands.describe(member="اختر العضو المخالف", duration="مدة الحرمان (مثال: 3 ايام)", reason="سبب الحرمان", proof="رابط الدليل (اختياري)")
async def ban_slash(interaction: discord.Interaction, member: discord.Member, duration: str, reason: str, proof: str = "لا يوجد"):
    guild = interaction.guild
    ban_role = guild.get_role(BAN_ROLE_ID)
    if not ban_role:
        return await interaction.response.send_message("❌ رتبة الحرمان غير موجودة بالسيرفر!", ephemeral=True)

    try:
        saved_roles = [
            r.id for r in member.roles 
            if not r.is_default() and r.id != BAN_ROLE_ID and r < guild.me.top_role and not r.managed
        ]
        
        roles_to_remove = [
            r for r in member.roles 
            if not r.is_default() and r.id != BAN_ROLE_ID and r < guild.me.top_role and not r.managed
        ]
        
        if roles_to_remove: 
            await member.remove_roles(*roles_to_remove, reason=f"حرمان بواسطة {interaction.user.name}")
        await member.add_roles(ban_role, reason=f"حرمان بواسطة {interaction.user.name}")

        duration_seconds = parse_duration_to_seconds(duration)
        expires_at = time.time() + duration_seconds
        
        bans_data = load_bans()
        guild_id_str = str(guild.id)
        if guild_id_str not in bans_data:
            bans_data[guild_id_str] = {}
            
        bans_data[guild_id_str][str(member.id)] = {
            "saved_roles": saved_roles,
            "expires_at": expires_at
        }
        save_bans(bans_data)

        ban_channel = guild.get_channel(BAN_MODEL_CHANNEL_ID)
        if ban_channel:
            msg = f"__**\n`سجل حرمان الرول الرسمي`\n\n- اسـم الإداري : {interaction.user.mention}\n\n- اسـم العضو : {member.mention}\n\n- الـسـبـب : {reason}\n\n- الـمـده : {duration} (تنتهي تلقائياً)\n\n- الـدليـل : {proof}\n**__"
            await ban_channel.send(msg)

        data = load_data()
        uid = str(interaction.user.id)
        if uid not in data or not isinstance(data[uid], dict):
            data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
        data[uid]["bans"] += 1
        save_data(data, guild)

        if active_event["running"]:
            if active_event["activity_type"] == "all" or active_event["activity_type"] == "ban":
                active_event["participants"][interaction.user.id] = active_event["participants"].get(interaction.user.id, 0) + 1

        await add_points_direct(guild, interaction.user, 2, "تطبيق عقوبة حرمان رول")
        await interaction.response.send_message(f"✅ **تم تطبيق الحرمان على {member.mention} بنجاح، وسيتم استرجاع رتبه تلقائياً بعد انتهاء المدة!**", ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f"❌ تعذر تطبيق الحرمان: {e}", ephemeral=True)

@bot.tree.command(name="اعفاء", description="[عقوبة سريعة] رفع الحرمان عن العضو وإرجاع رتبه السابقة فوراً")
@app_commands.describe(member="اختر العضو المراد إعفاؤه")
async def unban_slash(interaction: discord.Interaction, member: discord.Member):
    if not is_admin_or_owner(interaction) and not any(r.id in ALLOWED_ROLE_IDS for r in interaction.user.roles):
        return await interaction.response.send_message("❌ ما عندك صلاحية لتنفيذ أمر الإعفاء !", ephemeral=True)

    guild = interaction.guild
    guild_id_str = str(guild.id)
    bans_data = load_bans()
    
    ban_role = guild.get_role(BAN_ROLE_ID)
    
    try:
        if ban_role and ban_role in member.roles:
            await member.remove_roles(ban_role, reason=f"إعفاء بواسطة {interaction.user.name}")

        roles_restored = False
        if guild_id_str in bans_data and str(member.id) in bans_data[guild_id_str]:
            saved_role_ids = bans_data[guild_id_str][str(member.id)].get("saved_roles", [])
            roles_to_restore = []
            for rid in saved_role_ids:
                r = guild.get_role(rid)
                if r and r < guild.me.top_role and not r.is_default() and not r.managed:
                    roles_to_restore.append(r)
            
            if roles_to_restore:
                await member.add_roles(*roles_to_restore, reason=f"إعفاء وإرجاع الرتب بواسطة {interaction.user.name}")
                roles_restored = True
            
            del bans_data[guild_id_str][str(member.id)]
            if not bans_data[guild_id_str]:
                del bans_data[guild_id_str]
            save_bans(bans_data)

        log_ch = guild.get_channel(BAN_MODEL_CHANNEL_ID) or guild.get_channel(LOG_CHANNEL_ID)
        if log_ch:
            embed_log = discord.Embed(
                title="♻️ | إعفاء ورفع حرمان إداري",
                description=f"**الإداري:** {interaction.user.mention}\n**العضو المعفي:** {member.mention}\n**الحالة:** تم رفع الحرمان وإرجاع رتبه السابقة.",
                color=discord.Color.green(),
                timestamp=discord.utils.utcnow()
            )
            await log_ch.send(embed=embed_log)

        restore_msg = "وتم استرجاع رتبه السابقة بنجاح!" if roles_restored else "وتم رفع رتبة الحرمان عنه."
        await interaction.response.send_message(f"✅ **تم إعفاء العضو {member.mention} {restore_msg}**", ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f"❌ تعذر تنفيذ الإعفاء: {e}", ephemeral=True)

@bot.tree.command(name="إضافة_نقاط", description="إضافة نقاط لعضو إداري (خاص للقيادة)")
@app_commands.describe(member="العضو الإداري", amount="عدد النقاط")
async def addpoints_slash(interaction: discord.Interaction, member: discord.Member, amount: int):
    if not can_manage_points(interaction):
        return await interaction.response.send_message("❌ هذا الأمر مخصص للرتب القيادية المصرح لها فقط!", ephemeral=True)
        
    if member.id == interaction.user.id and any(role.id == POINTS_CONTROL_ROLE_ID for role in interaction.user.roles):
        await interaction.response.send_message(f"❌ {interaction.user.mention} ماتقدر تعطي نفسك نقاط يالوح", ephemeral=False)
        return

    data = load_data()
    uid = str(member.id)
    if uid not in data or not isinstance(data[uid], dict):
        data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
    data[uid]["points"] += amount
    save_data(data, interaction.guild)
    await interaction.response.send_message(f"✨ تم إضافة `{amount}` نقطة لـ {member.mention} بنجاح!")
    await check_and_promote(interaction, member, data[uid]["points"])

@bot.tree.command(name="خصم_نقاط", description="خصم نقاط من عضو إداري (خاص للقيادة)")
@app_commands.describe(member="العضو", amount="عدد النقاط الخصم")
async def removepoints_slash(interaction: discord.Interaction, member: discord.Member, amount: int):
    if not can_manage_points(interaction):
        return await interaction.response.send_message("❌ هذا الأمر مخصص للرتب القيادية المصرح لها فقط!", ephemeral=True)
    data = load_data()
    uid = str(member.id)
    if uid in data and isinstance(data[uid], dict):
        data[uid]["points"] = max(0, data[uid]["points"] - amount)
        save_data(data, interaction.guild)
        await interaction.response.send_message(f"📉 تم خصم `{amount}` نقطة من {member.mention}.")

@bot.tree.command(name="تصفير_نقاط", description="تصفير نقاط عضو إداري بالكامل (خاص للقيادة)")
@app_commands.describe(member="العضو المراد تصفير نقاطه")
async def resetpoints_slash(interaction: discord.Interaction, member: discord.Member):
    if not can_manage_points(interaction):
        return await interaction.response.send_message("❌ هذا الأمر مخصص للرتب القيادية المصرح لها فقط!", ephemeral=True)
    data = load_data()
    uid = str(member.id)
    if uid in data:
        data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
        save_data(data, interaction.guild)
        await interaction.response.send_message(f"🔄 تم تصفير نقاط {member.mention} بالكامل بنجاح!")

@bot.tree.command(name="نقاط", description="عرض رصيد النقاط ومؤشر التقدم والمتبقي للترقية")
@app_commands.describe(member="العضو (اختياري)")
async def points_slash(interaction: discord.Interaction, member: discord.Member = None):
    target = member or interaction.user
    data = load_data()
    user_info = data.get(str(target.id), {"points": 0})
    pts = user_info.get("points", 0) if isinstance(user_info, dict) else user_info
    
    req_pts, rem_pts, percent, bar = await get_promotion_progress(target, pts)

    embed = discord.Embed(
        title=f"✨ | رصيد النقاط الإداري",
        description=f"العضو: {target.mention}\n\n"
                    f"💳 **الرصيد الحالي:** `{pts}` نقطة\n"
                    f"🎯 **الهدف القادم:** `{req_pts}` نقطة\n"
                    f"⏳ **المتبقي للترقية:** باقي لك **{rem_pts}** نقطة فقط!\n\n"
                    f"📊 **مؤشر التقدم:**\n{bar} (`{percent}%`)",
        color=discord.Color.from_rgb(46, 204, 113),
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.set_footer(text="منتدى اكسل | قسم الرقابة الإدارية")
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.command(name="أداء", aliases=["performance", "teams"])
async def performance_cmd(ctx):
    embed = await calculate_teams_performance(ctx.guild)
    view = TeamsResetView() if is_admin_or_owner(ctx) else None
    await ctx.send(embed=embed, view=view)

@bot.command(name="نظام")
async def promotion_system_cmd(ctx):
    embed = discord.Embed(title="XL | نظام الترقيات والنقاط الإدارية", color=discord.Color.from_rgb(52, 152, 219))
    rank_lines = []
    for i, rank in enumerate(PROMOTION_ROLES):
        if i + 1 < len(PROMOTION_ROLES):
            needed = PROMOTION_ROLES[i + 1]["points"]
            destination = PROMOTION_ROLES[i + 1]["name"]
        else:
            needed = HIGH_COMMAND_POINTS
            destination = "HIGH COMMAND"
        rank_lines.append(f"{i+1}. **{rank['name']}** ← {needed} نقطة للوصول إلى **{destination}**")
    rank_lines.append(f"8. **HIGH COMMAND** — أعلى رتبة في سلم الترقيات")
    embed.add_field(name="سلم الرتب", value="\n".join(rank_lines), inline=False)
    embed.add_field(name="النقاط المكتسبة", value="إغلاق تذكرة: **1**\nتحذير إداري: **1**\nتايم أوت: **1**\nحرمان رول: **2**\nقبول تقديم هوية: **1**", inline=False)
    embed.add_field(name="آلية الترقية", value="تُصفّر نقاط الإداري إلى **0** بعد كل ترقية، ولا تنتقل النقاط الزائدة للمرحلة التالية. الترقية الآلية تعتمد على بلوغ الحد المطلوب، أما الترقية اليدوية فتتطلب اعتماد المسؤولين. وتبقى الترقية خاضعة للالتزام والنشاط والتقييم وعدم استغلال نظام النقاط.", inline=False)
    embed.set_footer(text="منتدى اكسل | نظام الإدارة")
    await ctx.send(embed=embed)

@bot.command(name="help", aliases=["مساعدة", "الأوامر", "اوامر"])
async def help_command(ctx):
    embed = discord.Embed(
        title="⚔️ | لوحة التحكم والأوامر الإدارية – منتدى اكسل",
        description="مرحباً بك. فيما يلي قائمة الأوامر والأنظمة المتاحة:",
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    embed.add_field(
        name="⭐ نظام التقييم الإداري",
        value="▫️ `.بانل_تقييم` (لنشر بانل أزرار التقييم الفردية لكل إداري بشكل أفقي ومنظم)\n▫️ `.تقييمات` (لعرض سجل تقييمات أي إداري وملاحظاته مع بحث فوري)",
        inline=False
    )
    embed.add_field(
        name="📊 ┋ أوامر النقاط والفرق والبروفايلات",
        value="▫️ `.أداء`\n▫️ `.تيمات`\n▫️ `.نقاط`\n▫️ `.نظام`\n▫️ `.هويات`\n▫️ `.بروفايل`\n▫️ `.توب`\n▫️ `.إضافة_نقاط`\n▫️ `.خصم_نقاط`\n▫️ `.تصفير_نقاط`\n▫️ `.تصفير_الكل` (للحاكم ريان فقط)\n▫️ `.تصفير_الفرق`\n▫️ `.دبل_نقاط`\n▫️ `.عشوائي` (لاختيار فائز من قائمة الأعضاء)",
        inline=False
    )
    embed.add_field(
        name="🛡️ ┋ أوامر العقوبات والفعاليات والتوظيف والفصل",
        value="▫️ `/تحذير`\n▫️ `/تايم_أوت`\n▫️ `/حرمان`\n▫️ `/اعفاء`\n▫️ `/فصل <منشن> <السبب>` (لسحب رتب الإدارة وإزالة الهوية ونشر نموذج الفصل)\n▫️ `.فعاليات` (لبدء فعالية جديدة)\n▫️ `.توظيف <منشن> <الرقم>` (لتوظيف إداري وتعديل اسمه ورتبه)\n▫️ `.ترقية <منشن>` (ترقية يدوية معتمدة)\n▫️ `.فحص_الرتب`\n▫️ `.تفعيل_الكل`\n▫️ `!اونر` (لاستدعاء الأونر)\n▫️ `.لوحة` (لوحة تحكم الرول والتصويت والكود والتقييم والمصوتين)",
        inline=False
    )
    embed.set_footer(text=f"طلب بواسطة: {ctx.author.name}")
    await ctx.send(embed=embed)

@bot.command(name="دبل_نقاط", aliases=["doublepoints", "دبل"])
async def double_points(ctx):
    if not is_admin_or_owner(ctx):
        await ctx.send("❌ مخصص للأدمنستريتر والأونرات فقط!")
        return
    global double_points_end_time
    double_points_end_time = time.time() + 3600
    await ctx.send("🔥 **تم تفعيل مضاعفة النقاط (x2) لمدة ساعة كاملة!**")

@bot.command(name="رتبة", aliases=["giverole"])
async def give_role(ctx, member: discord.Member, role: discord.Role):
    is_owner = ctx.author.id in OWNER_IDS
    
    if member.id == ctx.author.id or (not is_owner and ctx.author.top_role <= role):
        await ctx.send(f"❌ {ctx.author.mention} ماتقدر تعطي نفسك رتبه اعلى منك ياحمار")
        return

    try:
        await member.add_roles(role)
        await ctx.send(f"✅ تم إعطاء رتبة {role.mention} لـ {member.mention}.")
    except:
        await ctx.send("❌ البوت ما عنده صلاحية كافية لتنفيذ هذا الأمر.")

@bot.command(name="سحب_رتبة", aliases=["removerole"])
async def remove_role(ctx, member: discord.Member, role: discord.Role):
    is_owner = ctx.author.id in OWNER_IDS
    
    if member.id == ctx.author.id or (not is_owner and ctx.author.top_role <= role):
        await ctx.send(f"❌ {ctx.author.mention} ماتقدر تعطي نفسك رتبه اعلى منك ياحمار")
        return
        
    try:
        await member.remove_roles(role)
        await ctx.send(f"🔄 تم سحب رتبة {role.mention} من {member.mention}.")
    except:
        await ctx.send("❌ البوت ما عنده صلاحية كافية.")

@bot.command(name="إغلاق", aliases=["اغلاق", "close"])
async def close(ctx):
    await ctx.send("⚠️ **يجب إغلاق التذكرة باستخدام زر الإغلاق المخصص فقط.**")

@bot.command(name="بروفايل", aliases=["profile", "stats"])
async def profile(ctx, member: discord.Member = None):
    target = member or ctx.author
    data = load_data()
    user_info = data.get(str(target.id), {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0})
    if isinstance(user_info, int):
        user_info = {"points": user_info, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
    
    pts = user_info.get('points', 0)
    req_pts, rem_pts, percent, bar = await get_promotion_progress(target, pts)

    embed = discord.Embed(
        title=f"🛡️ | السجل الإداري السيادي لـ {target.name}",
        description=f"فيما يلي تفاصيل الأداء والحالة الإدارية للعضو في منتدى اكسل.",
        color=discord.Color.from_rgb(241, 196, 15),
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    
    embed.add_field(name="📊 إجمالي النقاط", value=f"`{pts}` / `{req_pts}` نقطة للترقية", inline=True)
    embed.add_field(name="📈 نسبة التقدم", value=f"`{percent}%`\n{bar}", inline=False)
    embed.add_field(name="🎯 المتبقي للترقية", value=f"يتبقى **{rem_pts}** نقطة للوصول إلى الرتبة التالية.", inline=False)
    
    embed.add_field(name="👑 عدد الترقيات", value=f"`{user_info.get('total_promotions', 0)}` مرة", inline=True)
    embed.add_field(name="🎫 التكتات", value=f"`{user_info.get('tickets', 0)}`", inline=True)
    embed.add_field(name="🪪 الهويات", value=f"`{user_info.get('identities', 0)}`", inline=True)
    
    embed.set_footer(text="منتدى اكسل | نظام الأداء الإداري الموحد", icon_url=ctx.guild.icon.url if ctx.guild and ctx.guild.icon else None)
    await ctx.send(embed=embed)

@bot.command(name="نقاط", aliases=["points"])
async def points(ctx, member: discord.Member = None):
    target = member or ctx.author
    data = load_data()
    user_info = data.get(str(target.id), {"points": 0})
    pts = user_info.get("points", 0) if isinstance(user_info, dict) else user_info
    
    req_pts, rem_pts, percent, bar = await get_promotion_progress(target, pts)

    embed = discord.Embed(
        title=f"✨ | رصيد النقاط الإداري",
        description=f"العضو: {target.mention}\n\n"
                    f"💳 **الرصيد الحالي:** `{pts}` نقطة\n"
                    f"🎯 **الهدف القادم:** `{req_pts}` نقطة\n"
                    f"⏳ **المتبقي للترقية:** باقي لك **{rem_pts}** نقطة فقط!\n\n"
                    f"📊 **مؤشر التقدم:**\n{bar} (`{percent}%`)",
        color=discord.Color.from_rgb(46, 204, 113),
        timestamp=discord.utils.utcnow()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.set_footer(text="منتدى اكسل | قسم الرقابة الإدارية")
    await ctx.send(embed=embed)

@bot.command(name="إضافة_نقاط", aliases=["addpoints"])
async def addpoints(ctx, member: discord.Member, amount: int):
    if not can_manage_points(ctx): return await ctx.send("❌ مخصص للرتب القيادية فقط!")
    
    if member.id == ctx.author.id and any(role.id == POINTS_CONTROL_ROLE_ID for role in ctx.author.roles):
        await ctx.send(f"❌ {ctx.author.mention} ماتقدر تعطي نفسك نقاط يالوح")
        return

    data = load_data()
    uid = str(member.id)
    if uid not in data or not isinstance(data[uid], dict): data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
    data[uid]["points"] += amount
    save_data(data, ctx.guild)
    await ctx.send(f"✨ تم إضافة `{amount}` نقطة لـ {member.mention}.")
    await check_and_promote(ctx, member, data[uid]["points"])

@bot.command(name="خصم_نقاط", aliases=["removepoints"])
async def removepoints(ctx, member: discord.Member, amount: int):
    if not can_manage_points(ctx): return await ctx.send("❌ مخصص للرتب القيادية فقط!")
    data = load_data()
    uid = str(member.id)
    if uid in data and isinstance(data[uid], dict):
        data[uid]["points"] = max(0, data[uid]["points"] - amount)
        save_data(data, ctx.guild)
        await ctx.send(f"📉 تم خصم `{amount}` نقطة من {member.mention}.")

@bot.command(name="تصفير_نقاط", aliases=["resetpoints"])
async def resetpoints(ctx, member: discord.Member):
    if not can_manage_points(ctx): return await ctx.send("❌ مخصص للرتب القيادية فقط!")
    data = load_data()
    uid = str(member.id)
    if uid in data:
        data[uid] = {"points": 0, "tickets": 0, "warns": 0, "timeouts": 0, "bans": 0, "identities": 0, "total_promotions": 0}
        save_data(data, ctx.guild)
        await ctx.send(f"🔄 تم تصفير نقاط {member.mention}.")

@bot.command(name="تصفير_الكل")
async def reset_all_points(ctx):
    # صلاحية حصرية للحاكم ريان — لا تعتمد على OWNER_IDS أو صلاحيات السيرفر.
    if ctx.author.id not in OWNER_IDS:
        return await ctx.send("❌ هذا الأمر مخصص للحاكم ريان فقط.")

    data = load_data()
    reset_count = 0
    for uid, info in data.items():
        if isinstance(info, dict):
            info["points"] = 0
        else:
            # دعم تنسيق البيانات القديم الذي كان يخزن الرصيد كرقم مباشر.
            data[uid] = 0
        reset_count += 1

    save_data(data, ctx.guild)
    await ctx.send(
        f"🔄 تم تصفير نقاط جميع الإداريين بنجاح.\n"
        f"عدد السجلات التي تم تصفيرها: **{reset_count}**\n"
        "تم الاحتفاظ بإحصائيات النشاط وسجل الترقيات دون تغيير."
    )

@bot.command(name="توب", aliases=["leaderboard", "top"])
async def leaderboard(ctx: commands.Context):
    data = load_data()
    if not data: return await ctx.send("📊 لا توجد بيانات.")
    sorted_users = sorted([(int(uid), info["points"] if isinstance(info, dict) else info) for uid, info in data.items()], key=lambda x: x[1], reverse=True)
    desc = "".join([f"`#{i}` <@{uid}> — **{pts}** نقطة\n" for i, (uid, pts) in enumerate(sorted_users[:10], 1)])
    await ctx.send(embed=discord.Embed(title="🏆 | لوحة الشرف", description=desc, color=discord.Color.from_rgb(241, 196, 15)))

@bot.command(name="تصفير_الفرق", aliases=["reset_teams"])
async def reset_teams_cmd(ctx):
    if not is_admin_or_owner(ctx):
        await ctx.send("❌ مخصص للأدمنستريتر والأونرات فقط!")
        return
    
    guild = ctx.guild
    guild_id_str = str(guild.id)
    bonuses = load_team_bonuses()
    persistent = load_team_persistent()
    
    guild_persistent = persistent.get(guild_id_str, {"t1_total": 0, "t2_total": 0})
    t1_base = guild_persistent.get("t1_total", 0)
    t2_base = guild_persistent.get("t2_total", 0)

    guild_bonus = bonuses.get(guild_id_str, {"t1_extra": 0, "t2_extra": 0})
    t1_base += guild_bonus.get("t1_extra", 0)
    t2_base += guild_bonus.get("t2_extra", 0)

    reset_data = load_teams_reset()
    reset_data[guild_id_str] = {
        "t1_base": t1_base,
        "t2_base": t2_base,
        "time": time.time()
    }
    save_teams_reset(reset_data)

    team_1_role = guild.get_role(TEAM_1_ROLE_ID)
    team_2_role = guild.get_role(TEAM_2_ROLE_ID)
    t1_members = [m for m in guild.members if team_1_role in m.roles] if team_1_role else []
    t2_members = [m for m in guild.members if team_2_role in m.roles] if team_2_role else []
    data = load_data()

    t1_t_sum = t1_i_sum = t1_p_sum = 0
    for m in t1_members:
        u_info = data.get(str(m.id), {})
        if isinstance(u_info, dict):
            t1_t_sum += u_info.get("tickets", 0)
            t1_i_sum += u_info.get("identities", 0)
            t1_p_sum += u_info.get("total_promotions", 0)

    t2_t_sum = t2_i_sum = t2_p_sum = 0
    for m in t2_members:
        u_info = data.get(str(m.id), {})
        if isinstance(u_info, dict):
            t2_t_sum += u_info.get("tickets", 0)
            t2_i_sum += u_info.get("identities", 0)
            t2_p_sum += u_info.get("total_promotions", 0)

    stats_resets = load_team_stats_reset()
    stats_resets[guild_id_str] = {
        "t1_tickets_base": t1_t_sum, "t1_identities_base": t1_i_sum, "t1_promotions_base": t1_p_sum,
        "t2_tickets_base": t2_t_sum, "t2_identities_base": t2_i_sum, "t2_promotions_base": t2_p_sum
    }
    save_team_stats_reset(stats_resets)

    await ctx.send("🔄 **تم تصفير المجموع التنافسي وإحصائيات التكتات والترقيات الأسبوعية للفرق بالكامل!** 🚀")
    await send_unified_log(guild, "🔄 | تصفير تنافس وإحصائيات الفرق", f"قام {ctx.author.mention} بتصفير التنافس وإحصائيات التكتات والترقيات للفرق أسبوعياً.", discord.Color.from_rgb(231, 76, 60))

# ============================================================
# نظام التذاكر القابل للتخصيص
# ============================================================
TICKETS_CONFIG_FILE = "tickets_config.json"
TICKETS_STATE_FILE = "tickets_state.json"
TICKETS_TRANSCRIPTS_DIR = "ticket_transcripts"

def ticket_cfg():
    cfg = load_json(TICKETS_CONFIG_FILE)
    cfg.setdefault("categories", {})
    cfg.setdefault("panel_channel_id", 0)
    cfg.setdefault("log_channel_id", 0)
    cfg.setdefault("panel_title", "مركز خدمة الأعضاء")
    cfg.setdefault("panel_description", "اختر القسم المناسب من القائمة لفتح تذكرة.")
    cfg.setdefault("show_guild_icon", True)
    cfg.setdefault("welcome_text", "أهلاً بك {user}، اشرح طلبك وسيتم خدمتك من قبل الطاقم المختص.")
    cfg.setdefault("owner_call_role_id", 0)
    cfg.setdefault("admin_call_role_id", 0)
    return cfg

def ticket_states():
    return load_json(TICKETS_STATE_FILE)

def save_ticket_state(data):
    save_json(TICKETS_STATE_FILE, data)

def ticket_is_staff(member, category_cfg=None):
    if member.guild_permissions.administrator or has_owner_or_control_role(member) or member.id in OWNER_IDS:
        return True
    role_ids = set()
    if category_cfg:
        role_ids.update(int(x) for x in category_cfg.get("staff_role_ids", []) if str(x).isdigit())
    return any(r.id in role_ids for r in member.roles)

async def ticket_log(guild, title, description, color=discord.Color.blurple()):
    cfg = ticket_cfg()
    channel = guild.get_channel(int(cfg.get("log_channel_id", 0) or 0))
    if channel:
        embed = discord.Embed(title=title, description=description, color=color, timestamp=discord.utils.utcnow())
        await channel.send(embed=embed)


class TicketClosedManagementView(discord.ui.View):
    def __init__(self, channel_id):
        super().__init__(timeout=None)
        self.channel_id = channel_id

    def is_staff(self, member, state):
        cfg = ticket_cfg().get("categories", {}).get(state.get("category"), {})
        return ticket_is_staff(member, cfg) or member.guild_permissions.administrator

    @discord.ui.button(label="إعادة فتح التذكرة", emoji="🔓", style=discord.ButtonStyle.success, custom_id="ticket:reopen")
    async def reopen(self, interaction, button):
        states = ticket_states()
        state = states.get(str(self.channel_id))
        if not state or not state.get("closed"):
            return await interaction.response.send_message("التذكرة ليست مغلقة.", ephemeral=True)
        if not self.is_staff(interaction.user, state):
            return await interaction.response.send_message("هذا الخيار للإدارة فقط.", ephemeral=True)
        state["closed"] = False
        state.pop("closed_at", None)
        state.pop("closed_by", None)
        save_ticket_state(states)
        owner = interaction.guild.get_member(int(state.get("user_id", 0) or 0))
        if owner:
            await interaction.channel.set_permissions(owner, overwrite=discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True, add_reactions=True))
        cat = ticket_cfg().get("categories", {}).get(state.get("category"), {})
        for rid in cat.get("staff_role_ids", []):
            role = interaction.guild.get_role(int(rid))
            if role:
                await interaction.channel.set_permissions(role, overwrite=discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True))
        try:
            new_name = interaction.channel.name.removeprefix("closed-")
            await interaction.channel.edit(name=new_name)
        except Exception:
            pass
        await interaction.response.send_message("🔓 تمت إعادة فتح التذكرة.", view=TicketControls())
        await ticket_log(interaction.guild, "🔓 إعادة فتح تذكرة", f"{interaction.channel.mention} بواسطة {interaction.user.mention}")

    @discord.ui.button(label="حذف الروم", emoji="🗑️", style=discord.ButtonStyle.danger, custom_id="ticket:delete_closed")
    async def delete_closed(self, interaction, button):
        states = ticket_states()
        state = states.get(str(self.channel_id))
        if not state or not state.get("closed"):
            return await interaction.response.send_message("لا يمكن حذف الروم قبل إغلاق التذكرة.", ephemeral=True)
        if not self.is_staff(interaction.user, state):
            return await interaction.response.send_message("هذا الخيار للإدارة فقط.", ephemeral=True)
        await interaction.response.send_message("سيتم حذف روم التذكرة خلال 5 ثوانٍ.", ephemeral=True)
        await ticket_log(interaction.guild, "🗑️ حذف تذكرة", f"الروم: **{interaction.channel.name}** بواسطة {interaction.user.mention}")
        await asyncio.sleep(5)
        try:
            states = ticket_states()
            states.pop(str(self.channel_id), None)
            save_ticket_state(states)
            await interaction.channel.delete(reason=f"حذف تذكرة مغلقة بواسطة {interaction.user}")
        except Exception:
            pass

async def ticket_close(channel, actor, reason="إغلاق التذكرة"):
    states = ticket_states()
    state = states.get(str(channel.id))
    if not state or state.get("closed"):
        return False
    state["closed"] = True
    state["closed_by"] = actor.id
    state["closed_at"] = time.time()
    save_ticket_state(states)

    # تُمنح النقاط للمستلم مرة واحدة فقط، وبنفس دالة النقاط الأصلية.
    recipient_id = int(state.get("claimed_by", 0) or 0)
    if recipient_id and not state.get("points_awarded"):
        staff = channel.guild.get_member(recipient_id)
        if staff:
            state["points_awarded"] = True
            save_ticket_state(states)
            await add_points_direct(channel.guild, staff, 1, "إغلاق تذكرة (المستلم)", target_type="ticket")

    await ticket_log(channel.guild, "🔒 إغلاق تذكرة", f"الروم: {channel.mention}\nصاحب التذكرة: <@{state.get('user_id')}>\nالمستلم: <@{recipient_id}>\nبواسطة: {actor.mention}\nالسبب: {reason}", discord.Color.red())
    await ticket_send_transcript(channel, state)

    user = channel.guild.get_member(int(state.get("user_id", 0) or 0))
    if user:
        try:
            view = TicketRatingView(channel.id, user.id)
            await user.send(f"انتهت تذكرتك في **{channel.guild.name}**. نرجو تقييم الخدمة:", view=view)
        except Exception:
            await ticket_log(channel.guild, "تعذر إرسال التقييم", f"لم أتمكن من إرسال رسالة التقييم إلى <@{user.id}> بسبب إعدادات الخاص.", discord.Color.orange())

    for target in channel.overwrites:
        if isinstance(target, discord.Member) and target.id != recipient_id:
            try:
                await channel.set_permissions(target, overwrite=discord.PermissionOverwrite(view_channel=False), reason="إغلاق التذكرة")
            except Exception:
                pass
    try:
        await channel.edit(name=f"closed-{channel.name}"[:100], reason=reason)
    except Exception:
        pass
    try:
        await channel.send(
            "🔒 **تم إغلاق التذكرة.**\\nيمكن للإداري إعادة فتحها أو حذف الروم نهائياً من الأزرار التالية.",
            view=TicketClosedManagementView(channel.id)
        )
    except Exception as exc:
        print(f"Ticket close controls error: {exc}")
    return True

async def ticket_send_transcript(channel, state):
    import io, html
    cfg = ticket_cfg()
    log_channel = channel.guild.get_channel(int(cfg.get("log_channel_id", 0) or 0))
    if not log_channel:
        return
    lines = [f"Transcript: #{channel.name}", f"Guild: {channel.guild.name}", f"Ticket owner ID: {state.get('user_id')}", f"Claimed by ID: {state.get('claimed_by')}", "", "=== Messages ==="]
    try:
        async for msg in channel.history(limit=None, oldest_first=True):
            stamp = msg.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
            lines.append(f"[{stamp}] {msg.author} ({msg.author.id}): {msg.content}")
            for attachment in msg.attachments:
                lines.append(f"[ATTACHMENT] {attachment.filename}: {attachment.url}")
            for embed in msg.embeds:
                lines.append(f"[EMBED] {embed.title or ''} | {embed.description or ''}")
    except Exception as exc:
        lines.append(f"[ERROR READING HISTORY] {exc}")
    lines += ["", "=== Deleted messages captured while bot was online ==="]
    for item in state.get("deleted_messages", []):
        lines.append(f"[{item.get('time')}] {item.get('author')} ({item.get('author_id')}): {item.get('content')}")
    lines += ["", "=== Edited message snapshots captured while bot was online ==="]
    for item in state.get("edited_messages", []):
        lines.append(f"[{item.get('time')}] {item.get('author')} ({item.get('author_id')}): {item.get('before')} -> {item.get('after')}")
    payload = io.BytesIO("\n".join(lines).encode("utf-8"))
    payload.seek(0)
    try:
        await log_channel.send(content=f"📁 نسخة محادثة التذكرة **{channel.name}**", file=discord.File(payload, filename=f"transcript-{channel.id}.txt"))
    except Exception as exc:
        print(f"Ticket transcript error: {exc}")

class TicketRatingView(discord.ui.View):
    def __init__(self, channel_id, user_id):
        super().__init__(timeout=7 * 24 * 60 * 60)
        self.channel_id, self.user_id = channel_id, user_id
        for score in range(1, 6):
            b = discord.ui.Button(label=f"⭐ {score}", style=discord.ButtonStyle.secondary, custom_id=f"ticket_rate:{channel_id}:{user_id}:{score}")
            b.callback = self.make_callback(score)
            self.add_item(b)
    def make_callback(self, score):
        async def callback(interaction):
            if interaction.user.id != self.user_id:
                return await interaction.response.send_message("هذا التقييم ليس مخصصاً لك.", ephemeral=True)
            ratings = load_ratings()
            ratings.setdefault("ticket_ratings", []).append({"channel_id": self.channel_id, "user_id": self.user_id, "score": score, "at": time.time()})
            save_ratings(ratings, interaction.guild)
            await interaction.response.send_message(f"تم تسجيل تقييمك: **{score}/5**. شكراً لك.", ephemeral=True)
            for child in self.children: child.disabled = True
            try: await interaction.message.edit(view=self)
            except Exception: pass
        return callback

class TicketClaimButton(discord.ui.Button):
    def __init__(self): super().__init__(label="استلام التذكرة", emoji="📥", style=discord.ButtonStyle.success, custom_id="ticket:claim")
    async def callback(self, interaction):
        state = ticket_states().get(str(interaction.channel.id))
        if not state or state.get("closed"): return await interaction.response.send_message("التذكرة مغلقة.", ephemeral=True)
        cfg = ticket_cfg()["categories"].get(state.get("category"), {})
        if not ticket_is_staff(interaction.user, cfg): return await interaction.response.send_message("هذا الزر للإدارة المختصة فقط.", ephemeral=True)
        if state.get("claimed_by"): return await interaction.response.send_message(f"التذكرة مستلمة بالفعل من <@{state['claimed_by']}>.", ephemeral=True)
        state["claimed_by"] = interaction.user.id
        save_ticket_state(ticket_states() | {str(interaction.channel.id): state})
        # بعد الاستلام تبقى التذكرة ظاهرة لبقية طاقم القسم للقراءة فقط،
        # بينما الكتابة تكون لصاحب التذكرة والإداري المستلم.
        for role_id in cfg.get("staff_role_ids", []):
            role = interaction.guild.get_role(int(role_id))
            if role:
                await interaction.channel.set_permissions(
                    role,
                    overwrite=discord.PermissionOverwrite(
                        view_channel=True,
                        read_message_history=True,
                        send_messages=False,
                        send_messages_in_threads=False,
                        add_reactions=False,
                        attach_files=False,
                        embed_links=False
                    ),
                    reason="جعل التذكرة للقراءة فقط لبقية الطاقم بعد الاستلام"
                )
        await interaction.channel.set_permissions(
            interaction.user,
            overwrite=discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True, add_reactions=True
            ),
            reason="الإداري المستلم للتذكرة"
        )
        owner = interaction.guild.get_member(int(state.get("user_id", 0) or 0))
        if owner:
            await interaction.channel.set_permissions(
                owner,
                overwrite=discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True,
                    attach_files=True, embed_links=True, add_reactions=True
                ),
                reason="صاحب التذكرة"
            )
        await interaction.response.send_message(f"تم استلام التذكرة بواسطة {interaction.user.mention}، وتم حصر الوصول على المستلم وصاحب التذكرة.")
        await ticket_log(interaction.guild, "📥 استلام تذكرة", f"{interaction.user.mention} استلم {interaction.channel.mention}")

class TicketStaffButton(discord.ui.Button):
    def __init__(self, key, label, style=discord.ButtonStyle.secondary):
        super().__init__(label=label, style=style, custom_id=f"ticket:{key}")
        self.key = key
    async def callback(self, interaction):
        states = ticket_states(); state = states.get(str(interaction.channel.id))
        if not state or state.get("closed"): return await interaction.response.send_message("التذكرة مغلقة.", ephemeral=True)
        cfg = ticket_cfg()["categories"].get(state.get("category"), {})
        is_ticket_owner = interaction.user.id == int(state.get("user_id", 0) or 0)
        if self.key in ("close", "owner", "admincall"):
            if not is_ticket_owner and not ticket_is_staff(interaction.user, cfg):
                return await interaction.response.send_message("هذا الزر لصاحب التذكرة أو الإدارة المخولة فقط.", ephemeral=True)
        elif not ticket_is_staff(interaction.user, cfg):
            return await interaction.response.send_message("هذا الزر للإدارة فقط.", ephemeral=True)
        elif state.get("claimed_by") and interaction.user.id != int(state.get("claimed_by", 0)):
            return await interaction.response.send_message("التذكرة مستلمة من إداري آخر. بقية الطاقم يمكنهم الاطلاع فقط.", ephemeral=True)
        if self.key == "close":
            await interaction.response.send_message("جارٍ إغلاق التذكرة وحفظ المحادثة...", ephemeral=True)
            await ticket_close(interaction.channel, interaction.user, "إغلاق إداري")
        elif self.key == "owner":
            if state.get("owner_called"): return await interaction.response.send_message("تم استدعاء مالك السيرفر مسبقاً.", ephemeral=True)
            state["owner_called"] = True; save_ticket_state(states)
            owner = interaction.guild.owner
            await interaction.response.send_message(f"🚨 تم استدعاء مالك السيرفر {owner.mention if owner else ''}.")
            await ticket_log(interaction.guild, "استدعاء مالك السيرفر", f"بواسطة {interaction.user.mention} في {interaction.channel.mention}")
        elif self.key == "admincall":
            if state.get("admin_called"): return await interaction.response.send_message("تم استدعاء الإدارة مسبقاً.", ephemeral=True)
            state["admin_called"] = True; save_ticket_state(states)
            role_id = int(ticket_cfg().get("admin_call_role_id", 0) or 0); role = interaction.guild.get_role(role_id)
            await interaction.response.send_message(f"🚨 تم استدعاء الإدارة {role.mention if role else ''}.")
        elif self.key == "addmember":
            await interaction.response.send_modal(TicketMemberModal())
        elif self.key == "rename":
            await interaction.response.send_modal(TicketRenameModal())
        elif self.key == "escalate":
            high_id = int(cfg.get("high_role_id", 0) or 0); role = interaction.guild.get_role(high_id)
            if role: await interaction.channel.set_permissions(role, view_channel=True, send_messages=True, read_message_history=True)
            await interaction.response.send_message(f"تم تصعيد التذكرة للإدارة العليا {role.mention if role else ''}.")
        elif self.key == "warnuser":
            await interaction.response.send_message(f"{interaction.user.mention} ينبهك بمتابعة التذكرة والرد هنا.", allowed_mentions=discord.AllowedMentions(users=True))
        elif self.key == "warnstaff":
            await interaction.response.send_message("🔔 تنبيه للطاقم الإداري: توجد تذكرة تحتاج متابعة.")
        elif self.key == "idle":
            await interaction.response.send_modal(TicketIdleModal())

class TicketMemberModal(discord.ui.Modal, title="إضافة عضو للتذكرة"):
    member_id = discord.ui.TextInput(label="ايدي العضو", placeholder="123456789012345678")
    async def on_submit(self, interaction):
        try: member = interaction.guild.get_member(int(str(self.member_id)))
        except: member = None
        if not member: return await interaction.response.send_message("لم أجد العضو. تأكد من الآيدي.", ephemeral=True)
        await interaction.channel.set_permissions(member, view_channel=True, send_messages=True, read_message_history=True)
        await interaction.response.send_message(f"تمت إضافة {member.mention}.")

class TicketRenameModal(discord.ui.Modal, title="تغيير اسم التذكرة"):
    new_name = discord.ui.TextInput(label="الاسم الجديد", max_length=90)
    async def on_submit(self, interaction):
        name = re.sub(r"[^\w\-]", "-", str(self.new_name).strip().lower())[:90]
        await interaction.channel.edit(name=name)
        await interaction.response.send_message(f"تم تغيير اسم التذكرة إلى `{name}`.", ephemeral=True)

class TicketIdleModal(discord.ui.Modal, title="تحديد مدة الخمول"):
    minutes = discord.ui.TextInput(label="المدة بالدقائق", placeholder="مثال: 30", max_length=6)
    async def on_submit(self, interaction):
        try: mins = int(str(self.minutes))
        except: return await interaction.response.send_message("اكتب عدد دقائق صحيح.", ephemeral=True)
        if mins < 1 or mins > 10080: return await interaction.response.send_message("المدة من دقيقة إلى 7 أيام.", ephemeral=True)
        states = ticket_states(); state = states.get(str(interaction.channel.id))
        if not state: return await interaction.response.send_message("بيانات التذكرة غير موجودة.", ephemeral=True)
        state["idle_close_at"] = time.time() + mins * 60; save_ticket_state(states)
        await interaction.response.send_message(f"تم ضبط الخمول. ستغلق التذكرة بعد **{mins} دقيقة** إذا لم يُلغَ المؤقت.")
        async def delayed_close(ch_id, deadline):
            await asyncio.sleep(max(0, deadline-time.time()))
            current = ticket_states().get(str(ch_id))
            if current and not current.get("closed") and current.get("idle_close_at") == deadline:
                ch = interaction.guild.get_channel(ch_id)
                if ch: await ticket_close(ch, interaction.user, "انتهاء مدة الخمول")
        asyncio.create_task(delayed_close(interaction.channel.id, state["idle_close_at"]))

class TicketControls(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketClaimButton())
        for key, label, emoji, style in [
            ("close", "إغلاق التذكرة", "🔒", "danger"),
            ("owner", "استدعاء المالك", "👑", "secondary"),
            ("admincall", "استدعاء الإدارة", "📣", "secondary"),
            ("addmember", "إضافة عضو", "👥", "secondary"),
            ("escalate", "تصعيد للإدارة العليا", "⬆️", "primary"),
            ("warnuser", "تنبيه العضو", "🔔", "secondary"),
            ("warnstaff", "تنبيه الطاقم", "📢", "secondary"),
            ("rename", "تغيير الاسم", "✏️", "secondary"),
            ("idle", "ضبط الخمول", "⏳", "secondary")
        ]:
            button = TicketStaffButton(key, label, discord.ButtonStyle.danger if style == "danger" else discord.ButtonStyle.primary if style == "primary" else discord.ButtonStyle.secondary)
            button.emoji = emoji
            self.add_item(button)

class TicketOpenSelect(discord.ui.Select):
    def __init__(self):
        cfg = ticket_cfg(); options=[]
        for key, item in list(cfg["categories"].items())[:25]:
            if item.get("enabled", True): options.append(discord.SelectOption(label=item.get("name", key)[:100], value=key, description=item.get("description", "فتح تذكرة")[:100], emoji=item.get("emoji") or None))
        if not options: options=[discord.SelectOption(label="لا توجد أقسام مفعلة", value="none", description="تواصل مع الإدارة")]
        super().__init__(placeholder="اختر قسم التذكرة", min_values=1, max_values=1, options=options, custom_id="ticket:open_select")
    async def callback(self, interaction):
        key=self.values[0]; cfg=ticket_cfg(); item=cfg["categories"].get(key)
        if not item: return await interaction.response.send_message("القسم غير متاح حالياً.", ephemeral=True)
        states=ticket_states()
        for cid, st in states.items():
            if st.get("guild_id")==interaction.guild.id and st.get("user_id")==interaction.user.id and not st.get("closed"):
                existing=interaction.guild.get_channel(int(cid))
                if existing: return await interaction.response.send_message(f"لديك تذكرة مفتوحة بالفعل: {existing.mention}", ephemeral=True)
        overwrites={interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False), interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True), interaction.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, read_message_history=True)}
        for rid in item.get("staff_role_ids", []):
            role=interaction.guild.get_role(int(rid))
            if role: overwrites[role]=discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        category=interaction.guild.get_channel(int(item.get("category_channel_id",0) or 0))
        name=f"ticket-{interaction.user.name}".lower(); name=re.sub(r"[^a-z0-9-]", "-", name)[:90]
        channel=await interaction.guild.create_text_channel(name, category=category if isinstance(category, discord.CategoryChannel) else None, overwrites=overwrites, reason="فتح تذكرة")
        states[str(channel.id)]={"guild_id":interaction.guild.id,"user_id":interaction.user.id,"category":key,"claimed_by":0,"opened_at":time.time(),"closed":False,"owner_called":False,"admin_called":False,"deleted_messages":[],"edited_messages":[]}
        save_ticket_state(states)
        welcome=cfg.get("welcome_text", "").replace("{user}", interaction.user.mention).replace("{server}", interaction.guild.name)
        embed=discord.Embed(title=f"🎫 {item.get('name', 'تذكرة')}", description=welcome, color=discord.Color.blurple())
        if cfg.get("show_guild_icon") and interaction.guild.icon: embed.set_thumbnail(url=interaction.guild.icon.url)
        embed.add_field(name="صاحب التذكرة", value=interaction.user.mention, inline=True)
        embed.add_field(name="الحالة", value="بانتظار الاستلام", inline=True)
        staff_mentions = []
        for role_id in item.get("staff_role_ids", []):
            role = interaction.guild.get_role(int(role_id))
            if role:
                staff_mentions.append(role.mention)
        mention_text = " ".join(staff_mentions)
        content = " ".join(part for part in [interaction.user.mention, mention_text] if part)
        allowed = discord.AllowedMentions(users=True, roles=True, everyone=False)
        await channel.send(content=content or None, embed=embed, view=TicketControls(), allowed_mentions=allowed)
        await interaction.response.send_message(f"تم فتح تذكرتك: {channel.mention}", ephemeral=True)
        await ticket_log(interaction.guild, "🎫 تذكرة جديدة", f"{channel.mention}\nالعضو: {interaction.user.mention}\nالقسم: **{item.get('name', key)}**")

class TicketPanelRefreshButton(discord.ui.Button):
    def __init__(self):
        super().__init__(label="تحديث القائمة", emoji="🔄", style=discord.ButtonStyle.secondary, custom_id="ticket:refresh_panel")
    async def callback(self, interaction):
        # Rebuild options from current config so edits/additions/removals appear immediately.
        await interaction.response.edit_message(view=TicketPanelView())
        try:
            await interaction.followup.send("تم تحديث قائمة أقسام التذاكر.", ephemeral=True)
        except discord.HTTPException:
            pass

class TicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketOpenSelect())
        self.add_item(TicketPanelRefreshButton())

def ticket_make_key(name, categories):
    """Create a stable internal key automatically; admins never type IDs/keys."""
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24]
    if not base:
        base = f"section-{int(time.time())}"
    key = base
    n = 2
    while key in categories:
        key = f"{base[:20]}-{n}"
        n += 1
    return key

class TicketCategoryModal(discord.ui.Modal, title="إضافة قسم تذاكر"):
    name = discord.ui.TextInput(label="اسم القسم", max_length=80, placeholder="مثال: الدعم الفني")
    description = discord.ui.TextInput(label="الوصف الظاهر للعضو", required=False, style=discord.TextStyle.paragraph, max_length=1000)
    emoji = discord.ui.TextInput(label="الإيموجي (اختياري)", required=False, max_length=30)
    def __init__(self, edit_key=None):
        super().__init__(title="تعديل قسم تذاكر" if edit_key else "إضافة قسم تذاكر")
        self.edit_key = edit_key
        if edit_key:
            item = ticket_cfg()["categories"].get(edit_key, {})
            self.name.default = item.get("name", "")
            self.description.default = item.get("description", "")
            self.emoji.default = item.get("emoji", "")
    async def on_submit(self, interaction):
        cfg = ticket_cfg()
        key = self.edit_key or ticket_make_key(str(self.name).strip(), cfg["categories"])
        old = cfg["categories"].get(key, {})
        cfg["categories"][key] = {
            **old,
            "name": str(self.name).strip(),
            "description": str(self.description).strip(),
            "emoji": str(self.emoji).strip(),
            "staff_role_ids": old.get("staff_role_ids", []),
            "category_channel_id": old.get("category_channel_id", 0),
            "enabled": old.get("enabled", True),
        }
        save_json(TICKETS_CONFIG_FILE, cfg)
        await interaction.response.send_message(
            f"تم حفظ القسم **{self.name}**. اختر رتب الإدارة والكاتجوري من القوائم التالية:",
            view=TicketCategorySettingsView(key), ephemeral=True)

class TicketCategoryRoleSelect(discord.ui.RoleSelect):
    def __init__(self, key):
        self.key = key
        super().__init__(placeholder="① اختر رتب الإدارة المسؤولة عن القسم", min_values=1, max_values=10)
    async def callback(self, interaction):
        cfg = ticket_cfg()
        if self.key not in cfg["categories"]:
            return await interaction.response.send_message("القسم لم يعد موجوداً.", ephemeral=True)
        cfg["categories"][self.key]["staff_role_ids"] = [r.id for r in self.values]
        save_json(TICKETS_CONFIG_FILE, cfg)
        await interaction.response.send_message("تم حفظ رتب الإدارة للقسم.", ephemeral=True)

class TicketCategoryChannelSelect(discord.ui.ChannelSelect):
    def __init__(self, key):
        self.key = key
        super().__init__(placeholder="② اختر كاتجوري إنشاء تذاكر هذا القسم", channel_types=[discord.ChannelType.category], min_values=1, max_values=1)
    async def callback(self, interaction):
        cfg = ticket_cfg()
        if self.key not in cfg["categories"]:
            return await interaction.response.send_message("القسم لم يعد موجوداً.", ephemeral=True)
        cfg["categories"][self.key]["category_channel_id"] = self.values[0].id
        save_json(TICKETS_CONFIG_FILE, cfg)
        await interaction.response.send_message(f"تم تحديد كاتجوري **{self.values[0].name}** لهذا القسم.", ephemeral=True)

class TicketCategorySettingsView(discord.ui.View):
    def __init__(self, key):
        super().__init__(timeout=300)
        self.add_item(TicketCategoryRoleSelect(key))
        self.add_item(TicketCategoryChannelSelect(key))

class TicketCategoryPicker(discord.ui.Select):
    def __init__(self, action):
        self.action = action
        cats = ticket_cfg().get("categories", {})
        opts = [discord.SelectOption(label=v.get("name", k)[:100], value=k, description=(v.get("description") or "إعدادات القسم")[:100]) for k,v in list(cats.items())[:25]]
        if not opts:
            opts = [discord.SelectOption(label="لا توجد أقسام", value="__none__", description="أضف قسماً أولاً")]
        super().__init__(placeholder="اختر القسم من القائمة", min_values=1, max_values=1, options=opts)
    async def callback(self, interaction):
        key = self.values[0]
        if key == "__none__":
            return await interaction.response.send_message("لا توجد أقسام حالياً. استخدم زر إضافة قسم.", ephemeral=True)
        cfg = ticket_cfg()
        if key not in cfg["categories"]:
            return await interaction.response.send_message("القسم غير موجود، افتح لوحة الإدارة مجدداً.", ephemeral=True)
        if self.action == "edit":
            await interaction.response.send_modal(TicketCategoryModal(edit_key=key))
        elif self.action == "configure":
            await interaction.response.send_message(f"إعدادات **{cfg['categories'][key].get('name', key)}**:", view=TicketCategorySettingsView(key), ephemeral=True)
        elif self.action == "delete":
            del cfg["categories"][key]
            save_json(TICKETS_CONFIG_FILE, cfg)
            await interaction.response.send_message("تم حذف القسم. استخدم `.بانل_التذاكر` لنشر اللوحة المحدثة.", ephemeral=True)

class TicketCategoryPickerView(discord.ui.View):
    def __init__(self, action):
        super().__init__(timeout=180)
        self.add_item(TicketCategoryPicker(action))

class TicketGlobalChannelSelect(discord.ui.ChannelSelect):
    def __init__(self, config_key, placeholder):
        self.config_key = config_key
        super().__init__(placeholder=placeholder, channel_types=[discord.ChannelType.text], min_values=1, max_values=1)
    async def callback(self, interaction):
        cfg = ticket_cfg(); cfg[self.config_key] = self.values[0].id
        save_json(TICKETS_CONFIG_FILE, cfg)
        await interaction.response.send_message(f"تم تحديد الروم: {self.values[0].mention}", ephemeral=True)

class TicketGlobalSettingsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(TicketGlobalChannelSelect("panel_channel_id", "① اختر روم نشر لوحة التذاكر"))
        self.add_item(TicketGlobalChannelSelect("log_channel_id", "② اختر روم لوقات التذاكر"))


class TicketPanelEditModal(discord.ui.Modal, title="تعديل لوحة التذاكر"):
    panel_title = discord.ui.TextInput(label="عنوان اللوحة", max_length=256, required=True)
    panel_description = discord.ui.TextInput(label="الوصف الخارجي للوحة", style=discord.TextStyle.paragraph, max_length=4000, required=True)

    def __init__(self):
        super().__init__(title="تعديل لوحة التذاكر")
        cfg = ticket_cfg()
        self.panel_title.default = cfg.get("panel_title", "مركز خدمة الأعضاء")[:256]
        self.panel_description.default = cfg.get("panel_description", "اختر القسم المناسب من القائمة لفتح تذكرة.")[:4000]

    async def on_submit(self, interaction):
        cfg = ticket_cfg()
        cfg["panel_title"] = str(self.panel_title).strip()
        cfg["panel_description"] = str(self.panel_description).strip()
        save_json(TICKETS_CONFIG_FILE, cfg)
        await interaction.response.send_message("تم حفظ عنوان ووصف اللوحة. استخدم `.بانل_التذاكر` لنشر النسخة المحدثة.", ephemeral=True)

class TicketConfigView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
    async def interaction_check(self, interaction):
        if has_owner_or_control_role(interaction.user) or interaction.user.guild_permissions.administrator:
            return True
        await interaction.response.send_message("هذه اللوحة للإدارة المخولة فقط.", ephemeral=True)
        return False
    @discord.ui.button(label="تعديل عنوان ووصف اللوحة", style=discord.ButtonStyle.primary, row=0)
    async def edit_panel(self, interaction, button):
        await interaction.response.send_modal(TicketPanelEditModal())
    @discord.ui.button(label="إضافة قسم جديد", style=discord.ButtonStyle.success, row=0)
    async def add_category(self, interaction, button):
        await interaction.response.send_modal(TicketCategoryModal())
    @discord.ui.button(label="تعديل قسم", style=discord.ButtonStyle.primary, row=0)
    async def edit_category(self, interaction, button):
        await interaction.response.send_message("اختر القسم الذي تريد تعديله:", view=TicketCategoryPickerView("edit"), ephemeral=True)
    @discord.ui.button(label="إعداد رتب و كاتجوري القسم", style=discord.ButtonStyle.secondary, row=1)
    async def configure_category(self, interaction, button):
        await interaction.response.send_message("اختر القسم:", view=TicketCategoryPickerView("configure"), ephemeral=True)
    @discord.ui.button(label="حذف قسم", style=discord.ButtonStyle.danger, row=1)
    async def delete_category(self, interaction, button):
        await interaction.response.send_message("اختر القسم الذي تريد حذفه:", view=TicketCategoryPickerView("delete"), ephemeral=True)
    @discord.ui.button(label="اختيار رومات اللوحة واللوقات", style=discord.ButtonStyle.secondary, row=2)
    async def settings(self, interaction, button):
        await interaction.response.send_message("اختر الرومات من القوائم:", view=TicketGlobalSettingsView(), ephemeral=True)
    @discord.ui.button(label="إظهار / إخفاء صورة السيرفر", style=discord.ButtonStyle.secondary, row=2)
    async def icon(self, interaction, button):
        cfg = ticket_cfg(); cfg["show_guild_icon"] = not cfg.get("show_guild_icon", True)
        save_json(TICKETS_CONFIG_FILE, cfg)
        await interaction.response.send_message(f"صورة السيرفر: {'مفعلة' if cfg['show_guild_icon'] else 'مخفية'}.", ephemeral=True)

@bot.command(name="ادارة_تذاكر")
async def ticket_admin_command(ctx):
    if not has_owner_or_control_role(ctx.author) and not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ هذا الأمر مخصص لإدارة السيرفر المخولة.")
    cfg = ticket_cfg()
    rows = []
    for key, item in list(cfg["categories"].items())[:25]:
        roles = [ctx.guild.get_role(int(rid)) for rid in item.get("staff_role_ids", [])]
        role_names = ", ".join(r.mention for r in roles if r) or "لم تحدد"
        cat = ctx.guild.get_channel(int(item.get("category_channel_id", 0) or 0))
        rows.append(f"• **{item.get('name', key)}** — {'🟢 مفعل' if item.get('enabled', True) else '🔴 معطل'}\n  الرتب: {role_names}\n  الكاتجوري: {cat.name if isinstance(cat, discord.CategoryChannel) else 'لم يحدد'}\n  الوصف: {(item.get('description') or 'بدون وصف')[:120]}")
    embed = discord.Embed(title="⚙️ إدارة نظام التذاكر", description="أدر الأقسام من القوائم والأزرار. لا تحتاج إلى كتابة أي ID أو معرّف قسم. نشر اللوحة يتم بالأمر `.بانل_التذاكر`.", color=discord.Color.blurple())
    embed.add_field(name="الأقسام الحالية", value="\n\n".join(rows)[:1024] or "لا توجد أقسام بعد. اضغط إضافة قسم جديد.", inline=False)
    await ctx.send(embed=embed, view=TicketConfigView())

@bot.command(name="بانل_التذاكر")
async def ticket_publish_command(ctx):
    if not has_owner_or_control_role(ctx.author) and not ctx.author.guild_permissions.administrator:
        return await ctx.send("❌ هذا الأمر مخصص لإدارة السيرفر المخولة.")
    cfg = ticket_cfg()
    channel = ctx.guild.get_channel(int(cfg.get("panel_channel_id", 0) or 0))
    if not channel:
        return await ctx.send("حدد روم لوحة التذاكر أولاً من `.ادارة_تذاكر` ثم اختيار رومات اللوحة واللوقات.")
    enabled = [v for v in cfg.get("categories", {}).values() if v.get("enabled", True)]
    if not enabled:
        return await ctx.send("لا توجد أقسام مفعلة. أضف الأقسام وفعلها قبل النشر.")
    embed = discord.Embed(title=cfg.get("panel_title") or "🎫 مركز التذاكر", description=cfg.get("panel_description") or "اختر القسم المناسب من القائمة بالأسفل لفتح تذكرة.", color=discord.Color.blurple())
    if cfg.get("show_guild_icon", True) and ctx.guild.icon:
        embed.set_thumbnail(url=ctx.guild.icon.url)
    try:
        await channel.send(embed=embed, view=TicketPanelView())
    except discord.Forbidden:
        return await ctx.send("لا أملك صلاحية إرسال الرسائل أو تضمين الروابط في روم لوحة التذاكر.")
    except discord.HTTPException as exc:
        return await ctx.send(f"تعذر نشر اللوحة: {exc}")
    await ctx.send(f"✅ تم نشر لوحة التذاكر في {channel.mention}.")

@bot.event
async def on_raw_message_delete(payload):
    channel_id=payload.channel_id; states=ticket_states(); state=states.get(str(channel_id))
    if not state or state.get("closed"): return
    msg=payload.cached_message
    if msg:
        state.setdefault("deleted_messages",[]).append({"time":datetime.utcnow().isoformat(),"author":str(msg.author),"author_id":msg.author.id,"content":msg.content})
        save_ticket_state(states)

@bot.event
async def on_message_edit(before, after):
    if before.guild and str(before.channel.id) in ticket_states() and before.content != after.content:
        states=ticket_states(); state=states.get(str(before.channel.id))
        if state and not state.get("closed"):
            state.setdefault("edited_messages",[]).append({"time":datetime.utcnow().isoformat(),"author":str(before.author),"author_id":before.author.id,"before":before.content,"after":after.content})
            save_ticket_state(states)
    await bot.process_commands(after)

@bot.listen("on_message")
async def ticket_capture_message(message):
    # Listener مستقل حتى لا يتعارض مع on_message الموجود في البوت.
    if message.guild and str(message.channel.id) in ticket_states():
        state=ticket_states().get(str(message.channel.id))
        if state and not state.get("closed"):
            state["last_activity_at"]=time.time(); save_ticket_state(ticket_states())

@bot.listen("on_ready")
async def register_ticket_views():
    bot.add_view(TicketPanelView())
    bot.add_view(TicketControls())
    # إعادة جدولة مؤقتات الخمول بعد إعادة تشغيل البوت.
    for cid, state in ticket_states().items():
        deadline=state.get("idle_close_at")
        if deadline and not state.get("closed") and deadline > time.time():
            async def resume_close(channel_id=int(cid), end=deadline):
                await asyncio.sleep(max(0,end-time.time()))
                latest=ticket_states().get(str(channel_id))
                if latest and not latest.get("closed") and latest.get("idle_close_at")==end:
                    ch=bot.get_channel(channel_id)
                    if ch: await ticket_close(ch, bot.user, "انتهاء مدة الخمول")
            asyncio.create_task(resume_close())


app = Flask(__name__)

@app.route('/')
def home():
    return render_template('index.html')

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def start_website():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()

if __name__ == "__main__":
    if TOKEN:
        start_website()  # يشغل الموقع الفخم في الخلفية
        bot.run(TOKEN)   # يشغل بوت ديسكورد
    else:
        print("❌ خطأ: يرجى وضع متغير DISCORD_TOKEN.")
