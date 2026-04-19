import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import random
import re
import numpy as np
import matplotlib.pyplot as plt
import io
from datetime import datetime
import asyncio
import sys
from flask import Flask, jsonify
from threading import Thread

# ==================== SERVIDOR WEB PARA KEEP ALIVE ====================
app = Flask(__name__)

@app.route('/')
def home():
    return jsonify({
        "status": "online",
        "bot": "activo",
        "message": "El bot de Discord está funcionando correctamente"
    })

@app.route('/health')
def health():
    return "OK", 200

def run_web():
    app.run(host='0.0.0.0', port=8080, debug=False, use_reloader=False)

def keep_alive():
    t = Thread(target=run_web)
    t.daemon = True
    t.start()
    print("✅ Servidor web iniciado en el puerto 8080")

# ==================== CONFIGURACIÓN DEL TOKEN ====================
TOKEN = os.getenv('DISCORD_TOKEN')

if not TOKEN:
    print("❌ ERROR CRÍTICO: No se encontró el token de Discord")
    print("❌ Configura DISCORD_TOKEN en Secrets (🔒)")
    exit(1)

# ==================== CONFIGURACIÓN DEL BOT ====================
intents = discord.Intents.default()
intents.message_content = True
intents.messages = True

bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)

# ==================== SISTEMA ANTI-DUPLICADOS ====================
ultimo_comando = {}
comando_ejecutando = {}

def evitar_duplicados():
    def decorator(func):
        async def wrapper(ctx, *args, **kwargs):
            user_id = str(ctx.author.id)
            command_name = ctx.command.name if ctx.command else "unknown"
            unique_id = f"{user_id}:{command_name}"
            
            now = datetime.now().timestamp()
            
            if comando_ejecutando.get(unique_id, False):
                return
            
            if unique_id in ultimo_comando and now - ultimo_comando[unique_id] < 3:
                return
            
            comando_ejecutando[unique_id] = True
            ultimo_comando[unique_id] = now
            
            try:
                return await func(ctx, *args, **kwargs)
            finally:
                await asyncio.sleep(0.5)
                comando_ejecutando[unique_id] = False
        return wrapper
    return decorator

# ==================== CONFIGURACIÓN ====================
STAT_EMOJIS = {
    "Fuerza": "💪", "Constitucion": "🛡️", "Constitución": "🛡️",
    "Velocidad": "⚡", "Destreza": "🏹", "Combate cuerpo a cuerpo": "⚔️",
    "Habilidades": "🧠", "Uso de energia": "🔋", "Uso de Energía": "🔋",
    "Inteligencia": "🧪", "Sabiduria": "📖", "Sabiduría": "📖",
    "Carisma": "😊", "Percepción": "👁️"
}

PREDEFINED_STATS = [
    "Fuerza", "Constitución", "Velocidad", "Destreza", 
    "Inteligencia", "Sabiduría", "Carisma", "Percepción",
    "Combate cuerpo a cuerpo", "Habilidades", "Uso de energía"
]

PREDEFINED_SKILLS = [
    "Sigilo", "Supervivencia", "Medicina", "Persuasión", 
    "Intimidación", "Atletismo", "Percepción", "Engaño",
    "Arcano", "Historia", "Investigación", "Naturaleza",
    "Religión", "Juego de manos", "Interpretación"
]

PREDEFINED_CLASSES = [
    "Guerrero", "Mago", "Clérigo", "Pícaro", "Arquero", "Paladín",
    "Druida", "Bárbaro", "Bardo", "Monje", "Caballero", "Nigromante"
]

PREDEFINED_ALIGNMENTS = [
    "Legal Bueno", "Neutral Bueno", "Caótico Bueno",
    "Legal Neutral", "Neutral", "Caótico Neutral",
    "Legal Malvado", "Neutral Malvado", "Caótico Malvado"
]

RCT_RANKS = {
    "D": {"valor": 5, "emoji": "🩹"},
    "C": {"valor": 10, "emoji": "🏥"},
    "B": {"valor": 20, "emoji": "💊"},
    "A": {"valor": 35, "emoji": "🌟"},
    "S": {"valor": 50, "emoji": "✨"},
    "SS": {"valor": 75, "emoji": "💫"}
}

SPINS = {
    1: {"name": "🌀 Spin de Acero", "effect": "Aumenta Fuerza temporalmente +5 por 3 turnos"},
    2: {"name": "✨ Spin de Luz", "effect": "Cura 20 PV y elimina efectos negativos"},
    3: {"name": "🔥 Spin de Fuego", "effect": "Inflige 30 de daño a todos los enemigos"},
    4: {"name": "❄️ Spin de Hielo", "effect": "Congela al enemigo por 2 turnos"},
    5: {"name": "⚡ Spin de Rayo", "effect": "Aumenta Velocidad +10 por 5 turnos"},
    6: {"name": "🛡️ Spin de Protección", "effect": "Reduce daño recibido en 50% por 3 turnos"}
}

