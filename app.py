import io
import os
import json
import base64
import random
from flask import Flask, render_template, request, jsonify, session
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'templates')
)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-key-987654321')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

def get_captcha_font(size: int = 30):
    font_paths = [
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        'C:\\Windows\\Fonts\\arialbd.ttf',
        'arial.ttf'
    ]
    for path in font_paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()

def generate_captcha_image() -> str:
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    code = ''.join(random.choices(chars, k=5))
    session['captcha_code'] = code

    width, height = 170, 55
    img = Image.new('RGB', (width, height), color=(245, 247, 250))
    draw = ImageDraw.Draw(img)

    for _ in range(4):
        x1, y1 = random.randint(0, width), random.randint(0, height)
        x2, y2 = random.randint(0, width), random.randint(0, height)
        color = (random.randint(150, 210), random.randint(150, 210), random.randint(150, 210))
        draw.line([(x1, y1), (x2, y2)], fill=color, width=2)

    for _ in range(80):
        x, y = random.randint(0, width - 1), random.randint(0, height - 1)
        draw.point((x, y), fill=(random.randint(100, 180), random.randint(100, 180), random.randint(100, 180)))

    font = get_captcha_font(30)
    for i, ch in enumerate(code):
        x = 15 + i * 30 + random.randint(-2, 2)
        y = 10 + random.randint(-4, 4)
        text_color = (random.randint(10, 80), random.randint(10, 80), random.randint(10, 110))
        draw.text((x, y), ch, font=font, fill=text_color)

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return base64.b64encode(buf.getvalue()).decode('utf-8')

def image_to_base64(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return base64.b64encode(buf.getvalue()).decode('utf-8')

def create_histogram_base64(img: Image.Image, title: str) -> str:
    arr = np.array(img.convert('RGB'))

    fig, ax = plt.subplots(figsize=(5, 3), dpi=100)
    for i, (color, label) in enumerate([('red', 'Red'), ('green', 'Green'), ('blue', 'Blue')]):
        hist, bins = np.histogram(arr[:, :, i].flatten(), bins=256, range=[0, 256])
        ax.plot(bins[:-1], hist, color=color, label=label, alpha=0.8)

    ax.set_title(title)
    ax.set_xlabel('Интенсивность (0–255)')
    ax.set_ylabel('Пиксели')
    ax.legend()
    ax.grid(True, linestyle='--', alpha=0.4)
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='PNG')
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode('utf-8')

def create_mouse_plot_base64(points: list) -> str:
    """Строит график траектории движения мыши по координатам X и Y."""
    fig, ax = plt.subplots(figsize=(6, 3.2), dpi=100)

    if points:
        xs = [p.get('x', 0) for p in points]
        ys = [p.get('y', 0) for p in points]
        ax.plot(xs, ys, color='#0056b3', linewidth=1.8, alpha=0.8, label='Траектория')
        ax.scatter(xs[0], ys[0], color='green', s=50, zorder=5, label='Старт')
        ax.scatter(xs[-1], ys[-1], color='red', s=50, zorder=5, label='Финиш')
        ax.invert_yaxis()  # Координата Y на экране растёт сверху вниз
        ax.legend()
    else:
        ax.text(0.5, 0.5, 'Движения мыши не зафиксированы', ha='center', va='center')

    ax.set_title('График траектории движения мыши')
    ax.set_xlabel('Координата X (px)')
    ax.set_ylabel('Координата Y (px)')
    ax.grid(True, linestyle='--', alpha=0.4)
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='PNG')
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode('utf-8')

@app.route('/')
def index():
    return render_template('index.html', captcha_img=generate_captcha_image())

@app.route('/api/captcha', methods=['GET'])
def refresh_captcha():
    return jsonify({'captcha_img': generate_captcha_image()})

@app.route('/api/process', methods=['POST'])
def process_image():
    user_code = request.form.get('captcha', '').strip().upper()
    expected_code = session.get('captcha_code')

    if not expected_code or user_code != expected_code:
        return jsonify({
            'error': 'Неверный код с картинки',
            'captcha_img': generate_captcha_image()
        }), 400

    new_captcha = generate_captcha_image()

    if 'image' not in request.files or request.files['image'].filename == '':
        return jsonify({'error': 'Файл не выбран', 'captcha_img': new_captcha}), 400

    try:
        scale = float(request.form.get('scale', 1.0))
        if not (0.1 <= scale <= 10.0):
            raise ValueError
    except ValueError:
        return jsonify({'error': 'Масштаб должен быть от 0.1 до 10', 'captcha_img': new_captcha}), 400

    try:
        orig_img = Image.open(request.files['image'].stream)
        orig_img.load()
    except Exception:
        return jsonify({'error': 'Ошибка чтения изображения', 'captcha_img': new_captcha}), 400

    new_w = max(1, int(orig_img.width * scale))
    new_h = max(1, int(orig_img.height * scale))
    resized_img = orig_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    try:
        mouse_stats = json.loads(request.form.get('mouse_stats', '{}'))
    except Exception:
        mouse_stats = {}

    mouse_plot = create_mouse_plot_base64(mouse_stats.get('points', []))

    return jsonify({
        'original_image': image_to_base64(orig_img),
        'resized_image': image_to_base64(resized_img),
        'original_hist': create_histogram_base64(orig_img, 'Распределение цветов (исходное)'),
        'resized_hist': create_histogram_base64(resized_img, f'Распределение цветов ({scale}x)'),
        'original_size': f"{orig_img.width}x{orig_img.height}",
        'resized_size': f"{new_w}x{new_h}",
        'captcha_img': new_captcha,
        'mouse_stats': mouse_stats,
        'mouse_plot': mouse_plot
    })

if __name__ == '__main__':
    app.run(debug=True)