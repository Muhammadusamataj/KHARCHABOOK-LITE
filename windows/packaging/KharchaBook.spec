# PyInstaller spec - KharchaBook Lite (one-folder build: fastest start-up, no unpacking)
# Build:  python -m PyInstaller --noconfirm --clean packaging/KharchaBook.spec
import os
from PyInstaller.utils.hooks import collect_submodules
ROOT = os.path.abspath(os.path.join(SPECPATH, '..'))
a = Analysis(
    [os.path.join(ROOT, 'app.py')],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, 'static'), 'static')],
    hiddenimports=['project_file','bill_book','pypdf','report_pdf','store','backup','importer','lan','sync','ledger_excel','segno','updates','attachments','saathi','saathi_words','saathi_ai','pages','pages_ai','budget_alerts','weekly_report','missing_vouchers','privacy','demo','anthropic','pystray._win32','PIL.Image','PIL.ImageOps','PIL.ImageDraw','PIL.JpegImagePlugin','PIL.PngImagePlugin','PIL.WebPImagePlugin','cryptography.hazmat.primitives.ciphers.aead','cryptography.hazmat.primitives.kdf.scrypt','cryptography.hazmat.primitives.asymmetric.ed25519'] + collect_submodules('reportlab.pdfbase') + collect_submodules('openpyxl') + collect_submodules('anthropic'),
    excludes=['tkinter', 'unittest', 'pydoc', 'test', 'numpy'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='KharchaBook',
          console=False, icon=os.path.join(ROOT, 'assets', 'diwan.ico'),
          version=os.path.join(SPECPATH, 'version_info.txt'), upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name='KharchaBook', upx=False)
