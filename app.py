import os
import io
import sys
import glob
import json
import time
import base64
import shutil
import tempfile
import uuid
import subprocess
import atexit
import fitz  # PyMuPDF
import img2pdf
from PIL import Image
from flask import Flask, render_template_string, request, send_file, jsonify

app = Flask(__name__)

# --- CONFIGURATION ---
TEMP_DIR = tempfile.mkdtemp(prefix="pdfmaker_session_")

def cleanup():
    if os.path.exists(TEMP_DIR):
        try: shutil.rmtree(TEMP_DIR)
        except: pass
atexit.register(cleanup)

LIBREOFFICE_PATH = shutil.which('libreoffice') or shutil.which('soffice')

# --- HTML TEMPLATE (ENGLISH) ---
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Fast PDF Maker</title>
    <script src="https://cdn.jsdelivr.net/npm/sortablejs@1.15.0/Sortable.min.js"></script>
    <style>
        :root { --bg: #121212; --card: #1e1e1e; --text: #e0e0e0; --accent: #03dac6; --danger: #cf6679; }
        body { font-family: 'Segoe UI', sans-serif; padding: 20px; background: var(--bg); color: var(--text); margin: 0; user-select: none; }
        
        .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        h2 { color: var(--accent); font-weight: 300; letter-spacing: 1px; margin: 0; }
        
        .settings-bar { display: flex; gap: 10px; align-items: center; }
        select, button.path-btn { background: #252525; color: white; border: 1px solid #444; padding: 5px 10px; border-radius: 4px; outline: none; cursor: pointer; font-size: 12px;}
        select:hover, button.path-btn:hover { border-color: var(--accent); }

        #drop-area { 
            border: 2px dashed #333; padding: 30px; text-align: center; 
            background: var(--card); border-radius: 12px; cursor: pointer; transition: 0.3s;
        }
        #drop-area:hover, #drop-area.highlight { border-color: var(--accent); background: #252525; }
        
        #file-list { 
            display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); 
            gap: 12px; margin-top: 25px; padding-bottom: 100px; 
        }
        
        .file-item { 
            background: var(--card); border-radius: 8px; overflow: hidden; 
            border: 1px solid #333; position: relative; transition: transform 0.2s, box-shadow 0.2s; 
            cursor: grab; display: flex; flex-direction: column;
        }
        .sortable-ghost { opacity: 0.4; background: #333; border: 1px dashed var(--accent); }
        .sortable-drag { opacity: 1; background: var(--card); box-shadow: 0 10px 20px rgba(0,0,0,0.5); cursor: grabbing; }
        .file-item:not(.sortable-ghost):not(.sortable-drag):hover { border-color: var(--accent); transform: translateY(-2px); }
        
        .thumb-wrapper { 
            height: 100px; overflow: hidden; display: flex; align-items: center; justify-content: center; background: #000; 
            cursor: zoom-in;
        }
        .file-item img { width: 100%; height: 100%; object-fit: cover; opacity: 0.8; transition: 0.2s; pointer-events: none; }
        .file-item:hover img { opacity: 1; }
        
        .remove-btn {
            position: absolute; top: 4px; right: 4px; width: 22px; height: 22px;
            background: rgba(0,0,0,0.7); color: var(--danger); border: 1px solid var(--danger);
            border-radius: 50%; cursor: pointer; display: flex; align-items: center;
            justify-content: center; font-size: 14px; z-index: 10;
        }
        .remove-btn:hover { background: var(--danger); color: white; }
        
        .file-info { padding: 6px; font-size: 11px; background: #252525; display: flex; flex-direction: column; gap: 2px; }
        .file-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-weight: bold; }
        .file-type { color: #888; font-size: 9px; text-transform: uppercase; }

        #lightbox {
            display: none; position: fixed; z-index: 999; left: 0; top: 0; width: 100%; height: 100%;
            background-color: rgba(0,0,0,0.9); justify-content: center; align-items: center; flex-direction: column;
        }
        #lightbox img { max-width: 90%; max-height: 85%; border: 2px solid var(--accent); box-shadow: 0 0 30px rgba(0,0,0,0.8); }
        #lightbox-caption { color: #fff; margin-top: 10px; font-size: 14px; }
        .close-lb { position: absolute; top: 20px; right: 30px; color: #f1f1f1; font-size: 40px; font-weight: bold; cursor: pointer; }

        .controls-container { 
            position: fixed; bottom: 0; left: 0; right: 0; background: rgba(30,30,30,0.95); 
            backdrop-filter: blur(10px); padding: 15px 25px; border-top: 1px solid #333; 
            display: flex; justify-content: space-between; align-items: center; z-index: 100; 
            box-shadow: 0 -5px 20px rgba(0,0,0,0.5);
        }
        
        .btn { border: none; padding: 10px 20px; border-radius: 6px; cursor: pointer; font-weight: 600; font-size: 13px; transition: 0.2s; }
        .btn-main { background: var(--accent); color: #000; }
        .btn-main:hover { background: #00b3a1; }
        .btn-clear { background: transparent; border: 1px solid #444; color: #aaa; }
        .btn-clear:hover { border-color: var(--danger); color: var(--danger); }
        
        input[type="text"] { background: #121212; border: 1px solid #444; color: white; padding: 10px; border-radius: 6px; width: 200px; outline: none; }
        input[type="text"]:focus { border-color: var(--accent); }
    </style>
</head>
<body>
    <div class="header">
        <h2>FAST PDF MAKER <span style="font-size:12px; opacity:0.5;">v1.0</span></h2>
        <div class="settings-bar">
            <button class="path-btn" onclick="selectFolder()">📂 <span id="path-label">Select Output Folder</span></button>
            <label style="font-size:12px; color:#aaa; margin-left:10px;">Quality:</label>
            <select id="quality-select">
                <option value="high" selected>High (Lossless)</option>
                <option value="standard">Standard</option>
                <option value="low">Low Size (Email)</option>
            </select>
        </div>
    </div>
    
    <div id="drop-area" onclick="document.getElementById('file-input').click()">
        <div>📂 Drag & Drop Files Here</div>
        <div style="font-size:12px; color:#666; margin-top:5px;">Images, PDF, ODT, TXT, Word, Excel</div>
        <input type="file" id="file-input" multiple style="display:none">
    </div>

    <div id="file-list"></div>

    <div class="controls-container">
        <div id="status" style="font-size:13px; color:var(--accent); min-width: 150px;">Ready</div>
        
        <div style="display:flex; gap:10px;">
            <input type="text" id="filename" placeholder="Filename (e.g. My_Doc)">
            <button class="btn btn-clear" onclick="resetApp()">CLEAR</button>
            <button class="btn btn-main" onclick="generatePDF()">MERGE & SAVE</button>
        </div>
    </div>

    <div id="lightbox" onclick="closeLightbox()">
        <span class="close-lb">&times;</span>
        <img id="lb-img" src="">
        <div id="lb-caption"></div>
    </div>

    <script>
        const fileList = document.getElementById('file-list');
        let fileIds = [];

        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(n => {
            document.body.addEventListener(n, e => { e.preventDefault(); e.stopPropagation(); });
        });
        document.body.addEventListener('drop', e => handleFiles(e.dataTransfer.files));
        document.getElementById('file-input').onchange = e => handleFiles(e.target.files);

        function selectFolder() { window.location.href = "app://select-folder"; }
        function updatePathLabel(path) {
            if(path && path !== "null") {
                const shortPath = path.length > 25 ? "..." + path.slice(-25) : path;
                document.getElementById('path-label').innerText = shortPath;
                updateStatus("Save path set");
            }
        }

        async function handleFiles(files) {
            updateStatus("Processing...");
            const formData = new FormData();
            const quality = document.getElementById('quality-select').value;
            formData.append('quality', quality);

            for (let f of files) formData.append('files', f);

            try {
                const res = await fetch('/upload', { method: 'POST', body: formData });
                const data = await res.json();
                
                if (data.error) updateStatus("Error: " + data.error, true);
                else {
                    if (data.items.length === 0 && files.length > 0) {
                        updateStatus("Error: Could not process files!", true);
                    } else {
                        data.items.forEach(addItemToUI);
                        updateStatus(`${fileIds.length} files loaded`);
                    }
                }
            } catch (e) {
                updateStatus("Upload failed!", true);
            }
        }

        function addItemToUI(item) {
            fileIds.push(item.id);
            const div = document.createElement('div');
            div.className = 'file-item';
            div.dataset.id = item.id;
            div.innerHTML = `
                <div class="remove-btn" onclick="removeFile('${item.id}', this, event)">×</div>
                <div class="thumb-wrapper" onclick="openLightbox('${item.id}', '${item.name}')">
                    <img src="data:image/jpeg;base64,${item.thumb}">
                </div>
                <div class="file-info">
                    <div class="file-name" title="${item.name}">${item.name}</div>
                    <div class="file-type">${item.type}</div>
                </div>
            `;
            fileList.appendChild(div);
        }

        function removeFile(id, btn, event) {
            event.stopPropagation();
            fileIds = fileIds.filter(x => x !== id);
            btn.parentElement.remove();
            updateStatus(`${fileIds.length} files remaining`);
            fetch('/delete/' + id, {method: 'POST'});
        }

        function openLightbox(id, name) {
            const lb = document.getElementById('lightbox');
            const lbImg = document.getElementById('lb-img');
            document.getElementById('lb-caption').innerText = name;
            lbImg.src = "/preview/" + id;
            lb.style.display = "flex";
        }
        
        function closeLightbox() {
            document.getElementById('lightbox').style.display = "none";
            document.getElementById('lb-img').src = "";
        }
        document.addEventListener('keydown', function(event) { if (event.key === "Escape") closeLightbox(); });

        async function generatePDF() {
            if (fileIds.length === 0) return alert("Please add files first!");
            
            const currentOrder = Array.from(fileList.children).map(el => el.dataset.id);
            const quality = document.getElementById('quality-select').value;
            const name = document.getElementById('filename').value || 'document';
            
            updateStatus("Compressing PDF... (" + quality + ")");
            
            const res = await fetch('/generate', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ ids: currentOrder, quality: quality })
            });
            
            if(res.ok) {
                const blob = await res.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = name + ".pdf";
                a.click();
                updateStatus("Success! 🎉");
            } else {
                updateStatus("Generation Failed", true);
            }
        }

        function resetApp() {
            fileList.innerHTML = '';
            fileIds = [];
            fetch('/clear_session', {method: 'POST'});
            updateStatus("Ready");
        }

        function updateStatus(msg, isError=false) {
            const el = document.getElementById('status');
            el.innerText = msg;
            el.style.color = isError ? 'var(--danger)' : 'var(--accent)';
        }

        new Sortable(fileList, { 
            animation: 150, 
            ghostClass: 'sortable-ghost',
            dragClass: 'sortable-drag',
            forceFallback: true,
            delay: 100,
            delayOnTouchOnly: true
        });
    </script>
</body>
</html>
'''

# --- HELPER FUNCTIONS ---

def get_thumbnail(file_path):
    try:
        if file_path.endswith('.pdf'):
            doc = fitz.open(file_path)
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(0.3, 0.3))
            img_data = pix.tobytes("jpeg")
            doc.close()
        else:
            img = Image.open(file_path).convert('RGB')
            img.thumbnail((300, 300))
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=60)
            img_data = buf.getvalue()
        return base64.b64encode(img_data).decode('utf-8')
    except: return ""

def convert_office_to_pdf(input_path, quality='high'):
    if not LIBREOFFICE_PATH: return None
    out_dir = os.path.dirname(input_path)
    user_install_dir = os.path.join(out_dir, f"lo_profile_{uuid.uuid4().hex}")
    
    # PYINSTALLER FIX: Clean LD_LIBRARY_PATH
    my_env = os.environ.copy()
    if 'LD_LIBRARY_PATH' in my_env:
        del my_env['LD_LIBRARY_PATH']

    base_name = os.path.splitext(os.path.basename(input_path))[0]
    expected_pdf = os.path.join(out_dir, base_name + ".pdf")

    # Method 1: Filtered (Quality Controlled)
    filter_options = {
        "UseLosslessCompression": {"type": "boolean", "value": (quality == 'high')},
        "Quality": {"type": "long", "value": 90 if quality != 'low' else 75},
        "ReduceImageResolution": {"type": "boolean", "value": (quality == 'low')},
        "MaxImageResolution": {"type": "long", "value": 300 if quality != 'low' else 150},
        "SelectPdfVersion": {"type": "long", "value": 1}
    }
    
    cmd_filter = [
        LIBREOFFICE_PATH, '--headless', 
        '--convert-to', f"pdf:writer_pdf_Export:{json.dumps(filter_options)}", 
        '--outdir', out_dir,
        f'-env:UserInstallation=file://{user_install_dir}',
        input_path
    ]
    
    if input_path.lower().endswith('.txt'):
        cmd_filter.insert(-1, "--infilter=Text (encoded):UTF8")

    try:
        subprocess.run(cmd_filter, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=my_env)
        if os.path.exists(expected_pdf): return expected_pdf
    except: pass 

    # Method 2: Fallback (Simple)
    cmd_simple = [
        LIBREOFFICE_PATH, '--headless', 
        '--convert-to', 'pdf', 
        '--outdir', out_dir,
        f'-env:UserInstallation=file://{user_install_dir}_fb',
        input_path
    ]
    
    try:
        subprocess.run(cmd_simple, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=my_env)
    except Exception as e:
        print(f"Convert Error: {e}")
        return None

    if os.path.exists(expected_pdf): return expected_pdf
    pdfs = glob.glob(os.path.join(out_dir, "*.pdf"))
    return max(pdfs, key=os.path.getctime) if pdfs else None

# --- ROUTES ---

@app.route('/')
def index(): return render_template_string(HTML_TEMPLATE)

@app.route('/upload', methods=['POST'])
def upload():
    uploaded_files = request.files.getlist('files')
    quality = request.form.get('quality', 'high')
    response_items = []

    for f in uploaded_files:
        if not f.filename: continue
        file_id = str(uuid.uuid4())
        ext = os.path.splitext(f.filename)[1].lower()
        save_path = os.path.join(TEMP_DIR, f"{file_id}_source{ext}")
        f.save(save_path)
        
        final_pdf_path = os.path.join(TEMP_DIR, file_id + ".pdf")
        display_type = "IMG"
        
        if ext in ['.txt', '.docx', '.xlsx', '.pptx', '.odt', '.ods', '.rtf']:
            converted = convert_office_to_pdf(save_path, quality)
            if converted:
                if os.path.exists(final_pdf_path): os.remove(final_pdf_path)
                os.rename(converted, final_pdf_path)
                display_type = "DOC -> PDF"
                try: os.remove(save_path) 
                except: pass
            else: display_type = "ERROR"
        elif ext == '.pdf':
            os.rename(save_path, final_pdf_path)
            display_type = "PDF"
        else:
            image_path = os.path.join(TEMP_DIR, file_id + ext)
            os.rename(save_path, image_path)
            display_type = "IMG"

        thumb_src = final_pdf_path if "PDF" in display_type else os.path.join(TEMP_DIR, file_id + ext)
        if display_type != "ERROR":
            response_items.append({
                'id': file_id, 'name': f.filename,
                'thumb': get_thumbnail(thumb_src), 'type': display_type
            })

    return jsonify({'items': response_items})

@app.route('/preview/<file_id>')
def preview_file(file_id):
    pdf_path = os.path.join(TEMP_DIR, file_id + ".pdf")
    if os.path.exists(pdf_path):
        doc = fitz.open(pdf_path)
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(2.0, 2.0)) 
        img_bytes = pix.tobytes("jpeg")
        doc.close()
        return send_file(io.BytesIO(img_bytes), mimetype='image/jpeg')
    
    for f in os.listdir(TEMP_DIR):
        if f.startswith(file_id) and not f.endswith('.pdf') and not f.endswith('source'):
            return send_file(os.path.join(TEMP_DIR, f))
    return "Not Found", 404

@app.route('/generate', methods=['POST'])
def generate():
    data = request.json
    ids = data.get('ids', [])
    quality = data.get('quality', 'high') 
    output_doc = fitz.open()
    
    for file_id in ids:
        pdf_path = os.path.join(TEMP_DIR, file_id + ".pdf")
        if os.path.exists(pdf_path):
            try:
                src = fitz.open(pdf_path)
                output_doc.insert_pdf(src)
                src.close()
            except: pass
        else:
            for ext in ['.jpg', '.jpeg', '.png', '.bmp']:
                img_path = os.path.join(TEMP_DIR, file_id + ext)
                if os.path.exists(img_path):
                    try:
                        img = Image.open(img_path).convert('RGB')
                        
                        processed_img_data = None
                        if quality == 'low':
                            img.thumbnail((1500, 1500))
                            buf = io.BytesIO()
                            img.save(buf, format='JPEG', quality=60)
                            buf.seek(0)
                            processed_img_data = buf.read()
                        elif quality == 'standard':
                            buf = io.BytesIO()
                            img.save(buf, format='JPEG', quality=85)
                            buf.seek(0)
                            processed_img_data = buf.read()
                        else:
                            with open(img_path, 'rb') as f:
                                processed_img_data = f.read()

                        a4inpt = (img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297))
                        layout_fun = img2pdf.get_layout_fun(a4inpt)
                        pdf_bytes = img2pdf.convert(processed_img_data, layout_fun=layout_fun)
                        
                        img_doc = fitz.open("pdf", pdf_bytes)
                        output_doc.insert_pdf(img_doc)
                        img_doc.close()
                    except Exception as e:
                        print(f"Img Error {file_id}: {e}")
                    break

    out_io = io.BytesIO()
    output_doc.save(out_io, garbage=4, deflate=True)
    out_io.seek(0)
    output_doc.close()
    return send_file(out_io, mimetype='application/pdf', download_name='result.pdf')

@app.route('/delete/<file_id>', methods=['POST'])
def delete_file(file_id):
    for f in os.listdir(TEMP_DIR):
        if f.startswith(file_id):
            try: os.remove(os.path.join(TEMP_DIR, f))
            except: pass
    return "OK"

@app.route('/clear_session', methods=['POST'])
def clear_session():
    for f in os.listdir(TEMP_DIR):
        try: os.remove(os.path.join(TEMP_DIR, f))
        except: pass
    return "OK"

if __name__ == '__main__':
    app.run(port=5000, debug=True)