from flask import Flask, render_template, request, redirect, url_for, session, flash, Response
import sqlite3
import os
import io
import csv
import re
import time
import logging
import secrets
import requests
from urllib.parse import quote
import cloudinary
import cloudinary.uploader
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("inkflow")

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('FLASK_ENV') == 'production'
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 MB máx por subida
DB_PATH = os.environ.get('DATABASE_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'inkflow.db'))


@app.after_request
def agregar_headers_seguridad(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    return response

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# --- CONFIGURACIÓN DE CLOUDINARY ---
cloudinary.config(
  cloud_name = os.environ.get('CLOUDINARY_CLOUD_NAME'),
  api_key = os.environ.get('CLOUDINARY_API_KEY'),
  api_secret = os.environ.get('CLOUDINARY_API_SECRET'),
  secure = True
)

# --- ALERTAS POR TELEGRAM ---
def enviar_alerta_telegram(mensaje):
    token = (os.environ.get('TELEGRAM_TOKEN') or '').strip()
    chat_id = (os.environ.get('TELEGRAM_CHAT_ID') or '').strip()
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": mensaje},
            timeout=5
        )
    except Exception:
        pass

# --- 1. INICIALIZACIÓN DE LA BASE DE DATOS ---
def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # Tabla de Reservas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            email TEXT NOT NULL,
            idea TEXT NOT NULL,
            fecha TEXT NOT NULL,
            hora TEXT NOT NULL,
            precio REAL DEFAULT 0,
            deposito REAL DEFAULT 0,
            pagado BOOLEAN DEFAULT 0,
            estado TEXT DEFAULT 'pendiente',
            telefono TEXT DEFAULT ''
        )
    ''')
    cursor.execute("PRAGMA table_info(reservas)")
    columnas_reservas = [col[1] for col in cursor.fetchall()]
    if 'telefono' not in columnas_reservas:
        cursor.execute("ALTER TABLE reservas ADD COLUMN telefono TEXT DEFAULT ''")
    
    # Tabla de Flashes (Galería)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS flashes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            imagen TEXT NOT NULL
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS resenas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            comentario TEXT NOT NULL,
            estrellas INTEGER NOT NULL
        )
    ''')

        # Tabla de Configuración (Para la marca del tatuador)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS configuracion (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_artista TEXT DEFAULT 'Cristian Rojas',
            biografia TEXT DEFAULT 'Tatuador independiente construyendo arte con disciplina.',
            instagram TEXT DEFAULT 'cristian_rojas328',
            whatsapp TEXT DEFAULT '573219341966',
            titulo_principal TEXT DEFAULT 'Del primer trazo a tu primer cliente.',
            link_pago TEXT DEFAULT '',
            nequi TEXT DEFAULT '',
            daviplata TEXT DEFAULT '',
            titular_pago TEXT DEFAULT ''
        )
    ''')
    cursor.execute("PRAGMA table_info(configuracion)")
    columnas = [col[1] for col in cursor.fetchall()]
    if 'link_pago' not in columnas:
        cursor.execute("ALTER TABLE configuracion ADD COLUMN link_pago TEXT DEFAULT ''")
    if 'nequi' not in columnas:
        cursor.execute("ALTER TABLE configuracion ADD COLUMN nequi TEXT DEFAULT ''")
    if 'daviplata' not in columnas:
        cursor.execute("ALTER TABLE configuracion ADD COLUMN daviplata TEXT DEFAULT ''")
    if 'titular_pago' not in columnas:
        cursor.execute("ALTER TABLE configuracion ADD COLUMN titular_pago TEXT DEFAULT ''")
        
    cursor.execute("SELECT COUNT(*) FROM configuracion")
    if cursor.fetchone()[0] == 0:
        cursor.execute('''
            INSERT INTO configuracion (nombre_artista, biografia, instagram, whatsapp, titulo_principal)
            VALUES ('Cristian Rojas', 'Tatuador independiente construyendo arte con disciplina.', 'cristian_rojas328', '573219341966', 'Del primer trazo a tu primer cliente.')
        ''')
        
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS suscriptores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# --- HELPERS DE WHATSAPP Y PAGOS ---
def limpiar_telefono_wa(telefono):
    digitos = re.sub(r'\D', '', telefono or '')
    if not digitos:
        return ''
    if len(digitos) == 10 and digitos.startswith('3'):
        return '57' + digitos
    return digitos

@app.context_processor
def utility_processor():
    def tiene_metodo_pago(config):
        if not config:
            return False
        link = (config[6] or '').strip() if len(config) > 6 else ''
        nequi = (config[7] or '').strip() if len(config) > 7 else ''
        daviplata = (config[8] or '').strip() if len(config) > 8 else ''
        return bool(link or nequi or daviplata)

    def mensaje_cobro_wa(reserva, config):
        nombre = (reserva[1] or '').strip()
        artista = (config[1] or '').strip()
        fecha = reserva[4] or ''
        hora = reserva[5] or ''
        deposito = float(reserva[7] or 0)
        link_pago = (config[6] or '').strip() if len(config) > 6 else ''
        nequi = (config[7] or '').strip() if len(config) > 7 else ''
        daviplata = (config[8] or '').strip() if len(config) > 8 else ''
        titular = (config[9] or '').strip() if len(config) > 9 else ''

        partes = [
            f"Hola {nombre}, soy {artista}.",
            f"Para confirmar tu cita del {fecha} a las {hora}, por favor abona el depósito de ${deposito:,.0f} COP:"
        ]
        if nequi:
            titular_txt = f" (Titular: {titular})" if titular else ""
            partes.append(f"• Nequi: {nequi}{titular_txt}")
        if daviplata:
            partes.append(f"• Daviplata / Llave: {daviplata}")
        if link_pago:
            partes.append(f"• Link de pago (Tarjeta/PSE): {link_pago}")
        partes.append("Cuando realices el pago, envíame el comprobante por aquí para confirmar tu cupo. 🖤")
        return "\n".join(partes)

    def link_whatsapp_pago(reserva, config):
        tel = limpiar_telefono_wa(reserva[10] if len(reserva) > 10 else '')
        texto = quote(mensaje_cobro_wa(reserva, config), safe='')
        if tel:
            return f"https://wa.me/{tel}?text={texto}"
        return f"https://wa.me/?text={texto}"

    return dict(
        tiene_metodo_pago=tiene_metodo_pago,
        mensaje_cobro_wa=mensaje_cobro_wa,
        link_whatsapp_pago=link_whatsapp_pago,
        limpiar_telefono_wa=limpiar_telefono_wa
    )

# ==========================================
# 2. RUTAS PÚBLICAS (CLIENTES)
# ==========================================

@app.route('/')
def inicio():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM flashes ORDER BY id DESC")
    flashes = cursor.fetchall()
    
    cursor.execute("SELECT * FROM resenas ORDER BY id DESC LIMIT 3") 
    resenas = cursor.fetchall()
    
    # Traemos la CONFIGURACIÓN del tatuador
    cursor.execute("SELECT * FROM configuracion WHERE id = 1")
    config = cursor.fetchone()
    
    conn.close()
    reserva_reciente = session.pop('reserva_reciente', None)
    return render_template('index.html', lista_flashes=flashes, lista_resenas=resenas, config=config, reserva_reciente=reserva_reciente)

@app.route('/reservar', methods=['POST'])
def reservar():
    # Datos del formulario
    nombre = (request.form.get('nombre') or '').strip()
    email = (request.form.get('email') or '').strip().lower()
    telefono = (request.form.get('telefono') or '').strip()
    idea = (request.form.get('idea') or '').strip()
    fecha = (request.form.get('fecha') or '').strip()
    hora = (request.form.get('hora') or '').strip()

    if not all([nombre, email, idea, fecha, hora]):
        flash('❌ Por favor completa todos los campos obligatorios.', 'error')
        return redirect(url_for('inicio') + '#reservar')

    try:
        precio = float(request.form.get('precio') or 0)
        deposito = float(request.form.get('deposito') or 0)
    except ValueError:
        flash('❌ Error: El presupuesto y el depósito deben ser valores numéricos.', 'error')
        return redirect(url_for('inicio') + '#reservar')

    if precio < 0 or deposito < 0:
        flash('❌ Error: Los montos no pueden ser negativos.', 'error')
        return redirect(url_for('inicio') + '#reservar')

    if precio > 0 and deposito > precio:
        flash('❌ Error: El depósito no puede ser mayor al presupuesto total.', 'error')
        return redirect(url_for('inicio') + '#reservar')
    
    # Validación de fecha
    hoy = datetime.now().strftime('%Y-%m-%d')
    if fecha < hoy:
        flash('❌ Error: No puedes reservar en el pasado.', 'error')
        return redirect(url_for('inicio') + '#reservar')
        
    conn = get_db()
    cursor = conn.cursor()

    # Evitar doble reserva en la misma fecha y hora
    cursor.execute(
        "SELECT id FROM reservas WHERE fecha = ? AND hora = ? AND estado = 'pendiente'",
        (fecha, hora)
    )
    if cursor.fetchone():
        conn.close()
        flash('⚠️ Ese horario ya está reservado. Por favor elige otra hora o fecha.', 'error')
        return redirect(url_for('inicio') + '#reservar')

    cursor.execute("""
        INSERT INTO reservas (nombre, email, idea, fecha, hora, precio, deposito, telefono) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (nombre, email, idea, fecha, hora, precio, deposito, telefono))
    conn.commit()
    conn.close()

    session['reserva_reciente'] = {
        'nombre': nombre,
        'fecha': fecha,
        'hora': hora,
        'deposito': deposito
    }

    enviar_alerta_telegram(
        f"🖤 Nueva reserva en InkFlow\n"
        f"Cliente: {nombre}\n"
        f"WhatsApp: {telefono or 'No indicado'}\n"
        f"Fecha: {fecha} a las {hora}\n"
        f"Idea: {idea}\n"
        f"Depósito: ${deposito:,.0f} COP"
    )
    
    flash('¡Tu cita ha sido agendada! Completa el depósito para asegurar tu cupo. 🖤', 'success')
    return redirect(url_for('inicio') + '#reservar')

@app.route('/mi-perfil', methods=['GET', 'POST'])
def mi_perfil():
    reservas_cliente = []
    total_completados = 0
    email_buscado = ""
    telefono_buscado = ""
    consulta_exitosa = False

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM configuracion WHERE id = 1")
    config = cursor.fetchone()

    if request.method == 'POST':
        ahora = time.time()
        bloqueado_hasta = session.get('perfil_bloqueado_hasta', 0)
        if bloqueado_hasta > ahora:
            minutos = max(1, int((bloqueado_hasta - ahora + 59) // 60))
            conn.close()
            flash(f'🚫 Demasiados intentos fallidos. Espera {minutos} minuto(s) antes de volver a intentar.', 'error')
            return render_template(
                'perfil.html',
                reservas=[],
                total_completados=0,
                email='',
                telefono='',
                consulta_exitosa=False,
                config=config,
            )

        email_buscado = (request.form.get('email') or '').strip().lower()
        telefono_buscado = (request.form.get('telefono') or '').strip()
        digitos_input = re.sub(r'\D', '', telefono_buscado)[-10:]

        if email_buscado and len(digitos_input) >= 7:
            cursor.execute(
                "SELECT * FROM reservas WHERE LOWER(email) = ? ORDER BY fecha DESC",
                (email_buscado,),
            )
            candidatas = cursor.fetchall()
            reservas_cliente = [
                r for r in candidatas
                if r['telefono'] and re.sub(r'\D', '', r['telefono'])[-10:] == digitos_input
            ]

        if reservas_cliente:
            session.pop('perfil_intentos', None)
            session.pop('perfil_bloqueado_hasta', None)
            consulta_exitosa = True
            total_completados = sum(1 for r in reservas_cliente if r['estado'] == 'completada')
        else:
            intentos = session.get('perfil_intentos', 0) + 1
            if intentos >= 5:
                session['perfil_bloqueado_hasta'] = ahora + 600  # 10 minutos
                session['perfil_intentos'] = 0
                flash('🚫 Superaste el límite de intentos. Tu consulta queda bloqueada por 10 minutos.', 'error')
            else:
                session['perfil_intentos'] = intentos
                flash('No encontramos reservas con esos datos.', 'error')

    conn.close()
    return render_template(
        'perfil.html',
        reservas=reservas_cliente,
        total_completados=total_completados,
        email=email_buscado,
        telefono=telefono_buscado,
        consulta_exitosa=consulta_exitosa,
        config=config,
    )

@app.route('/dejar-resena', methods=['GET', 'POST'])
def dejar_resena():
    if request.method == 'POST':
        email = (request.form.get('email') or '').strip()
        comentario = (request.form.get('comentario') or '').strip()
        estrellas = request.form.get('estrellas')
        
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO resenas (email, comentario, estrellas) VALUES (?, ?, ?)", (email, comentario, estrellas))
        conn.commit()
        conn.close()
        
        flash('¡Gracias por tu reseña! Nos ayuda a seguir mejorando. ⭐', 'success')
        return redirect(url_for('inicio'))
        
    return render_template('resena.html')

# ==========================================
# 3. RUTAS PRIVADAS (ADMINISTRADOR)
# ==========================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('logged_in'):
        return redirect(url_for('admin'))
    if request.method == 'POST':
        usuario = request.form.get('usuario') or ''
        contrasena = request.form.get('contrasena') or ''
        usuario_correcto = os.environ.get('ADMIN_USER')
        contrasena_correcta = os.environ.get('ADMIN_PASS')

        if not usuario_correcto or not contrasena_correcta:
            flash('⚠️ Acceso deshabilitado: faltan credenciales de administrador en el servidor.', 'error')
            return redirect(url_for('login'))
        
        if secrets.compare_digest(usuario, usuario_correcto) and secrets.compare_digest(contrasena, contrasena_correcta):
            session['logged_in'] = True
            flash('¡Bienvenido al panel de administración! 👋', 'success')
            return redirect(url_for('admin'))
        else:
            flash('Usuario o contraseña incorrectos. 🚫', 'error')
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash('Has cerrado sesión correctamente. 🔒', 'success')
    return redirect(url_for('login'))

@app.route('/admin')
def admin():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    fecha_filtro = (request.args.get('fecha') or '').strip()
    busqueda = (request.args.get('q') or '').strip()
    conn = get_db()
    cursor = conn.cursor()
    
    query = "SELECT * FROM reservas WHERE estado = 'pendiente'"
    params = []
    if fecha_filtro:
        query += " AND fecha = ?"
        params.append(fecha_filtro)
    if busqueda:
        query += " AND (LOWER(nombre) LIKE ? OR LOWER(email) LIKE ? OR LOWER(idea) LIKE ? OR telefono LIKE ?)"
        like = f"%{busqueda.lower()}%"
        params.extend([like, like, like, f"%{busqueda}%"])
    query += " ORDER BY fecha ASC, hora ASC"

    cursor.execute(query, tuple(params))
    reservas = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) FROM reservas WHERE estado = 'pendiente'")
    total_pendientes = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM reservas WHERE estado = 'completada'")
    total_completadas = cursor.fetchone()[0]
    
    cursor.execute("SELECT SUM(precio) FROM reservas WHERE estado = 'completada'")
    ingresos_totales = cursor.fetchone()[0] or 0

    cursor.execute("SELECT COUNT(*) FROM suscriptores")
    total_vip = cursor.fetchone()[0]

    cursor.execute("SELECT * FROM flashes ORDER BY id DESC")
    flashes = cursor.fetchall()
    
    cursor.execute("SELECT fecha, SUM(precio) FROM reservas WHERE estado = 'completada' GROUP BY fecha ORDER BY fecha ASC LIMIT 7")
    datos_grafico = cursor.fetchall()
    fechas_grafico = [fila[0] for fila in datos_grafico]
    precios_grafico = [fila[1] for fila in datos_grafico]
    
    cursor.execute("SELECT * FROM configuracion WHERE id = 1")
    config = cursor.fetchone()
    
    conn.close()
    
    return render_template('admin.html', lista_reservas=reservas, lista_flashes=flashes, 
                           fecha_filtro=fecha_filtro, busqueda=busqueda,
                           total_pendientes=total_pendientes, total_completadas=total_completadas,
                           ingresos_totales=ingresos_totales, total_vip=total_vip,
                           fechas_grafico=fechas_grafico, precios_grafico=precios_grafico, config=config)

@app.route('/completar/<int:id>', methods=['POST'])
def completar(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE reservas SET estado = 'completada' WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('¡Tatuaje marcado como completado! ✅', 'success')
    return redirect(url_for('admin'))

@app.route('/pagar_deposito/<int:id>', methods=['POST'])
def pagar_deposito(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE reservas SET pagado = 1 WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('¡Depósito confirmado! El cliente ya dejó el abono. 💸', 'success')
    return redirect(url_for('admin'))

@app.route('/historial')
def historial():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM reservas WHERE estado = 'completada' ORDER BY fecha DESC")
    completadas = cursor.fetchall()
    conn.close()
    return render_template('historial.html', lista_completadas=completadas)

@app.route('/borrar/<int:id>', methods=['POST'])
def borrar(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM reservas WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('Reserva eliminada. 🗑️', 'success')
    return redirect(url_for('admin')) 

@app.route('/editar/<int:id>', methods=['GET', 'POST'])
def editar(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        nombre = (request.form.get('nombre') or '').strip()
        email = (request.form.get('email') or '').strip()
        telefono = (request.form.get('telefono') or '').strip()
        idea = (request.form.get('idea') or '').strip()
        fecha = (request.form.get('fecha') or '').strip()
        hora = (request.form.get('hora') or '').strip()
        cursor.execute("""
            UPDATE reservas SET nombre = ?, email = ?, telefono = ?, idea = ?, fecha = ?, hora = ? WHERE id = ?
        """, (nombre, email, telefono, idea, fecha, hora, id))
        conn.commit()
        conn.close()
        flash('Reserva actualizada correctamente. ✏️', 'success')
        return redirect(url_for('admin'))
    else:
        cursor.execute("SELECT * FROM reservas WHERE id = ?", (id,))
        reserva = cursor.fetchone()
        conn.close()
        if not reserva:
            flash('❌ La reserva no existe o fue eliminada.', 'error')
            return redirect(url_for('admin'))
        return render_template('editar.html', reserva=reserva)

# ==========================================
# 4. GALERÍA Y EXPORTACIÓN
# ==========================================

@app.route('/subir_flash', methods=['POST'])
def subir_flash():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    titulo = (request.form.get('titulo') or '').strip()
    archivo = request.files.get('imagen')
    
    if archivo and archivo.filename != '' and titulo:
        try:
            resultado = cloudinary.uploader.upload(archivo)
            url_imagen = resultado['secure_url']
            
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO flashes (titulo, imagen) VALUES (?, ?)", (titulo, url_imagen))
            conn.commit()
            conn.close()
            flash('¡Flash subido con éxito! 🎨', 'success')
        except Exception as e:
            flash(f'❌ Error al subir la imagen a Cloudinary: {e}', 'error')
    else:
        flash('❌ Debes incluir un título y una imagen válida.', 'error')
    return redirect(url_for('admin'))

@app.route('/borrar_flash/<int:id>', methods=['POST'])
def borrar_flash(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM flashes WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('Flash eliminado. 🗑️', 'success')
    return redirect(url_for('admin'))

@app.route('/exportar')
def exportar():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT nombre, email, idea, fecha, hora, precio, deposito, pagado, estado, telefono FROM reservas ORDER BY fecha DESC")
    reservas = cursor.fetchall()
    conn.close()
    
    output = io.StringIO()
    output.write("=== REPORTE FINANCIERO INKFLOW ===\n\n")
    for r in reservas:
        estado_pago = "Pagado" if r[7] == 1 else "Pendiente"
        tel = r[9] or "N/A"
        output.write(f"Cliente: {r[0]} | Email: {r[1]} | Tel: {tel} | Idea: {r[2]}\n")
        output.write(f"Fecha: {r[3]} {r[4]} | Total: ${r[5]:,.0f} | Depósito: ${r[6]:,.0f} ({estado_pago}) | Cita: {r[8]}\n")
        output.write("-" * 50 + "\n")
        
    return Response(output.getvalue(), mimetype="text/plain",
                    headers={"Content-Disposition": "attachment;filename=reporte_inkflow.txt"})

@app.route('/exportar-csv')
def exportar_csv():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, nombre, email, telefono, idea, fecha, hora, precio, deposito, pagado, estado FROM reservas ORDER BY fecha DESC")
    reservas = cursor.fetchall()
    conn.close()

    output = io.StringIO()
    output.write('\ufeff')  # BOM UTF-8 para abrir perfecto en Excel
    writer = csv.writer(output)
    writer.writerow(['ID', 'Cliente', 'Email', 'WhatsApp', 'Idea', 'Fecha', 'Hora', 'Total (COP)', 'Depósito (COP)', 'Abono', 'Estado'])
    for r in reservas:
        writer.writerow([
            r[0], r[1], r[2], r[3] or '', r[4], r[5], r[6],
            r[7] or 0, r[8] or 0, 'Pagado' if r[9] == 1 else 'Pendiente', r[10]
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment;filename=reporte_inkflow.csv"}
    )

@app.route('/configuracion', methods=['GET', 'POST'])
def configuracion():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        nombre = (request.form.get('nombre_artista') or '').strip()
        bio = (request.form.get('biografia') or '').strip()
        insta = (request.form.get('instagram') or '').strip().lstrip('@')
        wpp = (request.form.get('whatsapp') or '').strip()
        titulo = (request.form.get('titulo_principal') or '').strip()
        link_pago = (request.form.get('link_pago') or '').strip()
        nequi = (request.form.get('nequi') or '').strip()
        daviplata = (request.form.get('daviplata') or '').strip()
        titular_pago = (request.form.get('titular_pago') or '').strip()
        if link_pago and not link_pago.startswith(('http://', 'https://')):
            link_pago = 'https://' + link_pago
        
        cursor.execute("""
            UPDATE configuracion
            SET nombre_artista = ?, biografia = ?, instagram = ?, whatsapp = ?,
                titulo_principal = ?, link_pago = ?, nequi = ?, daviplata = ?, titular_pago = ?
            WHERE id = 1
        """, (nombre, bio, insta, wpp, titulo, link_pago, nequi, daviplata, titular_pago))
        conn.commit()
        flash('¡Configuración guardada! Tus métodos de pago y página están actualizados. ✨', 'success')
        return redirect(url_for('configuracion'))
        
    cursor.execute("SELECT * FROM configuracion WHERE id = 1")
    config = cursor.fetchone()
    conn.close()
    
    return render_template('configuracion.html', config=config)

@app.route('/guardar-link-pago', methods=['POST'])
def guardar_link_pago():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    nequi = (request.form.get('nequi') or '').strip()
    titular_pago = (request.form.get('titular_pago') or '').strip()
    link_pago = (request.form.get('link_pago') or '').strip()
    if link_pago and not link_pago.startswith(('http://', 'https://')):
        link_pago = 'https://' + link_pago
    if not nequi and not link_pago:
        flash('⚠️ Ingresa al menos tu número de Nequi o un Link de Pago.', 'error')
        return redirect(url_for('admin'))
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE configuracion SET nequi = COALESCE(NULLIF(?, ''), nequi), titular_pago = COALESCE(NULLIF(?, ''), titular_pago), link_pago = COALESCE(NULLIF(?, ''), link_pago) WHERE id = 1",
        (nequi, titular_pago, link_pago)
    )
    conn.commit()
    conn.close()
    flash('¡Método de pago guardado! Ya puedes cobrar tus citas. 💳', 'success')
    return redirect(url_for('admin'))

@app.route('/suscribirse', methods=['POST'])
def suscribirse():
    email = (request.form.get('email_suscriptor') or '').strip().lower()
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO suscriptores (email) VALUES (?)", (email,))
        conn.commit()
        flash('¡Estás en la lista VIP! Recibirás mis próximos drops antes que nadie. 🖤', 'success')
    except sqlite3.IntegrityError:
        flash('Este correo ya está en la lista. ¡Atento a las novedades! 😉', 'error')
    conn.close()
    return redirect(url_for('inicio'))

@app.errorhandler(404)
def pagina_no_encontrada(error):
    return render_template('404.html'), 404

@app.errorhandler(405)
def metodo_no_permitido(error):
    flash('⚠️ Acción no permitida por enlace directo.', 'error')
    if session.get('logged_in'):
        return redirect(url_for('admin'))
    return redirect(url_for('inicio'))

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug_mode)