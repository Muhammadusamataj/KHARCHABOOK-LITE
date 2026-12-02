"""Optional phone access over the local Wi-Fi, protected by a passcode.

* Off by default. When on, a second listener is bound to this PC's LAN address; the
  desktop window keeps using 127.0.0.1, which never needs a passcode.
* Passcodes are stored as PBKDF2-SHA256 hashes (200k iterations, random salt).
* Sign-ins create an HttpOnly, SameSite=Strict session cookie. Only a hash of the
  session token is stored; each phone can be signed out from Settings.
* Repeated wrong passcodes lock that device out with growing delays.
"""
import hashlib,hmac,os,secrets,time,threading,datetime

ITER=200_000
def hash_pass(p,salt=None):
 salt=salt or secrets.token_hex(16)
 return {'salt':salt,'hash':hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),ITER).hex(),'iter':ITER}
def check_pass(p,rec):
 if not rec or not rec.get('hash'):return False
 h=hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(rec['salt']),int(rec.get('iter',ITER))).hex()
 return hmac.compare_digest(h,rec['hash'])
def tok_hash(t):return hashlib.sha256(t.encode()).hexdigest()

class Guard:
 def __init__(self,get,update):
  self.get=get;self.update=update;self.fails={};self.lock=threading.Lock();self._touch={}
 def cfg(self):return self.get().get('lan') or {}
 def validate_passcode(self,p):
  p=str(p or '')
  if len(p)<6:return 'Use at least 6 characters.'
  if len(p)>128:return 'Passcode is too long.'
  if p.isdigit() and len(set(p))==1:return 'Choose a passcode that is harder to guess.'
  if p in('123456','1234567','12345678','654321','password','qwerty'):return 'Choose a passcode that is harder to guess.'
  return None
 def set_passcode(self,p):
  err=self.validate_passcode(p)
  if err:return err
  rec=hash_pass(p)
  def f(s):
   l=dict(s.get('lan') or {});l['pass']=rec;l['sessions']=[];s['lan']=l   # changing the passcode signs out every phone
  self.update(f);return None
 def locked(self,ip):
  with self.lock:
   n,until=self.fails.get(ip,(0,0))
   return max(0,until-time.time())
 def login(self,ip,passcode,device):
  # Check and count the attempt in one locked step before the slow hash, so parallel guesses cannot all
  # pass the lockout check before the first failure is recorded. A correct passcode clears the count.
  with self.lock:
   n,until=self.fails.get(ip,(0,0))
   wait=until-time.time()
   if wait>0:return None,f'Too many attempts. Try again in {int(wait)+1} seconds.'
   if len(self.fails)>=2000 and ip not in self.fails:self.fails.clear()   # bounded memory
   n+=1
   self.fails[ip]=(n,time.time()+min(900,30*2**(n-5)) if n>=5 else 0)
  if not check_pass(str(passcode or ''),self.cfg().get('pass')):
   return None,'That passcode isn’t right.'
  with self.lock:self.fails.pop(ip,None)
  token=secrets.token_urlsafe(32);sid=secrets.token_hex(6)
  rec={'id':sid,'hash':tok_hash(token),'device':str(device or 'Phone')[:60],'created':datetime.datetime.now().isoformat(timespec='seconds'),'last_seen':datetime.datetime.now().isoformat(timespec='seconds'),'ip':ip}
  def f(s):
   l=dict(s.get('lan') or {});l['sessions']=(l.get('sessions') or [])[-19:]+[rec];s['lan']=l
  self.update(f);return token,None
 def session(self,token):
  if not token:return None
  h=tok_hash(token)
  for s in self.cfg().get('sessions') or []:
   if hmac.compare_digest(s['hash'],h):
    if self.expired(s):
     self.revoke(s['id']);return None
    now=time.time()
    if now-self._touch.get(s['id'],0)>300:
     self._touch[s['id']]=now
     def f(st):
      l=dict(st.get('lan') or {})
      for x in l.get('sessions') or []:
       if x['id']==s['id']:x['last_seen']=datetime.datetime.now().isoformat(timespec='seconds')
      st['lan']=l
     self.update(f)
    return s
  return None
 # Phone-browser access is plain HTTP on the LAN, so a captured kb_session cookie is reusable; keep its life short.
 IDLE_DAYS=7;MAX_DAYS=30
 def expired(self,s):
  """Sessions end after IDLE_DAYS without use, or MAX_DAYS after sign-in."""
  try:
   now=datetime.datetime.now()
   return (now-datetime.datetime.fromisoformat(s['last_seen'])).days>=self.IDLE_DAYS or (now-datetime.datetime.fromisoformat(s['created'])).days>=self.MAX_DAYS
  except Exception:return True
 def revoke(self,sid=None):
  def f(s):
   l=dict(s.get('lan') or {});l['sessions']=[x for x in l.get('sessions') or [] if sid and x['id']!=sid];s['lan']=l
  self.update(f)
 def public_sessions(self):
  return [{k:v for k,v in s.items() if k!='hash'} for s in self.cfg().get('sessions') or [] if not self.expired(s)]
