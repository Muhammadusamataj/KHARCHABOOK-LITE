"""Bill & receipt attachments (v2.3).

Storage model
  * Files live in an app-managed folder:  <data>/Attachments/<aa>/<sha256><ext>
    (content-addressed: the name is the SHA-256 of the bytes, so names never collide, a path
    can't be influenced by the uploaded file name, and the same bill attached twice is stored
    once).  The original upload path is never needed again.
  * Each attachment is a row in `attachments` with a permanent random id linked to its
    expense.  Removing an attachment is a soft delete (recoverable from Recently Deleted);
    rows are purged after PURGE_DAYS, and a file is deleted only when no row references it.
  * Files are written before their row is committed, and never removed while referenced, so
    a database snapshot taken at any moment only references files that exist (backups rely
    on this).
"""
import os,io,re,json,hashlib,shutil,threading,uuid,datetime,warnings,zipfile
from pathlib import Path
import store

STORE=None                      # set by app.setup():  <data>/Attachments
MAX_BYTES=25*1024*1024          # per file
MAX_PER_EXPENSE=30
MAX_PIXELS=60_000_000
PURGE_DAYS=30
THUMB=360
LOCK=threading.RLock()          # file-store maintenance vs. backups
TYPES={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp','application/pdf':'.pdf'}
EXT_OK={'.jpg','.jpeg','.png','.webp','.pdf'}
OFFICE_DOCUMENTS={
 '.docx':('application/vnd.openxmlformats-officedocument.wordprocessingml.document','word/document.xml'),
 '.xlsx':('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','xl/workbook.xml'),
 '.pptx':('application/vnd.openxmlformats-officedocument.presentationml.presentation','ppt/presentation.xml'),
}
TYPES.update({mime:ext for ext,(mime,_) in OFFICE_DOCUMENTS.items()})
SHA_RE=re.compile(r'^[0-9a-f]{64}$')

class AttachmentError(store.Invalid):pass

def sniff(head):
 """Real file type from the first bytes (never trust the extension or the browser)."""
 if head[:3]==b'\xff\xd8\xff':return 'image/jpeg'
 if head[:8]==b'\x89PNG\r\n\x1a\n':return 'image/png'
 if head[:4]==b'RIFF' and head[8:12]==b'WEBP':return 'image/webp'
 if head[:5]==b'%PDF-':return 'application/pdf'
 return None

def validate(path,name=''):
 """Check size, real type and content. Returns dict(mime, ext, width, height)."""
 path=Path(path);size=path.stat().st_size
 if size<=0:raise AttachmentError('This file is empty.')
 if size>MAX_BYTES:raise AttachmentError(f'This file is too large ({size//1048576} MB). The limit is {MAX_BYTES//1048576} MB per file — try a compressed photo.')
 ext=Path(name or '').suffix.lower()
 with open(path,'rb') as f:head=f.read(16)
 mime=sniff(head)
 if not mime:
  if ext in('.heic','.heif'):raise AttachmentError('iPhone HEIC photos aren’t supported yet. In the camera settings choose “Most Compatible”, or use Take Photo here.')
  raise AttachmentError('Only JPG, PNG, WEBP photos and PDF files can be attached.')
 if ext and ext not in EXT_OK:raise AttachmentError('Only JPG, PNG, WEBP photos and PDF files can be attached.')
 w=h=None
 if mime=='application/pdf':
  with open(path,'rb') as f:
   f.seek(max(0,size-4096));tail=f.read()
  if b'%%EOF' not in tail:raise AttachmentError('This PDF is incomplete or damaged.')
  with open(path,'rb') as f:data=f.read(min(size,MAX_BYTES))
  if re.search(rb'/Launch\b|/JavaScript\b|/JS\s*[(<]',data):raise AttachmentError('This PDF contains active content (scripts or launch actions), so it wasn’t attached for safety. Print it to PDF again and attach that copy.')
 else:
  from PIL import Image
  Image.MAX_IMAGE_PIXELS=MAX_PIXELS
  try:
   with warnings.catch_warnings():
    warnings.simplefilter('error',Image.DecompressionBombWarning)
    with Image.open(path) as im:
     fmt=(im.format or '').upper();w,h=im.size
     im.verify()
    with Image.open(path) as im:im.load()          # full decode: catches truncated/corrupt files
  except (Image.DecompressionBombError,Image.DecompressionBombWarning):raise AttachmentError('This image is far too large to attach.')
  except Exception:raise AttachmentError('This image is damaged or not a real picture.')
  if {'image/jpeg':'JPEG','image/png':'PNG','image/webp':'WEBP'}[mime]!=fmt:raise AttachmentError('This file’s content doesn’t match its type.')
 return {'mime':mime,'ext':TYPES[mime],'width':w,'height':h,'size':size}

def validate_document(path,name):
 ext=Path(name or '').suffix.lower()
 if ext not in OFFICE_DOCUMENTS:return validate(path,name)
 size=Path(path).stat().st_size
 if not 0<size<=MAX_BYTES:raise AttachmentError('Supporting documents must be between 1 byte and 25 MB.')
 mime,part=OFFICE_DOCUMENTS[ext]
 try:
  with zipfile.ZipFile(path) as z:
   names=z.namelist()
   if '[Content_Types].xml' not in names or part not in names or any(n.replace('\\','/').casefold()=='vbaproject.bin' or n.replace('\\','/').casefold().endswith('/vbaproject.bin') for n in names):
    raise AttachmentError('Choose a valid Office document without macros.')
 except zipfile.BadZipFile as e:raise AttachmentError('This Office document is damaged or not the stated file type.') from e
 return {'mime':mime,'ext':ext,'width':None,'height':None,'size':size}

def file_path(sha,ext,root=None):
 if not SHA_RE.match(sha or '') or ext not in TYPES.values():raise AttachmentError('Invalid attachment reference.')
 return Path(root or STORE)/sha[:2]/(sha+ext)

def sha256_file(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

def put_file(src,ext,root=None,expect_sha=None):
 """Copy a file into the store (atomic, fsync'd, verified). Returns (sha, size). Existing
 identical content is reused."""
 sha=expect_sha or sha256_file(src)
 dest=file_path(sha,ext,root);dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists() and dest.stat().st_size==Path(src).stat().st_size and sha256_file(dest)==sha:return sha,dest.stat().st_size
 free=shutil.disk_usage(dest.parent).free
 if free<Path(src).stat().st_size+20_000_000:raise AttachmentError('Not enough free disk space to store this file.')
 part=dest.with_name(dest.name+'.'+uuid.uuid4().hex[:6]+'.part')
 try:
  with open(src,'rb') as fi,open(part,'wb') as fo:
   shutil.copyfileobj(fi,fo,1<<20);fo.flush();os.fsync(fo.fileno())
  if sha256_file(part)!=sha:raise AttachmentError('The file changed while it was being saved. Please try again.')
  os.replace(part,dest)
 finally:
  if part.exists():part.unlink()
 return sha,dest.stat().st_size

def clean_name(name,ext):
 base=Path(str(name or '')).name
 base=re.sub(r'[\x00-\x1f<>:"/\\|?*]+',' ',base).strip(' .')[:120] or 'Receipt'
 stem=Path(base).stem or 'Receipt'
 return stem+('.jpg' if ext=='.jpg' else ext)

def public(r):
 r=dict(r)
 return {k:r.get(k) for k in('id','expense_id','name','mime','size','width','height','created_at','deleted_at','source','sha256')}

def list_for(c,expense_id,include_deleted=False):
 q='SELECT * FROM attachments WHERE expense_id=?'+('' if include_deleted else ' AND deleted_at IS NULL')+' ORDER BY created_at,rowid'
 return [public(r) for r in c.execute(q,(expense_id,))]

def counts(c,expense_ids=None):
 return {r[0]:r[1] for r in c.execute('SELECT expense_id,count(*) FROM attachments WHERE deleted_at IS NULL GROUP BY expense_id')}

def get(c,aid,include_deleted=False):
 r=c.execute('SELECT * FROM attachments WHERE id=?'+('' if include_deleted else ' AND deleted_at IS NULL'),(aid,)).fetchone()
 return dict(r) if r else None

def create_reference(c,owner_id,src,name,source='desktop',batch=None,info=None,aid=None):
 """Create immutable attachment metadata for a validated expense/document owner."""
 info=info or validate(src,name)
 sha,size=put_file(src,info["ext"])
 aid=aid or uuid.uuid4().hex;nm=clean_name(name,info['ext'])
 c.execute('INSERT INTO attachments(id,expense_id,sha256,ext,name,mime,size,width,height,created_at,source,batch) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
           (aid,owner_id,sha,info['ext'],nm,info['mime'],size,info['width'],info['height'],store.now(),source,batch))
 return public(get(c,aid))

def add(c,expense_id,src,name,source='desktop',batch=None,info=None,aid=None):
 """Validate + store + link. The caller commits."""
 x=store.get_expense(c,expense_id)
 if not x:raise KeyError('This entry no longer exists.')
 n=c.execute('SELECT count(*) FROM attachments WHERE expense_id=? AND deleted_at IS NULL',(expense_id,)).fetchone()[0]
 if n>=MAX_PER_EXPENSE:raise AttachmentError(f'An entry can have up to {MAX_PER_EXPENSE} attachments.')
 a=create_reference(c,expense_id,src,name,source,batch,info,aid)
 store.hist(c,'create','attachment',a['id'],x['ledger_id'],f"Receipt “{a['name']}” attached to {x['description'][:60]}",after={'id':a['id'],'expense_id':expense_id,'name':a['name']},batch=batch,source=source)
 return a

def remove(c,aid,source='desktop',batch=None):
 a=get(c,aid)
 if not a:raise KeyError('This attachment was already removed.')
 if a['expense_id'].startswith('document:'):raise AttachmentError('Remove this supporting document in Project File; its original is retained for History and backups.')
 c.execute('UPDATE attachments SET deleted_at=? WHERE id=?',(store.now(),aid))
 x=store.get_expense(c,a['expense_id'])
 store.hist(c,'delete','attachment',aid,(x or {}).get('ledger_id'),f"Receipt “{a['name']}” removed"+(f" from {x['description'][:60]}" if x else ''),before=public(a),batch=batch,source=source)
 return True

def restore(c,aid,source='desktop'):
 a=get(c,aid,True)
 if not a:raise store.Invalid('This receipt can no longer be recovered.')
 if not a['deleted_at']:raise store.Invalid('This receipt is already attached.')
 if not store.get_expense(c,a['expense_id']):raise store.Invalid('Restore its entry first.')
 c.execute('UPDATE attachments SET deleted_at=NULL WHERE id=?',(aid,))
 x=store.get_expense(c,a['expense_id'])
 store.hist(c,'restore','attachment',aid,x['ledger_id'],f"Receipt “{a['name']}” restored",after=public(a),source=source)
 return {'ledger_id':x['ledger_id'],'id':x['id']}

def thumb_path(sha,root=None):
 return Path(root or STORE)/'.thumbs'/(sha+'.jpg')

def thumbnail(a):
 """Small JPEG preview for images (cached, regenerated if missing)."""
 if not a['mime'].startswith('image/'):return None
 t=thumb_path(a['sha256'])
 if t.exists():return t
 src=file_path(a['sha256'],a['ext'])
 if not src.exists():return None
 from PIL import Image,ImageOps
 Image.MAX_IMAGE_PIXELS=MAX_PIXELS
 t.parent.mkdir(parents=True,exist_ok=True)
 with Image.open(src) as im:
  im=ImageOps.exif_transpose(im);im.thumbnail((THUMB,THUMB))
  if im.mode not in('RGB','L'):
   bg=Image.new('RGB',im.size,(255,255,255))
   if im.mode in('RGBA','LA','P'):
    im=im.convert('RGBA');bg.paste(im,mask=im.split()[-1])
   im=bg
  part=t.with_name(f'{t.name}.{uuid.uuid4().hex[:6]}.part')
  try:
   im.save(part,'JPEG',quality=82,optimize=True);os.replace(part,t)
  finally:
   part.unlink(missing_ok=True)
 return t

def referenced(c):
 """Every stored file the database refers to (including recoverable removals)."""
 if not has_table(c):return []
 return [dict(r) for r in c.execute('SELECT sha256,ext,max(size) size FROM attachments GROUP BY sha256,ext')]

def has_table(c):
 return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='attachments'").fetchone())

def check(c,root=None,deep=False):
 """Find referenced files that are missing (or, with deep=True, damaged)."""
 bad=[]
 for r in c.execute('SELECT * FROM attachments ORDER BY created_at'):
  p=file_path(r['sha256'],r['ext'],root)
  if not p.exists():bad.append({**public(r),'problem':'missing'})
  elif p.stat().st_size!=r['size']:bad.append({**public(r),'problem':'damaged'})
  elif deep and sha256_file(p)!=r['sha256']:bad.append({**public(r),'problem':'damaged'})
 return bad

def forget_broken(c,ids,source='desktop'):
 """Remove attachment records whose file is missing/damaged (so backups can run again)."""
 n=0
 for b in check(c,deep=True):
  if b['id'] in ids:
   x=store.get_expense(c,b['expense_id'])
   c.execute('DELETE FROM attachments WHERE id=?',(b['id'],))
   store.hist(c,'delete','attachment-record',b['id'],(x or {}).get('ledger_id'),f"Missing receipt file “{b['name']}” removed from the list",before=b,source=source);n+=1
 return n

def maintenance(c,root=None):
 """Purge removals older than PURGE_DAYS, then delete files nothing refers to. Runs at
 start-up (under LOCK, never during a backup)."""
 root=Path(root or STORE)
 cutoff=(datetime.datetime.now()-datetime.timedelta(days=PURGE_DAYS)).isoformat(timespec='seconds')
 purged=c.execute('DELETE FROM attachments WHERE deleted_at IS NOT NULL AND deleted_at<?',(cutoff,)).rowcount
 c.commit()   # commit row removals before unlinking physical files so a rollback can never orphan DB rows
 keep={(r['sha256']+r['ext']) for r in referenced(c)}
 removed=0;old=datetime.datetime.now().timestamp()-2*86400
 with LOCK:
  for p in root.glob('??/*'):
   if p.name.endswith('.part'):
    if p.stat().st_mtime<old:p.unlink(missing_ok=True)
    continue
   if p.name not in keep and p.stat().st_mtime<old:
    p.unlink(missing_ok=True);thumb_path(p.stem,root).unlink(missing_ok=True);removed+=1
 return {'purged':purged,'files_removed':removed}

def stats(c):
 r=c.execute('SELECT count(*),coalesce(sum(size),0) FROM attachments WHERE deleted_at IS NULL').fetchone()
 f=c.execute('SELECT count(*),coalesce(sum(s),0) FROM (SELECT max(size) s FROM attachments GROUP BY sha256)').fetchone()
 return {'attachments':r[0],'bytes':r[1],'files':f[0],'stored_bytes':f[1]}