# ==================== FUNCIONES DE DATOS CORREGIDAS ====================
def load_data():
    if os.path.exists('characters.json'):
        with open('characters.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_data():
    with open('characters.json', 'w', encoding='utf-8') as f:
        json.dump(characters, f, indent=4, ensure_ascii=False)

characters = load_data()

def get_user_data(user_id):
    """Obtiene los datos de un usuario por su ID"""
    uid = str(user_id)
    if uid not in characters:
        characters[uid] = {"active": None, "fichas": {}}
        save_data()
    elif "fichas" not in characters[uid]:
        characters[uid]["fichas"] = {}
        save_data()
    return characters[uid]

def get_active_char_by_user(user_id):
    """Obtiene la ficha activa de un usuario por su ID"""
    uid = str(user_id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    
    if not fichas:
        return None
    
    active_name = user_data.get("active")
    
    if not active_name or active_name not in fichas:
        active_name = list(fichas.keys())[0]
        user_data["active"] = active_name
        save_data()
    
    return fichas[active_name]

def get_active_char(ctx):
    """Obtiene la ficha activa del usuario que ejecuta el comando"""
    return get_active_char_by_user(ctx.author.id)

def save_active(ctx, nombre):
    """Guarda la ficha activa de un usuario"""
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    user_data["active"] = nombre
    save_data()

def get_total_weight(char):
    return sum(item.get("qty", 1) * item.get("weight_per", 0) for item in char.get("items", []))

def dividir_lore(lore_texto, max_chars=1024):
    if len(lore_texto) <= max_chars:
        return [lore_texto]
    
    partes = []
    palabras = lore_texto.split()
    parte_actual = ""
    
    for palabra in palabras:
        if len(parte_actual) + len(palabra) + 1 <= max_chars:
            if parte_actual:
                parte_actual += " " + palabra
            else:
                parte_actual = palabra
        else:
            partes.append(parte_actual)
            parte_actual = palabra
    
    if parte_actual:
        partes.append(parte_actual)
    
    return partes

def roll_complex_dice(expresion):
    try:
        expresion = expresion.replace(" ", "").lower()
        dice_pattern = r'(\d+)d(\d+)'
        dice_groups = re.findall(dice_pattern, expresion)
        
        if not dice_groups:
            return "❌ No se encontraron dados válidos. Usa formato como: `2d20+5d6+3d100+10`"
        
        bonus_pattern = r'([+-]\d+)$'
        bonus_match = re.search(bonus_pattern, expresion)
        bonus = int(bonus_match.group(1)) if bonus_match else 0
        
        all_numbers = re.findall(r'([+-]?\d+)', expresion)
        number_bonus = 0
        for num in all_numbers:
            is_dice_part = False
            for dice in dice_groups:
                if str(abs(int(num))) in dice or num.lstrip('+-') in dice:
                    is_dice_part = True
                    break
            if not is_dice_part and num != '0':
                number_bonus += int(num)
        
        total_bonus = bonus + number_bonus
        
        all_rolls = []
        total_sum = 0
        roll_details = []
        
        for num_dice, dice_sides in dice_groups:
            num = int(num_dice)
            sides = int(dice_sides)
            rolls = [random.randint(1, sides) for _ in range(num)]
            roll_sum = sum(rolls)
            all_rolls.extend(rolls)
            total_sum += roll_sum
            roll_details.append(f"{num}d{sides}: {rolls} = **{roll_sum}**")
        
        total_sum += total_bonus
        
        result_msg = f"🎲 **{expresion}**\n\n"
        result_msg += "\n".join(roll_details)
        if total_bonus != 0:
            result_msg += f"\nBonificador: {'+' if total_bonus > 0 else ''}{total_bonus}"
        result_msg += f"\n\n**Total: {total_sum}**"
        
        if len(all_rolls) <= 30:
            result_msg += f"\n\nDados individuales: {all_rolls}"
        
        return result_msg
        
    except Exception as e:
        return f"❌ Error al procesar la tirada: {str(e)}"

def generate_radar_chart(stats):
    if not stats or len(stats) < 3:
        return None
    try:
        categories = list(stats.keys())
        values = list(stats.values())
        N = len(categories)
        angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
        values += [values[0]]
        angles += [angles[0]]

        fig, ax = plt.subplots(figsize=(9, 9), subplot_kw=dict(polar=True), facecolor='#2f3136')
        ax.plot(angles, values, 'o-', linewidth=2.5, color='#00ff88')
        ax.fill(angles, values, alpha=0.3, color='#00ff88')
        ax.set_thetagrids(np.degrees(angles[:-1]), categories, fontsize=11, color='white')
        ax.set_ylim(0, max(20, max(values) * 1.15))
        ax.set_title('📊 Diagrama de Telaraña - Estadísticas', pad=25, fontsize=15, color='#00ff88', fontweight='bold')
        ax.grid(True, color='#555555', linestyle='--', alpha=0.6)
        ax.set_facecolor('#2f3136')

        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', dpi=160, facecolor='#2f3136')
        buf.seek(0)
        plt.close(fig)
        return buf
    except:
        return None

def create_hp_embed(char, titulo, color, cambio_hp, tipo="daño"):
    health = char.get("health", {"current": 100, "max": 100})
    current_hp = health.get("current", health.get("max", 100))
    max_hp = health.get("max", 100)
    
    hp_percentage = (current_hp / max_hp) * 100 if max_hp > 0 else 0
    
    hp_bar_length = 20
    filled = int(hp_bar_length * hp_percentage / 100)
    empty = hp_bar_length - filled
    
    if hp_percentage >= 70:
        bar_color = "🟩"
    elif hp_percentage >= 40:
        bar_color = "🟨"
    elif hp_percentage >= 15:
        bar_color = "🟧"
    else:
        bar_color = "🟥"
    
    hp_bar = f"{bar_color} `{'█' * filled}{'░' * empty}` {bar_color}"
    
    if current_hp <= 0:
        estado = "💀 **MUERTO** 💀"
    elif hp_percentage <= 25:
        estado = "⚠️ **ESTADO CRÍTICO** ⚠️"
    elif hp_percentage <= 50:
        estado = "⚠️ **HERIDO** ⚠️"
    elif hp_percentage <= 75:
        estado = "📊 **MAGULLADO** 📊"
    else:
        estado = "✅ **SALUDABLE** ✅"
    
    embed = discord.Embed(
        title=titulo,
        description=f"**{char['name']}**",
        color=color
    )
    
    if tipo == "daño":
        embed.add_field(name="💔 Daño recibido", value=f"`-{abs(cambio_hp)} PV`", inline=True)
    elif tipo == "curación":
        embed.add_field(name="💚 Vida recuperada", value=f"`+{cambio_hp} PV`", inline=True)
    
    embed.add_field(name="❤️ Salud actual", value=f"**{current_hp}/{max_hp} PV**", inline=True)
    embed.add_field(name="📊 Porcentaje", value=f"**{hp_percentage:.1f}%**", inline=True)
    embed.add_field(name="📈 Barra de vida", value=hp_bar, inline=False)
    embed.add_field(name="🏥 Estado", value=estado, inline=False)
    
    rct_rank = health.get("rct_rank")
    if rct_rank and rct_rank in RCT_RANKS:
        rct_info = RCT_RANKS[rct_rank]
        embed.set_footer(text=f"Rango RCT: {rct_rank} {rct_info['emoji']} | Cura base: {rct_info['valor']} PV")
    
    return embed

# ==================== FUNCIÓN PARA MOSTRAR FICHA COMPLETA ====================
async def mostrar_ficha_completa(ctx, char, propietario):
    """Función para mostrar la ficha de cualquier usuario"""
    
    health = char.get("health", {"current": 100, "max": 100})
    current_hp = health.get("current", 100)
    max_hp = health.get("max", 100)
    rct_rank = health.get("rct_rank", "Sin RCT")
    cansancio = char.get("cansancio", 0)
    
    hp_percentage = (current_hp / max_hp) * 100 if max_hp > 0 else 0
    hp_bar_length = 20
    filled_hp = int(hp_bar_length * hp_percentage / 100)
    hp_bar = "█" * filled_hp + "░" * (hp_bar_length - filled_hp)
    
    filled_fatigue = int(hp_bar_length * (100 - cansancio) / 100)
    fatigue_bar = "🟢" * filled_fatigue + "🔴" * (hp_bar_length - filled_fatigue)

    embed = discord.Embed(title=f"🛡️ {char['name']} 🛡️", description=f"**Propietario:** {propietario.mention}", color=0x8B0000)
    
    embed.add_field(name="Nivel", value=f"**{char.get('level', 1)}**", inline=True)
    embed.add_field(name="XP", value=f"{char.get('xp', 0)}/{char.get('xp_required', 100)}", inline=True)
    embed.add_field(name="Fama", value=f"⭐ {char.get('fame', 0)}", inline=True)
    
    embed.add_field(name="🎂 Edad", value=char.get("edad", "?") or "?", inline=True)
    embed.add_field(name="📚 Clase", value=char.get("clase", "?") or "?", inline=True)
    embed.add_field(name="⚖️ Alineamiento", value=char.get("alineamiento", "?") or "?", inline=True)
    
    embed.add_field(name=f"❤️ Salud {current_hp}/{max_hp}", value=f"`{hp_bar}` ({hp_percentage:.1f}%)", inline=False)
    embed.add_field(name=f"😴 Cansancio {cansancio}%", value=f"`{fatigue_bar}`", inline=False)
    
    rct_emoji = RCT_RANKS.get(rct_rank, {}).get("emoji", "💊") if rct_rank != "Sin RCT" else "💊"
    embed.add_field(name=f"{rct_emoji} RCT", value=rct_rank, inline=True)

    dice_expression = char.get("dice_expression", "1d20")
    dice_bonus = char.get("dice_bonus", 0)
    extra_bonus = sum(char.get("dice_extra_bonus", {}).values())
    total_bonus = dice_bonus + extra_bonus
    
    dice_display = f"**Expresión:** `{dice_expression}`\n**Bonificadores:** {total_bonus:+d}"
    embed.add_field(name="🎲 Configuración de Dados", value=dice_display, inline=False)

    stats_str = "\n".join([f"{STAT_EMOJIS.get(k, '📊')} **{k}**: {v}" for k, v in char.get("stats", {}).items()]) or "Ninguna"
    embed.add_field(name="📊 Estadísticas", value=stats_str, inline=False)

    skills_str = "\n".join([f"• {k}: **{v}**%" for k, v in char.get("skills", {}).items()]) or "Ninguna"
    embed.add_field(name="🧠 Habilidades", value=skills_str, inline=False)

    poderes_str = "\n".join([f"• {p}" for p in char.get("poderes", [])]) or "Ninguno"
    embed.add_field(name="🔮 Poderes", value=poderes_str, inline=False)

    pensamientos_str = "\n".join([f"• \"{t}\"" for t in char.get("pensamientos", [])]) or "Ninguno"
    embed.add_field(name="💭 Pensamientos", value=pensamientos_str, inline=False)

    items_str = "\n".join([f"• {item.get('name')} ×{item.get('qty')}" for item in char.get("items", [])]) or "Vacío"
    embed.add_field(name="🎒 Inventario", value=items_str, inline=False)

    embed.add_field(name="🏷️ Clan", value=char.get("clan", "Sin clan"), inline=True)

    lore = char.get("lore", "Sin lore")
    lore_resumen = lore[:200] + "..." if len(lore) > 200 else lore
    embed.add_field(name="📜 Lore (Resumen)", value=lore_resumen, inline=False)
    
    pasado = char.get("pasado_oscuro", "Sin pasado oscuro")
    pasado_resumen = pasado[:200] + "..." if len(pasado) > 200 else pasado
    embed.add_field(name="🌑 Pasado Oscuro", value=pasado_resumen, inline=False)

    spins_count = len(char.get("spins_history", []))
    embed.add_field(name="🎲 Spins realizados", value=str(spins_count), inline=True)

    if char.get("image_url"):
        embed.set_image(url=char["image_url"])

    pet = char.get("pet", {"name": "Sin mascota", "image_url": None})
    embed.add_field(name=f"🐾 Mascota: {pet.get('name', 'Sin mascota')}", value="", inline=False)

    if pet.get("image_url"):
        embed.set_thumbnail(url=pet["image_url"])

    await ctx.send(embed=embed)

# ==================== EVENTOS ====================
@bot.event
async def on_ready():
    print(f'✅ Bot listo como {bot.user}')
    try:
        synced = await bot.tree.sync()
        print(f"✅ Se sincronizaron {len(synced)} comandos slash correctamente.")
    except Exception as e:
        print(f"⚠️ Error al sincronizar: {e}")

# ==================== COMANDO FICHA CORREGIDO ====================

@bot.hybrid_command(name="ficha", description="Muestra tu ficha")
@evitar_duplicados()
async def ficha(ctx):
    """Muestra la ficha activa del usuario que ejecuta el comando"""
    
    usuario = ctx.author
    uid = str(usuario.id)
    
    # Obtener datos del usuario
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    
    # Verificar si tiene fichas
    if not fichas:
        await ctx.send(f"❌ {usuario.mention}, no tienes ninguna ficha creada. Usa `/crear_ficha` para crear una.")
        return
    
    # Obtener ficha activa
    active_name = user_data.get("active")
    
    # Si no hay ficha activa, usar la primera
    if not active_name or active_name not in fichas:
        active_name = list(fichas.keys())[0]
        user_data["active"] = active_name
        save_data()
    
    char = fichas[active_name]
    
    # Mostrar la ficha
    await mostrar_ficha_completa(ctx, char, usuario)

# ==================== COMANDO VER_FICHA (para ver ficha de otro usuario) ====================

@bot.hybrid_command(name="ver_ficha", description="Muestra la ficha de otro usuario")
@app_commands.describe(usuario="El usuario que quieres ver")
@evitar_duplicados()
async def ver_ficha(ctx, usuario: discord.User):
    """Muestra la ficha de otro usuario"""
    
    uid = str(usuario.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    
    if not fichas:
        return await ctx.send(f"❌ **{usuario.display_name}** no tiene ninguna ficha creada.")
    
    # Obtener su ficha activa
    active_name = user_data.get("active")
    
    # Si no tiene ficha activa pero tiene fichas, usar la primera
    if not active_name or active_name not in fichas:
        active_name = list(fichas.keys())[0]
    
    char = fichas[active_name]
    
    # Mostrar la ficha
    await mostrar_ficha_completa(ctx, char, usuario)

# ==================== COMANDO DE AYUDA ====================

@bot.hybrid_command(name="ayuda", description="Muestra todos los comandos disponibles")
@evitar_duplicados()
async def ayuda_command(ctx):
    embed = discord.Embed(
        title="🛡️ **MENÚ DE AYUDA - FICHAS RPG** 🛡️",
        description="¡Bienvenido! Aquí tienes todos los comandos disponibles:",
        color=0x8B0000
    )

    embed.add_field(
        name="📋 **GESTIÓN DE FICHAS**",
        value="`/crear_ficha` - Crea una nueva ficha\n"
              "`/ficha` - Muestra tu ficha\n"
              "`/ver_ficha` - Ver ficha de otro usuario\n"
              "`/mis_fichas` - Ver todas tus fichas\n"
              "`/cambiar_ficha` - Cambiar de ficha activa\n"
              "`/set_nombre_ficha` - Cambiar nombre\n"
              "`/set_imagen` - Subir imagen del personaje\n"
              "`/set_apariencia` - Descripción del personaje\n"
              "`/set_clan` - Establecer clan",
        inline=False
    )

    embed.add_field(
        name="📖 **INFORMACIÓN DEL PERSONAJE**",
        value="`/set_edad` - Establecer edad\n"
              "`/set_clase` - Establecer clase\n"
              "`/list_clases` - Ver clases sugeridas\n"
              "`/set_alineamiento` - Establecer alineamiento\n"
              "`/list_alineamientos` - Ver alineamientos\n"
              "`/set_lore` - Establecer lore/historia\n"
              "`/ver_lore` - Ver lore completo\n"
              "`/set_pasado_oscuro` - Establecer pasado oscuro\n"
              "`/ver_pasado` - Ver pasado oscuro",
        inline=False
    )

    embed.add_field(
        name="🎲 **SPINS**",
        value="`/spin` - Realizar un spin aleatorio\n"
              "`/spin_history` - Ver historial de spins",
        inline=False
    )

    embed.add_field(
        name="😴 **CANSANCIO**",
        value="`/set_cansancio` - Establecer nivel (0-100)\n"
              "`/mod_cansancio` - Aumentar o disminuir cansancio",
        inline=False
    )

    embed.add_field(
        name="📊 **ESTADÍSTICAS Y HABILIDADES**",
        value="`/set_stat` - Establecer estadística\n"
              "`/remove_stat` - Eliminar estadística\n"
              "`/set_skill` - Establecer habilidad\n"
              "`/remove_skill` - Eliminar habilidad\n"
              "`/list_stats` - Ver estadísticas sugeridas\n"
              "`/list_skills` - Ver habilidades sugeridas\n"
              "`/diagrama` - Mostrar diagrama de telaraña",
        inline=False
    )

    embed.add_field(
        name="🔮 **PODERES Y PENSAMIENTOS**",
        value="`/add_poder` - Añadir poder (máx 4)\n"
              "`/remove_poder` - Eliminar poder\n"
              "`/add_pensamiento` - Añadir pensamiento (máx 5)\n"
              "`/remove_pensamiento` - Eliminar pensamiento\n"
              "`/clear_pensamientos` - Limpiar pensamientos",
        inline=False
    )

    embed.add_field(
        name="🎲 **DADOS Y BONIFICADORES**",
        value="`/set_dado_complejo` - Configurar expresión del dado\n"
              "`/ver_dado` - Ver configuración actual\n"
              "`/roll` - Tirar dados (ej: 2d20+5)\n"
              "`/roll_char` - Tirar con bonificadores\n"
              "`/add_dice_bonus` - Añadir bonificador\n"
              "`/remove_dice_bonus` - Eliminar bonificador\n"
              "`/list_dice_bonus` - Ver bonificadores",
        inline=False
    )

    embed.add_field(
        name="❤️ **SALUD Y CURACIÓN**",
        value="`/ver_hp` - Ver salud actual\n"
              "`/damage` - Recibir daño\n"
              "`/curar` - Curar con RCT\n"
              "`/dañar_a` - Dañar a otro jugador\n"
              "`/curar_a` - Curar a otro jugador\n"
              "`/rct` - Establecer rango RCT (D/C/B/A/S/SS)\n"
              "`/set_max_hp` - Establecer vida máxima",
        inline=False
    )

    embed.add_field(
        name="📦 **PROGRESO E INVENTARIO**",
        value="`/add_xp` - Añadir experiencia\n"
              "`/remove_xp` - Quitar experiencia\n"
              "`/add_item` - Añadir item al inventario\n"
              "`/remove_item` - Quitar item\n"
              "`/set_fame` - Añadir/quitar fama\n"
              "`/leaderboard` - Top 10 (nivel/fama)",
        inline=False
    )

    embed.add_field(
        name="🐾 **MASCOTA**",
        value="`/set_mascota` - Configurar mascota\n"
              "`/set_nombre_mascota` - Cambiar nombre\n"
              "`/set_imagen_mascota` - Subir imagen",
        inline=False
    )

    embed.set_footer(text=f"📝 Total de comandos: 45+ | Usa /ayuda para ver este menú")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="help", description="Muestra todos los comandos disponibles")
@evitar_duplicados()
async def help_command(ctx):
    await ayuda_command(ctx)

# ==================== COMANDO CREAR_FICHA ====================

@bot.hybrid_command(name="crear_ficha", description="Crea una nueva ficha de personaje")
@app_commands.describe(nombre="Nombre del personaje")
@evitar_duplicados()
async def crear_ficha(ctx, nombre: str):
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    if nombre in user_data["fichas"]:
        return await ctx.send(f"❌ Ya tienes una ficha llamada **{nombre}**.")
    
    user_data["fichas"][nombre] = {
        "name": nombre,
        "level": 1,
        "xp": 0,
        "xp_required": 100,
        "stats": {},
        "skills": {},
        "items": [],
        "fame": 0,
        "quests": [],
        "appearance": "Sin descripción",
        "image_url": None,
        "dice_expression": "1d20",
        "dice_bonus": 0,
        "dice_extra_bonus": {},
        "pet": {"name": "Sin mascota", "image_url": None, "skills": []},
        "clan": "Sin clan",
        "clan_image": None,
        "poderes": [],
        "pensamientos": [],
        "health": {"current": 100, "max": 100, "rct_rank": None},
        "edad": None,
        "clase": None,
        "alineamiento": None,
        "lore": None,
        "pasado_oscuro": None,
        "spins_history": [],
        "cansancio": 0
    }
    user_data["active"] = nombre
    save_data()
    await ctx.send(f"✅ ¡Ficha **{nombre}** creada y activada!")

# ==================== COMANDOS DE INFORMACIÓN ====================

@bot.hybrid_command(name="set_edad", description="Establece la edad del personaje")
@app_commands.describe(edad="Edad del personaje (número)")
@evitar_duplicados()
async def set_edad(ctx, edad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if edad < 0 or edad > 1000:
        return await ctx.send("❌ Edad inválida.")
    char["edad"] = edad
    save_data()
    await ctx.send(f"✅ **{char['name']}** ahora tiene **{edad}** años.")

@bot.hybrid_command(name="set_clase", description="Establece la clase del personaje")
@app_commands.describe(clase="Clase del personaje")
@evitar_duplicados()
async def set_clase(ctx, clase: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["clase"] = clase.capitalize()
    save_data()
    await ctx.send(f"✅ **{char['name']}** ahora es de la clase **{clase.capitalize()}**")

@bot.hybrid_command(name="list_clases", description="Muestra las clases sugeridas")
@evitar_duplicados()
async def list_clases(ctx):
    embed = discord.Embed(title="📚 Clases Sugeridas", color=0x00ff88)
    clases_lista = "\n".join([f"• **{c}**" for c in PREDEFINED_CLASSES])
    embed.add_field(name="Clases Disponibles", value=clases_lista, inline=False)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="set_alineamiento", description="Establece el alineamiento")
@app_commands.describe(alineamiento="Alineamiento del personaje")
@evitar_duplicados()
async def set_alineamiento(ctx, alineamiento: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["alineamiento"] = alineamiento.capitalize()
    save_data()
    await ctx.send(f"✅ **{char['name']}** ahora tiene alineamiento **{alineamiento.capitalize()}**")

@bot.hybrid_command(name="list_alineamientos", description="Muestra alineamientos sugeridos")
@evitar_duplicados()
async def list_alineamientos(ctx):
    embed = discord.Embed(title="⚖️ Alineamientos Sugeridos", color=0x00ff88)
    alineamientos_lista = "\n".join([f"• **{a}**" for a in PREDEFINED_ALIGNMENTS])
    embed.add_field(name="Alineamientos Disponibles", value=alineamientos_lista, inline=False)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="set_lore", description="Establece el lore/historia")
@app_commands.describe(lore="Historia del personaje")
@evitar_duplicados()
async def set_lore(ctx, *, lore: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["lore"] = lore
    save_data()
    await ctx.send(f"✅ Lore de **{char['name']}** guardado.")

@bot.hybrid_command(name="ver_lore", description="Muestra el lore del personaje")
@evitar_duplicados()
async def ver_lore(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    lore = char.get("lore", "No hay lore establecido.")
    if len(lore) > 2000:
        partes = [lore[i:i+1990] for i in range(0, len(lore), 1990)]
        for i, parte in enumerate(partes, 1):
            embed = discord.Embed(title=f"📜 Lore de {char['name']} - Parte {i}", description=parte, color=0x8B0000)
            await ctx.send(embed=embed)
    else:
        embed = discord.Embed(title=f"📜 Lore de {char['name']}", description=lore, color=0x8B0000)
        await ctx.send(embed=embed)

@bot.hybrid_command(name="set_pasado_oscuro", description="Establece el pasado oscuro")
@app_commands.describe(pasado="Descripción del pasado oscuro")
@evitar_duplicados()
async def set_pasado_oscuro(ctx, *, pasado: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["pasado_oscuro"] = pasado
    save_data()
    await ctx.send(f"✅ Pasado oscuro guardado.")

@bot.hybrid_command(name="ver_pasado", description="Muestra el pasado oscuro")
@evitar_duplicados()
async def ver_pasado(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    pasado = char.get("pasado_oscuro", "No hay pasado oscuro.")
    embed = discord.Embed(title=f"🌑 Pasado Oscuro de {char['name']}", description=pasado, color=0x000000)
    await ctx.send(embed=embed)

# ==================== COMANDOS DE SPINS ====================

@bot.hybrid_command(name="spin", description="Realiza un spin aleatorio")
@evitar_duplicados()
async def spin(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    num_spin = random.randint(1, 6)
    spin_info = SPINS[num_spin]
    
    spins_history = char.get("spins_history", [])
    spins_history.append({
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "spin": num_spin,
        "nombre": spin_info["name"],
        "efecto": spin_info["effect"]
    })
    char["spins_history"] = spins_history[-10:]
    save_data()
    
    embed = discord.Embed(
        title=f"🎲 ¡{char['name']} ha realizado un Spin! 🎲",
        description=f"**{spin_info['name']}**",
        color=0xFFD700
    )
    embed.add_field(name="✨ Efecto", value=spin_info["effect"], inline=False)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="spin_history", description="Muestra el historial de spins")
@evitar_duplicados()
async def spin_history(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    spins_history = char.get("spins_history", [])
    if not spins_history:
        return await ctx.send("📋 No has realizado ningún spin aún.")
    
    embed = discord.Embed(
        title=f"🎲 Historial de Spins de {char['name']}",
        description=f"Total: **{len(spins_history)}**",
        color=0xFFD700
    )
    
    for i, spin_data in enumerate(reversed(spins_history[-5:]), 1):
        embed.add_field(
            name=f"Spin #{len(spins_history) - i + 1} - {spin_data['fecha']}",
            value=f"**{spin_data['nombre']}**\n{spin_data['efecto']}",
            inline=False
        )
    await ctx.send(embed=embed)

# ==================== COMANDOS DE CANSANCIO ====================

@bot.hybrid_command(name="set_cansancio", description="Establece el nivel de cansancio (0-100)")
@app_commands.describe(nivel="Nivel de cansancio (0-100)")
@evitar_duplicados()
async def set_cansancio(ctx, nivel: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if nivel < 0 or nivel > 100:
        return await ctx.send("❌ Nivel inválido.")
    char["cansancio"] = nivel
    save_data()
    
    if nivel == 0:
        estado = "💪 **Descansado**"
    elif nivel <= 20:
        estado = "😊 **Ligero cansancio**"
    elif nivel <= 40:
        estado = "😐 **Moderadamente cansado**"
    elif nivel <= 60:
        estado = "😫 **Cansado**"
    elif nivel <= 80:
        estado = "😩 **Muy cansado**"
    else:
        estado = "💀 **Agotado**"
    
    bar_length = 20
    filled = int(bar_length * (100 - nivel) / 100)
    bar = "🟢" * filled + "🔴" * (bar_length - filled)
    
    embed = discord.Embed(title="😴 Nivel de Cansancio", description=f"**{char['name']}**", color=0x8B0000 if nivel > 70 else 0xFFA500 if nivel > 40 else 0x00ff88)
    embed.add_field(name="📊 Nivel", value=f"**{nivel}%**", inline=True)
    embed.add_field(name="📈 Barra", value=bar, inline=False)
    embed.add_field(name="🏥 Estado", value=estado, inline=False)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="mod_cansancio", description="Modifica el nivel de cansancio (+ o -)")
@app_commands.describe(cantidad="Cantidad a modificar")
@evitar_duplicados()
async def mod_cansancio(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    cansancio_actual = char.get("cansancio", 0)
    nuevo_cansancio = max(0, min(100, cansancio_actual + cantidad))
    char["cansancio"] = nuevo_cansancio
    save_data()
    
    cambio_texto = f"+{cantidad}" if cantidad > 0 else f"{cantidad}"
    bar_length = 20
    filled = int(bar_length * (100 - nuevo_cansancio) / 100)
    bar = "🟢" * filled + "🔴" * (bar_length - filled)
    
    await ctx.send(f"😴 **{char['name']}**: {cambio_texto}% → **{nuevo_cansancio}%**\n`{bar}`")

# ==================== COMANDOS BÁSICOS ====================

@bot.hybrid_command(name="mis_fichas", description="Muestra todas tus fichas")
@evitar_duplicados()
async def mis_fichas(ctx):
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    active_name = user_data.get("active")
    
    if not fichas:
        return await ctx.send("❌ No tienes fichas.")
    
    embed = discord.Embed(title=f"📋 Fichas de {ctx.author.display_name}", color=0x00ff88)
    for nombre, char in fichas.items():
        estado = "✅ ACTIVA" if nombre == active_name else "⚪ Inactiva"
        embed.add_field(name=f"📄 **{nombre}**", value=f"{estado}\nNivel: {char.get('level',1)}", inline=False)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="cambiar_ficha", description="Cambia de ficha activa")
@app_commands.describe(nombre="Nombre de la ficha")
@evitar_duplicados()
async def cambiar_ficha(ctx, nombre: str):
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    if nombre not in user_data.get("fichas", {}):
        return await ctx.send(f"❌ No existe la ficha **{nombre}**.")
    user_data["active"] = nombre
    save_data()
    await ctx.send(f"✅ Ficha cambiada a: **{nombre}**")

@bot.hybrid_command(name="set_nombre_ficha", description="Cambia el nombre")
@app_commands.describe(nuevo_nombre="Nuevo nombre")
@evitar_duplicados()
async def set_nombre_ficha(ctx, nuevo_nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    viejo_nombre = char["name"]
    char["name"] = nuevo_nombre
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    user_data["active"] = nuevo_nombre
    user_data["fichas"][nuevo_nombre] = user_data["fichas"].pop(viejo_nombre)
    save_data()
    await ctx.send(f"✅ Nombre cambiado a **{nuevo_nombre}**")

@bot.hybrid_command(name="set_imagen", description="Sube imagen del personaje")
@evitar_duplicados()
async def set_imagen(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if not ctx.message.attachments:
        return await ctx.send("❌ Adjunta una imagen.")
    char["image_url"] = ctx.message.attachments[0].url
    save_data()
    await ctx.send("✅ Imagen guardada.")

@bot.hybrid_command(name="set_clan", description="Establece el clan")
@app_commands.describe(nombre="Nombre del clan")
@evitar_duplicados()
async def set_clan(ctx, *, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["clan"] = nombre
    save_data()
    await ctx.send(f"🏷️ Clan: **{nombre}**")

@bot.hybrid_command(name="set_apariencia", description="Establece la apariencia")
@app_commands.describe(descripcion="Descripción")
@evitar_duplicados()
async def set_apariencia(ctx, *, descripcion: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["appearance"] = descripcion
    save_data()
    await ctx.send("✅ Apariencia actualizada.")

# ==================== COMANDOS DE ESTADÍSTICAS ====================

@bot.hybrid_command(name="set_stat", description="Establece estadística")
@app_commands.describe(stat="Nombre", valor="Valor")
@evitar_duplicados()
async def set_stat(ctx, stat: str, valor: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["stats"][stat.capitalize()] = valor
    save_data()
    await ctx.send(f"✅ **{stat.capitalize()}** = {valor}")

@bot.hybrid_command(name="remove_stat", description="Elimina estadística")
@app_commands.describe(stat="Nombre")
@evitar_duplicados()
async def remove_stat(ctx, stat: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if stat.capitalize() in char.get("stats", {}):
        del char["stats"][stat.capitalize()]
        save_data()
        await ctx.send(f"✅ **{stat.capitalize()}** eliminada.")

@bot.hybrid_command(name="list_stats", description="Muestra estadísticas sugeridas")
@evitar_duplicados()
async def list_stats(ctx):
    embed = discord.Embed(title="📊 Estadísticas Sugeridas", color=0x00ff88)
    stats_list = "\n".join([f"{STAT_EMOJIS.get(s, '📊')} **{s}**" for s in PREDEFINED_STATS])
    embed.add_field(name="Disponibles", value=stats_list, inline=False)
    await ctx.send(embed=embed)

@bot.hybrid_command(name="set_skill", description="Establece habilidad")
@app_commands.describe(habilidad="Nombre", valor="Valor (1-100)")
@evitar_duplicados()
async def set_skill(ctx, habilidad: str, valor: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["skills"][habilidad.capitalize()] = valor
    save_data()
    await ctx.send(f"✅ **{habilidad.capitalize()}** = {valor}%")

@bot.hybrid_command(name="remove_skill", description="Elimina habilidad")
@app_commands.describe(habilidad="Nombre")
@evitar_duplicados()
async def remove_skill(ctx, habilidad: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if habilidad.capitalize() in char.get("skills", {}):
        del char["skills"][habilidad.capitalize()]
        save_data()
        await ctx.send(f"✅ **{habilidad.capitalize()}** eliminada.")

@bot.hybrid_command(name="list_skills", description="Muestra habilidades sugeridas")
@evitar_duplicados()
async def list_skills(ctx):
    embed = discord.Embed(title="🧠 Habilidades Sugeridas", color=0x00ff88)
    skills_list = "\n".join([f"• **{s}**" for s in PREDEFINED_SKILLS])
    embed.add_field(name="Disponibles", value=skills_list, inline=False)
    await ctx.send(embed=embed)

# ==================== COMANDOS DE PODERES ====================

@bot.hybrid_command(name="add_poder", description="Añade poder (máx 4)")
@app_commands.describe(poder="Nombre")
@evitar_duplicados()
async def add_poder(ctx, poder: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if len(char.get("poderes", [])) >= 4:
        return await ctx.send("❌ Máximo 4 poderes.")
    char.setdefault("poderes", []).append(poder)
    save_data()
    await ctx.send(f"🔮 Poder: **{poder}**")

@bot.hybrid_command(name="remove_poder", description="Elimina poder")
@app_commands.describe(poder="Nombre")
@evitar_duplicados()
async def remove_poder(ctx, *, poder: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if poder in char.get("poderes", []):
        char["poderes"].remove(poder)
        save_data()
        await ctx.send(f"✅ Poder **{poder}** eliminado.")

@bot.hybrid_command(name="add_pensamiento", description="Añade pensamiento (máx 5)")
@app_commands.describe(pensamiento="Texto")
@evitar_duplicados()
async def add_pensamiento(ctx, *, pensamiento: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if len(char.get("pensamientos", [])) >= 5:
        return await ctx.send("❌ Máximo 5 pensamientos.")
    char.setdefault("pensamientos", []).append(pensamiento)
    save_data()
    await ctx.send(f"💭 Pensamiento añadido.")

@bot.hybrid_command(name="remove_pensamiento", description="Elimina pensamiento")
@app_commands.describe(pensamiento="Texto")
@evitar_duplicados()
async def remove_pensamiento(ctx, *, pensamiento: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if pensamiento in char.get("pensamientos", []):
        char["pensamientos"].remove(pensamiento)
        save_data()
        await ctx.send(f"✅ Pensamiento eliminado.")

@bot.hybrid_command(name="clear_pensamientos", description="Limpia pensamientos")
@evitar_duplicados()
async def clear_pensamientos(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["pensamientos"] = []
    save_data()
    await ctx.send("✅ Pensamientos eliminados.")

# ==================== COMANDOS DE SALUD ====================

@bot.hybrid_command(name="ver_hp", description="Ver salud")
@evitar_duplicados()
async def ver_hp(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    embed = create_hp_embed(char, "📊 Estado de Salud", 0x00ff88, 0, "info")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="damage", description="Recibir daño")
@app_commands.describe(cantidad="Cantidad")
@evitar_duplicados()
async def damage(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if cantidad <= 0:
        return await ctx.send("❌ Daño positivo.")
    health = char.setdefault("health", {"current": 100, "max": 100})
    current_hp = health.get("current", 100)
    new_hp = max(current_hp - cantidad, 0)
    daño_real = current_hp - new_hp
    health["current"] = new_hp
    save_data()
    titulo = "💀 MUERTE" if new_hp == 0 else "⚔️ DAÑO"
    color = 0x000000 if new_hp == 0 else 0xFF0000
    embed = create_hp_embed(char, titulo, color, daño_real, "daño")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="curar", description="Curar con RCT")
@evitar_duplicados()
async def curar(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    health = char.setdefault("health", {"current": 100, "max": 100})
    rct_rank = health.get("rct_rank")
    if not rct_rank or rct_rank not in RCT_RANKS:
        return await ctx.send("❌ No tienes rango RCT.")
    cura_base = RCT_RANKS[rct_rank]["valor"]
    nivel = char.get("level", 1)
    cura_total = cura_base + (nivel // 5)
    current_hp = health.get("current", 100)
    max_hp = health.get("max", 100)
    new_hp = min(current_hp + cura_total, max_hp)
    curado = new_hp - current_hp
    health["current"] = new_hp
    save_data()
    embed = create_hp_embed(char, f"💚 CURACIÓN", 0x00ff88, curado, "curación")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="rct", description="Establecer rango RCT")
@app_commands.describe(rango="D, C, B, A, S, SS")
@evitar_duplicados()
async def set_rct(ctx, rango: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    rango = rango.upper()
    if rango not in RCT_RANKS:
        return await ctx.send("❌ Rango inválido.")
    char.setdefault("health", {})["rct_rank"] = rango
    save_data()
    await ctx.send(f"✅ RCT {rango} establecido.")

@bot.hybrid_command(name="set_max_hp", description="Establecer vida máxima")
@app_commands.describe(cantidad="PV máximos")
@evitar_duplicados()
async def set_max_hp(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if cantidad <= 0:
        return await ctx.send("❌ PV positivos.")
    char.setdefault("health", {})["max"] = cantidad
    if "current" not in char["health"] or char["health"]["current"] > cantidad:
        char["health"]["current"] = cantidad
    save_data()
    await ctx.send(f"❤️ PV máximos: **{cantidad}**")

# ==================== COMANDOS DE MASCOTA ====================

@bot.hybrid_command(name="set_mascota", description="Configurar mascota")
@app_commands.describe(nombre="Nombre", habilidades="Habilidades (opcional)")
@evitar_duplicados()
async def set_mascota(ctx, nombre: str, habilidades: str = None):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    pet = char.setdefault("pet", {})
    pet["name"] = nombre
    if habilidades:
        pet["skills"] = [h.strip() for h in habilidades.split(",")]
    if ctx.message.attachments:
        pet["image_url"] = ctx.message.attachments[0].url
    save_data()
    await ctx.send(f"✅ Mascota **{nombre}** configurada.")

@bot.hybrid_command(name="set_nombre_mascota", description="Cambiar nombre mascota")
@app_commands.describe(nombre="Nuevo nombre")
@evitar_duplicados()
async def set_nombre_mascota(ctx, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char.setdefault("pet", {})["name"] = nombre
    save_data()
    await ctx.send(f"🐾 Mascota: **{nombre}**")

@bot.hybrid_command(name="set_imagen_mascota", description="Subir imagen mascota")
@evitar_duplicados()
async def set_imagen_mascota(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if not ctx.message.attachments:
        return await ctx.send("❌ Adjunta una imagen.")
    char.setdefault("pet", {})["image_url"] = ctx.message.attachments[0].url
    save_data()
    await ctx.send("✅ Imagen de mascota guardada.")

# ==================== COMANDOS DE PROGRESO ====================

@bot.hybrid_command(name="add_xp", description="Añadir experiencia")
@app_commands.describe(cantidad="Cantidad")
@evitar_duplicados()
async def add_xp(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["xp"] = char.get("xp", 0) + cantidad
    leveled_up = False
    while char["xp"] >= char.get("xp_required", 100):
        char["xp"] -= char["xp_required"]
        char["level"] = char.get("level", 1) + 1
        char["xp_required"] = char["level"] * 100
        leveled_up = True
    save_data()
    if leveled_up:
        await ctx.send(f"🎉 ¡**{char['name']}** subió al nivel **{char['level']}**!")
    else:
        await ctx.send(f"✅ +{cantidad} XP | {char['xp']}/{char['xp_required']}")

@bot.hybrid_command(name="add_item", description="Añadir item")
@app_commands.describe(nombre="Nombre", cantidad="Cantidad")
@evitar_duplicados()
async def add_item(ctx, nombre: str, cantidad: int = 1):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    items = char.setdefault("items", [])
    for item in items:
        if item["name"].lower() == nombre.lower():
            item["qty"] += cantidad
            save_data()
            return await ctx.send(f"✅ +{cantidad} **{nombre}**.")
    items.append({"name": nombre, "qty": cantidad, "weight_per": 0})
    save_data()
    await ctx.send(f"✅ **{nombre}** ×{cantidad} añadido.")

@bot.hybrid_command(name="remove_item", description="Eliminar item")
@app_commands.describe(nombre="Nombre")
@evitar_duplicados()
async def remove_item(ctx, *, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    items = char.setdefault("items", [])
    for i, item in enumerate(items):
        if item["name"].lower() == nombre.lower():
            del items[i]
            save_data()
            return await ctx.send(f"✅ **{nombre}** eliminado.")
    await ctx.send(f"❌ No se encontró **{nombre}**.")

@bot.hybrid_command(name="set_fame", description="Añadir/quitar fama")
@app_commands.describe(cantidad="Cantidad")
@evitar_duplicados()
async def set_fame(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["fame"] = max(0, char.get("fame", 0) + cantidad)
    save_data()
    await ctx.send(f"⭐ Fama: **{char['fame']}**")

# ==================== COMANDOS DE DADOS ====================

@bot.hybrid_command(name="set_dado_complejo", description="Configurar dado")
@app_commands.describe(expresion="Ej: 2d20+5d6+10")
@evitar_duplicados()
async def set_dado_complejo(ctx, expresion: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if not re.search(r'\d+d\d+', expresion):
        return await ctx.send("❌ Formato inválido.")
    char["dice_expression"] = expresion
    save_data()
    await ctx.send(f"✅ Dado: **{expresion}**")

@bot.hybrid_command(name="roll", description="Tirar dados")
@app_commands.describe(expresion="Ej: 2d20+5")
@evitar_duplicados()
async def roll(ctx, expresion: str):
    resultado = roll_complex_dice(expresion)
    await ctx.send(resultado)

@bot.hybrid_command(name="roll_char", description="Tirar dado del personaje")
@evitar_duplicados()
async def roll_char(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    dice_exp = char.get("dice_expression", "1d20")
    dice_bonus = char.get("dice_bonus", 0)
    extra = sum(char.get("dice_extra_bonus", {}).values())
    total_bonus = dice_bonus + extra
    if total_bonus >= 0:
        expresion = f"{dice_exp}+{total_bonus}"
    else:
        expresion = f"{dice_exp}{total_bonus}"
    resultado = roll_complex_dice(expresion)
    await ctx.send(resultado)

@bot.hybrid_command(name="add_dice_bonus", description="Añadir bonificador")
@app_commands.describe(nombre="Nombre", valor="Valor")
@evitar_duplicados()
async def add_dice_bonus(ctx, nombre: str, valor: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char.setdefault("dice_extra_bonus", {})[nombre] = valor
    save_data()
    await ctx.send(f"✅ Bonificador: **{nombre}** {valor:+d}")

@bot.hybrid_command(name="remove_dice_bonus", description="Eliminar bonificador")
@app_commands.describe(nombre="Nombre")
@evitar_duplicados()
async def remove_dice_bonus(ctx, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if nombre in char.get("dice_extra_bonus", {}):
        del char["dice_extra_bonus"][nombre]
        save_data()
        await ctx.send(f"✅ Bonificador **{nombre}** eliminado.")

@bot.hybrid_command(name="list_dice_bonus", description="Ver bonificadores")
@evitar_duplicados()
async def list_dice_bonus(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    bonuses = char.get("dice_extra_bonus", {})
    if not bonuses:
        return await ctx.send("📋 Sin bonificadores.")
    lista = "\n".join([f"• **{k}**: {v:+d}" for k, v in bonuses.items()])
    await ctx.send(f"🎲 **Bonificadores:**\n{lista}")

@bot.hybrid_command(name="diagrama", description="Diagrama de telaraña")
@evitar_duplicados()
async def diagrama(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    stats = char.get("stats", {})
    if len(stats) < 3:
        return await ctx.send("❌ Necesitas 3+ estadísticas.")
    buf = generate_radar_chart(stats)
    if buf:
        await ctx.send(file=discord.File(buf, "diagrama.png"))
    else:
        await ctx.send("❌ Error.")

# ==================== COMANDOS DAÑAR/CURAR A OTROS ====================

@bot.hybrid_command(name="dañar_a", description="Inflige daño a otro jugador")
@app_commands.describe(usuario="Usuario a dañar", cantidad="Cantidad de daño")
@evitar_duplicados()
async def dañar_a(ctx, usuario: discord.User, cantidad: int):
    if cantidad <= 0:
        return await ctx.send("❌ El daño debe ser positivo.")
    
    uid = str(usuario.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    
    if not fichas:
        return await ctx.send(f"❌ **{usuario.display_name}** no tiene fichas.")
    
    active_name = user_data.get("active")
    if not active_name or active_name not in fichas:
        active_name = list(fichas.keys())[0]
    
    char = fichas[active_name]
    health = char.setdefault("health", {"current": 100, "max": 100})
    current_hp = health.get("current", 100)
    new_hp = max(current_hp - cantidad, 0)
    daño_real = current_hp - new_hp
    health["current"] = new_hp
    save_data()
    
    await ctx.send(f"⚔️ **{ctx.author.display_name}** inflige **{daño_real}** de daño a **{usuario.display_name}**!\n❤️ {char['name']} ahora tiene **{new_hp}/{health.get('max',100)}** PV")

@bot.hybrid_command(name="curar_a", description="Cura a otro jugador")
@app_commands.describe(usuario="Usuario a curar")
@evitar_duplicados()
async def curar_a(ctx, usuario: discord.User):
    uid = str(usuario.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    
    if not fichas:
        return await ctx.send(f"❌ **{usuario.display_name}** no tiene fichas.")
    
    active_name = user_data.get("active")
    if not active_name or active_name not in fichas:
        active_name = list(fichas.keys())[0]
    
    char = fichas[active_name]
    health = char.setdefault("health", {"current": 100, "max": 100})
    rct_rank = health.get("rct_rank")
    
    if not rct_rank or rct_rank not in RCT_RANKS:
        return await ctx.send(f"❌ **{usuario.display_name}** no tiene rango RCT.")
    
    cura_base = RCT_RANKS[rct_rank]["valor"]
    nivel = char.get("level", 1)
    cura_total = cura_base + (nivel // 5)
    
    current_hp = health.get("current", 100)
    max_hp = health.get("max", 100)
    new_hp = min(current_hp + cura_total, max_hp)
    curado = new_hp - current_hp
    health["current"] = new_hp
    save_data()
    
    await ctx.send(f"💚 **{ctx.author.display_name}** ha curado a **{usuario.display_name}** por **{curado}** PV!\n❤️ {char['name']} ahora tiene **{new_hp}/{max_hp}** PV")

# ==================== COMANDO LEADERBOARD ====================

@bot.hybrid_command(name="leaderboard", description="Top 10")
@app_commands.describe(tipo="nivel o fama")
@evitar_duplicados()
async def leaderboard(ctx, tipo: str = "nivel"):
    tipo = tipo.lower()
    if tipo not in ["nivel", "fama"]:
        return await ctx.send("❌ Usa: nivel o fama")
    lista = []
    for uid, data in characters.items():
        for nombre, char in data.get("fichas", {}).items():
            score = char.get("level", 1) if tipo == "nivel" else char.get("fame", 0)
            member = ctx.guild.get_member(int(uid)) if ctx.guild else None
            lista.append({"nombre": nombre, "dueño": member.mention if member else "?", "score": score})
    lista.sort(key=lambda x: x["score"], reverse=True)
    top = lista[:10]
    if not top:
        return await ctx.send("❌ Sin datos.")
    embed = discord.Embed(title=f"🏆 Leaderboard - {tipo}", color=0xFFD700)
    for i, e in enumerate(top, 1):
        emoji = "👑" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
        embed.add_field(name=f"{emoji} {e['nombre']}", value=f"Dueño: {e['dueño']}\n{e['score']}", inline=False)
    await ctx.send(embed=embed)

# ==================== INICIO DEL BOT ====================
if __name__ == "__main__":
    print("🚀 Iniciando bot...")
    keep_alive()
    print(f"🔍 Token: {'✅' if TOKEN else '❌'}")
    try:
        bot.run(TOKEN)
    except discord.LoginFailure:
        print("❌ Token inválido")
    except Exception as e:
        print(f"❌ Error: {e}")