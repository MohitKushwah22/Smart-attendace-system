import os
import urllib.request
import re

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static')

def create_dirs():
    for d in ['css', 'js', 'fonts', 'webfonts']:
        os.makedirs(os.path.join(STATIC_DIR, d), exist_ok=True)

def download_file(url, target_path):
    print(f"Downloading {url} to {target_path}...")
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req) as response, open(target_path, 'wb') as out_file:
            data = response.read()
            out_file.write(data)
            return data.decode('utf-8')
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return None

def download_google_fonts():
    print("Processing Google Fonts...")
    css_url = 'https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap'
    target_css_path = os.path.join(STATIC_DIR, 'css', 'inter.css')
    
    css_content = download_file(css_url, target_css_path)
    if not css_content:
        return

    # Extract woff2 URLs
    urls = re.findall(r'url\((https://fonts\.gstatic\.com/s/inter/[^)]+)\)', css_content)
    for font_url in urls:
        filename = font_url.split('/')[-1]
        target_path = os.path.join(STATIC_DIR, 'fonts', filename)
        if not os.path.exists(target_path):
            download_file(font_url, target_path)
        
        # Replace URL in CSS
        css_content = css_content.replace(font_url, f'../fonts/{filename}')
    
    with open(target_css_path, 'w', encoding='utf-8') as f:
        f.write(css_content)
    print("Google Fonts processed.")

def download_fontawesome():
    print("Processing FontAwesome...")
    base_url = 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0'
    css_url = f'{base_url}/css/all.min.css'
    target_css_path = os.path.join(STATIC_DIR, 'css', 'all.min.css')
    
    download_file(css_url, target_css_path)
    
    # Common webfonts needed by FA 6.4.0
    fonts = [
        'fa-brands-400.woff2', 'fa-brands-400.ttf',
        'fa-regular-400.woff2', 'fa-regular-400.ttf',
        'fa-solid-900.woff2', 'fa-solid-900.ttf',
        'fa-v4compatibility.woff2', 'fa-v4compatibility.ttf'
    ]
    
    for font in fonts:
        font_url = f'{base_url}/webfonts/{font}'
        target_path = os.path.join(STATIC_DIR, 'webfonts', font)
        download_file(font_url, target_path)
    
    print("FontAwesome processed.")

def download_others():
    print("Processing Tailwind and Chart.js...")
    tailwind_url = 'https://cdn.tailwindcss.com'
    download_file(tailwind_url, os.path.join(STATIC_DIR, 'js', 'tailwindcss.js'))
    
    chartjs_url = 'https://cdn.jsdelivr.net/npm/chart.js'
    download_file(chartjs_url, os.path.join(STATIC_DIR, 'js', 'chart.js'))
    print("Others processed.")

if __name__ == '__main__':
    create_dirs()
    download_google_fonts()
    download_fontawesome()
    download_others()
    print("Done!")
