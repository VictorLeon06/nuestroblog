import base64
import json
import os
import shutil
import uuid
from flask import Flask, jsonify, render_template, request, url_for
from werkzeug.utils import secure_filename

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
LOCAL_IMAGES_FOLDER = os.path.join(BASE_DIR, "static", "imagenes")
DATA_FILE = os.path.join(BASE_DIR, "cards.json")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "jfif", "gif", "webp"}

# PNG mínimo válido de respaldo (1x1 o pequeño) si no hay Pillow instalado
FALLBACK_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # Hasta 25 MB por imagen

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(LOCAL_IMAGES_FOLDER, exist_ok=True)


def ensure_sample_images():
    """Crea imágenes iniciales en static/imagenes/ si aún no existen para evitar 404."""
    samples = [
        ("foto1.png", (37, 99, 235), "Foto 1"),
        ("foto2.png", (225, 29, 72), "Foto 2"),
        ("foto3.png", (14, 165, 233), "Foto 3"),
    ]
    for filename, rgb, label in samples:
        target_path = os.path.join(LOCAL_IMAGES_FOLDER, filename)
        if os.path.exists(target_path):
            continue
        try:
            from PIL import Image, ImageDraw

            img = Image.new("RGB", (600, 750), rgb)
            draw = ImageDraw.Draw(img)
            draw.text((260, 360), label, fill=(255, 255, 255))
            img.save(target_path, format="PNG")
        except Exception:
            with open(target_path, "wb") as f:
                f.write(base64.b64decode(FALLBACK_PNG_B64))


ensure_sample_images()

# =========================================================================
# AQUÍ PUEDES PONER O EDITAR FOTOS Y TEXTOS DIRECTAMENTE DESDE PYTHON.
# Pon True en SINCRONIZAR_DESDE_CODIGO si quieres que al arrancar app.py
# se carguen los elementos de esta lista.
# =========================================================================
SINCRONIZAR_DESDE_CODIGO = False

FOTOS_DESDE_CODIGO = [
    {
        "foto": "/static/imagenes/foto1.png",
        "titulo": "Título de la foto 1",
        "texto": "Escribe aquí el texto que quieres que salga al tocar la foto 1.",
    },
    {
        "foto": "/static/imagenes/foto2.png",
        "titulo": "Título de la foto 2",
        "texto": "Escribe aquí el texto que quieres que salga al tocar la foto 2.",
    },
    {
        "foto": "/static/imagenes/foto3.png",
        "titulo": "Título de la foto 3",
        "texto": "Puedes añadir, editar o borrar fotos desde Python o desde la página.",
    },
]


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def load_cards():
    if SINCRONIZAR_DESDE_CODIGO:
        save_cards(FOTOS_DESDE_CODIGO)
        return [dict(item) for item in FOTOS_DESDE_CODIGO]

    if not os.path.exists(DATA_FILE):
        save_cards(FOTOS_DESDE_CODIGO)
        return [dict(item) for item in FOTOS_DESDE_CODIGO]

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list) and len(data) > 0:
                return data
            return [dict(item) for item in FOTOS_DESDE_CODIGO]
    except Exception:
        return [dict(item) for item in FOTOS_DESDE_CODIGO]


def save_cards(cards):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(cards, f, ensure_ascii=False, indent=2)


def import_local_image_to_uploads(source_path):
    """Copia una imagen desde una ruta local en tu PC a static/uploads/ y devuelve su URL."""
    if not source_path or not os.path.isfile(source_path):
        return None
    ext = os.path.splitext(source_path)[1].lstrip(".").lower()
    if ext not in ALLOWED_EXTENSIONS:
        return None
    clean_name = secure_filename(os.path.basename(source_path))
    unique_name = f"{uuid.uuid4().hex[:8]}_{clean_name}"
    dest_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
    shutil.copy2(source_path, dest_path)
    return url_for("static", filename=f"uploads/{unique_name}")


