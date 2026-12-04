"""Windows desktop helpers with no app state: DPAPI-protected small secrets, Explorer,
the folder picker, display work areas and app-window placement flags."""
import os,sys,subprocess,base64
from pathlib import Path

def log(msg):   # replaced by app.log at start-up
 pass

# ---- small secrets (backup password) protected with Windows DPAPI (this user, this PC)
def protect(text):
 if os.name=='nt':
  try:
   import ctypes,ctypes.wintypes as w
   class BLOB(ctypes.Structure):_fields_=[('cbData',w.DWORD),('pbData',ctypes.POINTER(ctypes.c_char))]
   raw=text.encode('utf-8');inp=BLOB(len(raw),ctypes.cast(ctypes.create_string_buffer(raw,len(raw)),ctypes.POINTER(ctypes.c_char)));out=BLOB()
   if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(inp),None,None,None,None,0,ctypes.byref(out)):
    data=ctypes.string_at(out.pbData,out.cbData);ctypes.windll.kernel32.LocalFree(out.pbData)
    return 'dpapi:'+base64.b64encode(data).decode()
  except Exception as e:log(f'dpapi protect: {e!r}')
 return 'plain:'+base64.b64encode(text.encode('utf-8')).decode()
def unprotect(blob):
 if not blob:return None
 kind,_,data=blob.partition(':')
 try:raw=base64.b64decode(data)
 except Exception:return None
 if kind=='plain':return raw.decode('utf-8')
 if kind=='dpapi' and os.name=='nt':
  try:
   import ctypes,ctypes.wintypes as w
   class BLOB(ctypes.Structure):_fields_=[('cbData',w.DWORD),('pbData',ctypes.POINTER(ctypes.c_char))]
   inp=BLOB(len(raw),ctypes.cast(ctypes.create_string_buffer(raw,len(raw)),ctypes.POINTER(ctypes.c_char)));out=BLOB()
   if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(inp),None,None,None,None,0,ctypes.byref(out)):
    d=ctypes.string_at(out.pbData,out.cbData);ctypes.windll.kernel32.LocalFree(out.pbData);return d.decode('utf-8')
  except Exception as e:log(f'dpapi unprotect: {e!r}')
 return None

def reveal(path):
 path=Path(path)
 if os.name=='nt':subprocess.Popen(['explorer','/select,',str(path)] if path.is_file() else ['explorer',str(path)])
 elif sys.platform=='darwin':subprocess.Popen(['open','-R',str(path)])
 else:subprocess.Popen(['xdg-open',str(path if path.is_dir() else path.parent)])

def open_text(path):
 """Open a plain text file for the owner to edit (Notepad on Windows)."""
 path=Path(path)
 if os.name=='nt':subprocess.Popen(['notepad.exe',str(path)],creationflags=0x08000000)
 elif sys.platform=='darwin':subprocess.Popen(['open','-t',str(path)])
 else:subprocess.Popen(['xdg-open',str(path)])

def pick_folder(title):
 if os.name!='nt':return None
 ps=("Add-Type -AssemblyName System.Windows.Forms;$o=New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
     "$f=New-Object System.Windows.Forms.FolderBrowserDialog;$f.Description='"+title.replace("'","")+"';$f.ShowNewFolderButton=$true;"
     "if($f.ShowDialog($o) -eq 'OK'){[Console]::Out.Write($f.SelectedPath)}")
 try:
  r=subprocess.run(['powershell','-NoProfile','-STA','-ExecutionPolicy','Bypass','-Command',ps],capture_output=True,text=True,timeout=600,creationflags=0x08000000)
  return r.stdout.strip() or None
 except Exception as e:
  log(f'pick folder: {e!r}');return None

def monitors():
 """Work areas of connected displays as (left, top, right, bottom); [] when unknown."""
 if os.name!='nt':return []
 try:
  import ctypes,ctypes.wintypes as w
  out=[]
  class MI(ctypes.Structure):_fields_=[('cbSize',w.DWORD),('rcMonitor',w.RECT),('rcWork',w.RECT),('dwFlags',w.DWORD)]
  Proc=ctypes.WINFUNCTYPE(ctypes.c_int,w.HMONITOR,w.HDC,ctypes.POINTER(w.RECT),w.LPARAM)
  def cb(hm,hdc,rc,lp):
   mi=MI();mi.cbSize=ctypes.sizeof(MI)
   if ctypes.windll.user32.GetMonitorInfoW(hm,ctypes.byref(mi)):
    r=mi.rcWork;out.append((r.left,r.top,r.right,r.bottom))
   return 1
  ctypes.windll.user32.EnumDisplayMonitors(None,None,Proc(cb),0)
  return out
 except Exception as e:
  log(f'monitors: {e!r}');return []

def window_args(placement,mons):
 """Edge/Chrome app-window flags. First launch, invalid data, or a window that would land
 outside every connected display -> maximized on the primary screen (taskbar stays visible)."""
 if not placement or placement.get('maximized',True):return ['--start-maximized']
 try:x,y,wd,ht=int(placement['x']),int(placement['y']),int(placement['w']),int(placement['h'])
 except Exception:return ['--start-maximized']
 if wd<640 or ht<480:return ['--start-maximized']
 if mons:
  def visible(m):   # at least 120x80 px of the title-bar area must be on this display
   l,t,r,b=m;return min(x+wd,r)-max(x,l)>=120 and min(y+80,b)-max(y,t)>=40
  if not any(visible(m) for m in mons):return ['--start-maximized']
  big=max(mons,key=lambda m:(m[2]-m[0])*(m[3]-m[1]))
  wd=min(wd,big[2]-big[0]);ht=min(ht,big[3]-big[1])
 return [f'--window-position={x},{y}',f'--window-size={wd},{ht}']
