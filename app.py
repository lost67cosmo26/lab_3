import io
import os
import json
import base64
import urllib.request
import urllib.parse
from flask import Flask, render_template, request, jsonify
from PIL import Image
import numpy as np
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'templates')
)
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

# Официальные тестовые ключи Google reCAPTCHA v2 (всегда проходят проверку)
DEFAULT_SITE_KEY = '6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI'
DEFAULT_SECRET_KEY = '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe'


def get_site_key() -> str:
    return os.environ.get('RECAPTCHA_SITE_KEY', DEFAULT_SITE_KEY)


def verify_recaptcha(token: str, remote_ip: str = None) -> bool:
    if not token:
        return False

    secret_key = os.environ.get('RECAPTCHA_SECRET_KEY', DEFAULT_SECRET_KEY)
    url = 'https://google.com'
    payload = {
        'secret': secret_key,
        'response': token
    }
    if remote_ip:
        payload['remoteip'] = remote_ip

    data = urllib.parse.urlencode(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, method='POST')

    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            return bool(result.get('success'))
    except Exception:
        return False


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


@app.route('/')
def index():
    return render_template('index.html', site_key=get_site_key())


@app.route('/api/process', methods=['POST'])
def process_image():
    token = request.form.get('g-recaptcha-response', '')
    if not verify_recaptcha(token, request.remote_addr):
        return jsonify({'error': 'Проверка Google reCAPTCHA не пройдена'}), 400

    if 'image' not in request.files or request.files['image'].filename == '':
        return jsonify({'error': 'Файл не выбран'}), 400

    try:
        scale = float(request.form.get('scale', 1.0))
        if not (0.1 <= scale <= 10.0):
            raise ValueError
    except ValueError:
        return jsonify({'error': 'Масштаб должен быть от 0.1 до 10'}), 400

    try:
        orig_img = Image.open(request.files['image'].stream)
        orig_img.load()
    except Exception:
        return jsonify({'error': 'Ошибка чтения изображения'}), 400

    new_w = max(1, int(orig_img.width * scale))
    new_h = max(1, int(orig_img.height * scale))
    resized_img = orig_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    return jsonify({
        'original_image': image_to_base64(orig_img),
        'resized_image': image_to_base64(resized_img),
        'original_hist': create_histogram_base64(orig_img, 'Распределение цветов (исходное)'),
        'resized_hist': create_histogram_base64(resized_img, f'Распределение цветов ({scale}x)'),
        'original_size': f"{orig_img.width}x{orig_img.height}",
        'resized_size': f"{new_w}x{new_h}"
    })


if __name__ == '__main__':
    app.run(debug=True)