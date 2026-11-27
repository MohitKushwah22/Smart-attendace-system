import os

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')

REPLACEMENTS = {
    'https://cdn.tailwindcss.com': "{{ url_for('static', filename='js/tailwindcss.js') }}",
    'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css': "{{ url_for('static', filename='css/all.min.css') }}",
    'https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap': "{{ url_for('static', filename='css/inter.css') }}",
    'https://fonts.googleapis.com/css2?family=Inter:wght@400;700;900&display=swap': "{{ url_for('static', filename='css/inter.css') }}",
    'https://cdn.jsdelivr.net/npm/chart.js': "{{ url_for('static', filename='js/chart.js') }}"
}

def update_files():
    for root, _, files in os.walk(TEMPLATES_DIR):
        for file in files:
            if file.endswith('.html'):
                filepath = os.path.join(root, file)
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                new_content = content
                for old_str, new_str in REPLACEMENTS.items():
                    new_content = new_content.replace(old_str, new_str)
                
                if new_content != content:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.write(new_content)
                    print(f"Updated {filepath}")

if __name__ == '__main__':
    update_files()