def add_card_from_code(titulo, texto, image_path_or_url):
    """Permite agregar una tarjeta directamente desde código Python."""
    if os.path.isfile(image_path_or_url):
        foto = import_local_image_to_uploads(image_path_or_url)
    else:
        foto = image_path_or_url

    cards = load_cards()
    new_card = {
        "foto": foto or "",
        "titulo": titulo.strip() or "Nueva foto",
        "texto": texto.strip() or "",
    }
    cards.append(new_card)
    save_cards(cards)
    return new_card


def edit_card_from_code(index, titulo=None, texto=None, image_path_or_url=None):
    """Permite editar una tarjeta existente por su índice desde código Python."""
    cards = load_cards()
    if index < 0 or index >= len(cards):
        return None

    current = cards[index]
    if image_path_or_url:
        if os.path.isfile(image_path_or_url):
            imported = import_local_image_to_uploads(image_path_or_url)
            if imported:
                current["foto"] = imported
        else:
            current["foto"] = image_path_or_url

    if titulo is not None:
        current["titulo"] = titulo
    if texto is not None:
        current["texto"] = texto

    cards[index] = current
    save_cards(cards)
    return current


def delete_card_from_code(index):
    """Permite borrar una tarjeta por su índice desde código Python."""
    cards = load_cards()
    if index < 0 or index >= len(cards):
        return False

    removed = cards.pop(index)
    foto_path = removed.get("foto", "")
    prefix = "/static/uploads/"
    if foto_path.startswith(prefix):
        filename = foto_path.replace(prefix, "", 1)
        disk_path = os.path.join(app.config["UPLOAD_FOLDER"], secure_filename(filename))
        if os.path.exists(disk_path):
            try:
                os.remove(disk_path)
            except OSError:
                pass

    save_cards(cards)
    return True


def save_uploaded_file(file_storage):
    if not file_storage or file_storage.filename == "":
        return None
    if not allowed_file(file_storage.filename):
        return None
    clean_name = secure_filename(file_storage.filename)
    unique_name = f"{uuid.uuid4().hex[:8]}_{clean_name}"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
    file_storage.save(filepath)
    return url_for("static", filename=f"uploads/{unique_name}")


@app.route("/")
def index():
    return render_template("index.html", cards=load_cards())


@app.route("/api/cards", methods=["GET"])
def get_cards():
    return jsonify(load_cards())


@app.route("/api/cards", methods=["POST"])
def add_card():
    file = request.files.get("photo")
    photo_url = save_uploaded_file(file)
    if not photo_url:
        return jsonify({"error": "Elige una imagen válida (PNG, JPG, JPEG, JFIF, WEBP o GIF)."}), 400

    titulo = request.form.get("title", "").strip() or "Nueva foto"
    texto = request.form.get("body", "").strip() or "Toca de nuevo para ocultar este texto."

    cards = load_cards()
    new_card = {
        "foto": photo_url,
        "titulo": titulo,
        "texto": texto,
    }
    cards.append(new_card)
    save_cards(cards)
    return jsonify({"index": len(cards) - 1, "card": new_card, "cards": cards})


@app.route("/api/cards/<int:index>", methods=["PUT"])
def update_card(index):
    cards = load_cards()
    if index < 0 or index >= len(cards):
        return jsonify({"error": "Tarjeta no encontrada"}), 404

    current = cards[index]
    titulo = request.form.get("title", current.get("titulo", "")).strip() or "Sin título"
    texto = request.form.get("body", current.get("texto", "")).strip()

    file = request.files.get("photo")
    new_photo_url = save_uploaded_file(file)

    cards[index] = {
        "foto": new_photo_url if new_photo_url else current.get("foto", ""),
        "titulo": titulo,
        "texto": texto,
    }
    save_cards(cards)
    return jsonify({"index": index, "card": cards[index], "cards": cards})


@app.route("/api/cards/<int:index>", methods=["DELETE"])
def delete_card(index):
    if not delete_card_from_code(index):
        return jsonify({"error": "Tarjeta no encontrada"}), 404
    return jsonify({"cards": load_cards()})


@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": "La imagen supera el límite de 25 MB."}), 413


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)