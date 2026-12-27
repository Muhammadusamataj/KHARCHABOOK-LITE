"""KharchaBook Lite - professional PDF expense statement (ReportLab).

Typeset like a premium financial statement: one typeface (Inter, SIL OFL),
quiet hierarchy, hairline rules, tabular figures and generous white space.
"""
import io,os,re,datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor,white
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_RIGHT,TA_LEFT
from reportlab.platypus import (BaseDocTemplate,PageTemplate,Frame,Paragraph,Table,TableStyle,Spacer,Flowable,KeepTogether)
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

INK=HexColor('#1d1d1f');INK2=HexColor('#424245');MUTED=HexColor('#86868b');RULE=HexColor('#d2d2d7');HAIR=HexColor('#ebebef')
ACCENT=HexColor('#0b7a75');ACCENT_SOFT=HexColor('#e3f1ef');RED=HexColor('#b4232c');TINT=HexColor('#f5f5f7')

F={'r':'Helvetica','m':'Helvetica','s':'Helvetica-Bold','b':'Helvetica-Bold'}
def _fonts(fontdir):
 global F
 try:
  names={'r':'Inter-Regular','m':'Inter-Medium','s':'Inter-SemiBold','b':'Inter-Bold'}
  for k,n in names.items():
   if n not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont(n,os.path.join(fontdir,n+'.ttf')))
  F=names
 except Exception:
  F={'r':'Helvetica','m':'Helvetica','s':'Helvetica-Bold','b':'Helvetica-Bold'}

def money(n,sign=False):
 n=int(n or 0);s=f'{abs(n):,}'
 return ('−' if n<0 else '')+s

def dlong(s):
 d=datetime.date.fromisoformat(s);return d.strftime('%d %b %Y').lstrip('0')
def dshort(s):
 d=datetime.date.fromisoformat(s);return d.strftime('%d/%m/%Y')
def esc(s):return str(s or '').replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')

class ShareBar(Flowable):
 def __init__(self,frac,width=34*mm,height=3.2):
  super().__init__();self.frac=max(0,min(1,frac));self.width=width;self.height=height
 def wrap(self,aw,ah):return self.width,self.height
 def draw(self):
  c=self.canv;r=self.height/2
  c.setFillColor(HAIR);c.roundRect(0,0,self.width,self.height,r,stroke=0,fill=1)
  if self.frac>0:
   c.setFillColor(ACCENT);c.roundRect(0,0,max(self.height,self.width*self.frac),self.height,r,stroke=0,fill=1)

class Rule(Flowable):
 def __init__(self,color=RULE,width=0.5,space=0):
  super().__init__();self.color=color;self.lw=width;self.space=space
 def wrap(self,aw,ah):self.aw=aw;return aw,self.lw+self.space
 def draw(self):
  self.canv.setStrokeColor(self.color);self.canv.setLineWidth(self.lw);self.canv.line(0,self.space/2,self.aw,self.space/2)

def numbered_canvas(meta):
 class NumberedCanvas(rl_canvas.Canvas):
  def __init__(self,*a,**k):
   super().__init__(*a,**k);self._saved=[]
  def showPage(self):
   self._saved.append(dict(self.__dict__));self._startPage()
  def save(self):
   n=len(self._saved)
   for st in self._saved:
    self.__dict__.update(st);self._chrome(n);super().showPage()
   super().save()
  def _chrome(self,total):
   W,H=A4;L=20*mm;R=W-20*mm
   page=self._pageNumber
   self.setStrokeColor(HAIR);self.setLineWidth(0.5);self.line(L,15*mm,R,15*mm)
   self.setFont(F['r'],7.2);self.setFillColor(MUTED)
   self.drawString(L,10.5*mm,f"{meta['brand']}  ·  {meta['name']}  ·  Generated {meta['issued']}")
   if meta.get('sample'):
    self.saveState();self.setFillColor(HexColor('#b4232c'));self.setFillAlpha(0.08);self.setFont(F['b'],64)
    self.translate(W/2,H/2);self.rotate(35);self.drawCentredString(0,0,'SAMPLE DATA');self.restoreState()
   self.drawRightString(R,10.5*mm,f'Page {page} of {total}')
   if page>1:
    self.setFont(F['s'],7.6);self.setFillColor(INK);self.drawString(L,H-13*mm,meta['name'])
    self.setFont(F['r'],7.6);self.setFillColor(MUTED);self.drawRightString(R,H-13*mm,'Expense Statement  ·  '+meta['period'])
    self.setStrokeColor(HAIR);self.line(L,H-15.5*mm,R,H-15.5*mm)
 return NumberedCanvas

def pdf_pages(b):return len(re.findall(rb'/Type\s*/Page[^s]',b))

def build(ledger,items,dfrom=None,dto=None,fontdir='fonts',brand=None,options=None):
 if (options or {}).get('mode')=='summary' and '_level' not in options:
  # The executive summary must fit on one page whatever the data: drop rows until it does.
  for lvl in range(4):
   b=build(ledger,items,dfrom,dto,fontdir,brand,{**options,'_level':lvl})
   if pdf_pages(b)==1:return b
  return b
 _fonts(fontdir)
 brand=brand or {};options={'summary':True,'vouchers':False,'signatures':True,'mode':'full','notes':'','_level':0,**(options or {})}
 rc=(lambda x:(f" <font size='6.8' color='#0b7a75'>· {int(x['att'])} receipt{'s' if int(x['att'])>1 else ''}</font>" if x.get('att') else '')) if options.get('receipts') else (lambda x:'')
 LV=int(options['_level']);NCAT=(6,5,4,3)[LV];NMON=(6,5,4,3)[LV];NTOP=(5,4,3,2)[LV]
 sample=bool(ledger.get('is_sample'))
 isplot=ledger['type']=='plot'
 sg=lambda x:x['amount'] if x['direction']=='expense' else -x['amount']
 opening=int(ledger.get('opening') or 0)
 before=[x for x in items if dfrom and x['date']<dfrom]
 period=[x for x in items if (not dfrom or x['date']>=dfrom) and (not dto or x['date']<=dto)]
 filtered=bool(dfrom or dto)
 bf=opening+sum(sg(x) for x in before)
 match=str(options.get('match') or '')
 creation_filter=bool(options.get('created_filter'))
 direction_filter=str(options.get('direction_filter') or '')
 matching=bool(match or creation_filter or direction_filter)
 if matching:
  # Filtered statement: only the matching entries; no opening or brought-forward balance, the
  # balance column is the running total of the matches (same as the app's "Filtered total").
  import store as _store
  m=_store.search_matcher(match);period=[x for x in period if m(x)];before=[];bf=0;filtered=True
 spent=sum(sg(x) for x in period if x['direction']=='expense')
 adjust=sum(x['amount'] for x in period if x['direction']=='adjustment')
 net=spent-adjust;closing=bf+net
 today=datetime.date.today()
 if period:
  p0=dfrom or period[0]['date'];p1=dto or period[-1]['date']
 else:
  p0=dfrom or today.isoformat();p1=dto or today.isoformat()
 period_plain=f'{dlong(p0)} – {dlong(p1)}'+(f' · entries matching “{match[:40]}”' if match else '')+(' · filtered by entry creation date' if creation_filter else '')+(' · '+direction_filter+' entries' if direction_filter else '')
 period_txt=f'{dlong(p0)} – {dlong(p1)}'+(f' · entries matching “{esc(match[:40])}”' if match else '')+(' · filtered by entry creation date' if creation_filter else '')+(' · '+esc(direction_filter)+' entries' if direction_filter else '')
 meta_info={'name':ledger['name'],'issued':dlong(today.isoformat()),'period':period_plain,'sample':sample,'brand':brand.get('name') or 'Diwan-e-Hisaab'}

 st=lambda name,**k:ParagraphStyle(name,**{'fontName':F['r'],'fontSize':8.6,'leading':11.4,'textColor':INK,**k})
 S={'eyebrow':st('eb',fontName=F['s'],fontSize=7.4,leading=9,textColor=ACCENT),
    'title':st('t',fontName=F['s'],fontSize=23,leading=27,textColor=INK),
    'sub':st('s',fontSize=9.4,leading=13,textColor=MUTED),
    'h2':st('h2',fontName=F['s'],fontSize=10.5,leading=14,textColor=INK),
    'label':st('l',fontName=F['m'],fontSize=6.9,leading=9,textColor=MUTED),
    'fig':st('f',fontName=F['s'],fontSize=14.5,leading=18,textColor=INK),
    'figA':st('fa',fontName=F['s'],fontSize=14.5,leading=18,textColor=ACCENT),
    'th':st('th',fontName=F['m'],fontSize=6.9,leading=9,textColor=MUTED),
    'thR':st('thr',fontName=F['m'],fontSize=6.9,leading=9,textColor=MUTED,alignment=TA_RIGHT),
    'td':st('td'),'tdM':st('tdm',textColor=INK2),'tdS':st('tdsm',fontSize=7.8,textColor=MUTED),
    'tdR':st('tdr',alignment=TA_RIGHT),'tdRB':st('tdrb',fontName=F['s'],alignment=TA_RIGHT),
    'tdRed':st('tdred',alignment=TA_RIGHT,textColor=RED),
    'tot':st('tot',fontName=F['s'],fontSize=9.4),'totR':st('totr',fontName=F['s'],fontSize=9.4,alignment=TA_RIGHT),
    'note':st('n',fontSize=7.6,leading=10.5,textColor=MUTED)}
 P=Paragraph
 W,H=A4;L=20*mm;CW=W-40*mm
 buf=io.BytesIO()
 doc=BaseDocTemplate(buf,pagesize=A4,leftMargin=L,rightMargin=L,topMargin=22*mm,bottomMargin=22*mm,
   title=f"{ledger['name']} — {'Expense Summary' if options['mode']=='summary' else 'Expense Statement'}",author=brand.get('name') or 'Diwan-e-Hisaab',subject='Expense Statement',creator='Diwan-e-Hisaab')
 doc.addPageTemplates([PageTemplate(id='p',frames=[Frame(L,22*mm,CW,H-44*mm,id='f',leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)])])
 E=[]
 # -- masthead
 left=[]
 if brand.get('logo'):
  try:
   from reportlab.platypus import Image as RLImage
   from reportlab.lib.utils import ImageReader
   import base64
   blob=base64.b64decode(brand['logo']);iw,ih=ImageReader(io.BytesIO(blob)).getSize();h=12*mm;w=min(55*mm,h*iw/ih)
   im=RLImage(io.BytesIO(blob),width=w,height=w*ih/iw);im.hAlign='LEFT';left.append(im);left.append(Spacer(1,2))
  except Exception:pass
 if brand.get('name'):left.append(P(esc(brand['name']),st('bn',fontName=F['s'],fontSize=11,leading=14)))
 if brand.get('details'):left.append(P(esc(brand['details']),st('bd',fontSize=7.6,leading=10,textColor=MUTED)))
 if not left:left=[P('<font color="#0b7a75">●</font>&nbsp;&nbsp;Diwan-e-Hisaab',st('wm',fontName=F['s'],fontSize=10.5,leading=13))]
 mast=Table([[left,P('SAMPLE DATA — NOT REAL RECORDS' if sample else ('EXPENSE SUMMARY' if options['mode']=='summary' else 'EXPENSE STATEMENT'),st('es',fontName=F['s'],fontSize=7.4,leading=13,textColor=RED if sample else MUTED,alignment=TA_RIGHT))]],colWidths=[CW*0.62,CW*0.38])
 mast.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0),('TOPPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),7),('VALIGN',(0,0),(-1,-1),'BOTTOM'),('LINEBELOW',(0,0),(-1,0),0.6,INK)]))
 E.append(mast)
 if brand.get('header'):E+=[Spacer(1,3),P(esc(brand['header']),st('hd',fontSize=7.6,leading=10,textColor=MUTED))]
 SUM=options['mode']=='summary'
 E.append(Spacer(1,(7 if SUM else 13 if not brand.get('header') else 10)*mm))
 E.append(P('PROJECT REGISTER' if isplot else 'GENERAL REGISTER',S['eyebrow']));E.append(Spacer(1,4))
 E.append(P(esc(ledger['name']),S['title']))
 if ledger.get('address'):E.append(P(esc(ledger['address']),S['sub']))
 E.append(Spacer(1,(5 if SUM else 7)*mm))
 # -- meta row
 metarow=[[P('STATEMENT PERIOD',S['label']),P('DATE ISSUED',S['label']),P('CURRENCY',S['label']),P('ENTRIES',S['label'])],
          [P(period_txt,S['td']),P(dlong(today.isoformat()),S['td']),P('Pakistani Rupee (PKR)',S['td']),P(str(len(period)),S['td'])]]
 t=Table(metarow,colWidths=[CW*0.34,CW*0.22,CW*0.26,CW*0.18])
 t.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),1.5),('BOTTOMPADDING',(0,0),(-1,-1),1.5)]))
 E+=[t,Spacer(1,(5 if SUM else 8)*mm)]
 # -- summary figures
 lab_open=('Search' if match else 'Filter' if (creation_filter or direction_filter) else 'Brought forward' if filtered and dfrom else ('Plot purchase price' if isplot else 'Opening balance'))
 lab_close=('Total of matching entries' if matching else 'Closing balance' if filtered else ('Total project cost' if isplot else 'Total expenses'))
 first_val=('“'+esc(match[:28])+'”',False) if match else ('Entry creation date',False) if creation_filter else (esc(direction_filter.title()+' only'),False) if direction_filter else (money(bf),True)
 cells=[(lab_open,first_val[0],first_val[1]),('Expenses',money(spent),True)]
 if adjust:cells.append(('Adjustments','−'+money(adjust),True))
 cells.append((lab_close,money(closing),True))
 n=len(cells);cw=CW/n
 fig=Table([[P(a.upper(),S['label']) for a,_,_ in cells],
            [P(('Rs ' if is_m else '')+b,S['figA'] if i==n-1 else S['fig']) for i,(_,b,is_m) in enumerate(cells)]],colWidths=[cw]*n)
 fs=[('LEFTPADDING',(0,0),(-1,-1),9),('RIGHTPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,0),9),('BOTTOMPADDING',(0,1),(-1,1),10),('TOPPADDING',(0,1),(-1,1),3),
     ('BACKGROUND',(0,0),(-1,-1),TINT),('BACKGROUND',(n-1,0),(n-1,-1),ACCENT_SOFT),('LINEAFTER',(0,0),(n-2,-1),0.75,white)]
 fig.setStyle(TableStyle(fs));fig.hAlign='LEFT'
 E+=[fig,Spacer(1,7*mm if options['mode']=='summary' else 10*mm)]
 # -- category summary
 cats={}
 for x in period:
  c=cats.setdefault(x['category'] or 'Other',[0,0]);c[0]+=sg(x);c[1]+=1
 ordered=sorted(cats.items(),key=lambda kv:-kv[1][0])
 if options['mode']=='summary' and len(ordered)>NCAT+1:   # one page: top N + the rest combined
  rest=ordered[NCAT:];ordered=ordered[:NCAT]+[('Other categories ('+str(len(rest))+')',[sum(v[0] for _,v in rest),sum(v[1] for _,v in rest)])]
 if ordered and options['summary']:
  base=max(1,sum(max(0,v[0]) for _,v in ordered))
  data=[[P('CATEGORY',S['th']),P('ENTRIES',S['thR']),P('AMOUNT (PKR)',S['thR']),P('SHARE',S['thR']),'']]
  for k,(amt,cnt) in ordered:
   share=max(0,amt)/base
   data.append([P(esc(k),S['td']),P(str(cnt),S['tdR']),P(money(amt),S['tdR']),P(f'{share*100:.1f}%',S['tdR']),ShareBar(share,width=CW*0.21-10)])
  data.append([P('Total',S['tot']),P(str(sum(v[1] for _,v in ordered)),S['totR']),P(money(net),S['totR']),P('100%',S['totR']),''])
  cw=[CW*0.38,CW*0.11,CW*0.19,CW*0.11,CW*0.21]
  ct=Table(data,colWidths=cw,repeatRows=1)
  ct.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(1,0),(3,-1),8),('LEFTPADDING',(4,0),(4,-1),10),
   ('TOPPADDING',(0,0),(-1,-1),4.2),('BOTTOMPADDING',(0,0),(-1,-1),4.2),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
   ('LINEBELOW',(0,0),(-1,0),0.6,INK),('LINEBELOW',(0,1),(-1,-3),0.4,HAIR),('LINEABOVE',(0,-1),(-1,-1),0.6,INK),('TOPPADDING',(0,-1),(-1,-1),6)]))
  E+=[KeepTogether([P('Summary by category',S['h2']),Spacer(1,4*mm),ct]),Spacer(1,6*mm if options['mode']=='summary' else 10*mm)]
 if options['mode']=='summary':
  return _finish_summary(doc,E,S,P,st,CW,period,sg,bf,net,closing,lab_close,isplot,opening,dfrom,brand,{**options,'_nmon':NMON,'_ntop':NTOP},meta_info)
 # -- transactions
 E.append(P('Transactions',S['h2']));E.append(Spacer(1,4*mm))
 if isplot:
  head=['DATE','VOUCHER','DESCRIPTION','CATEGORY','QTY','AMOUNT','BALANCE'];cw=[CW*0.12,CW*0.09,CW*0.32,CW*0.15,CW*0.07,CW*0.12,CW*0.13]
 else:
  head=['DATE','DESCRIPTION','CATEGORY','AMOUNT','BALANCE'];cw=[CW*0.13,CW*0.45,CW*0.16,CW*0.12,CW*0.14]
 right={'QTY','AMOUNT','BALANCE'}
 data=[[P(h,S['thR'] if h in right else S['th']) for h in head]]
 styles=[]
 bal=bf
 openlabel=('Brought forward' if dfrom else ('Plot purchase (opening)' if isplot else 'Opening balance'))
 if not matching and (bf or isplot and opening):
  row=[P(dshort(p0),S['tdM'])]+([P('',S['td'])] if isplot else [])+[P(f'<i>{openlabel}</i>',S['tdM']),P('',S['td'])]+([P('',S['td'])] if isplot else [])+[P('',S['td']),P(money(bf),S['tdRB'])]
  data.append(row);styles.append(('BACKGROUND',(0,1),(-1,1),TINT))
 group_v=options['vouchers'] and isplot
 grp={'key':None,'sum':0,'n':0,'start':None}
 def close_group():
  if group_v and grp['key'] and grp['key'][1] and grp['n']>1:
   if grp['n']<=14:styles.append(('NOSPLIT',(0,grp['start']),(-1,len(data))))   # keep a voucher's lines on one page
   data.append([P('',S['td']),P('',S['td']),P(f"<i>Voucher {esc(grp['key'][1])} total · {grp['n']} items</i>",S['tdS']),P('',S['td']),P('',S['td']),P(money(grp['sum']),S['tdRB']),P('',S['td'])])
   styles.append(('LINEBELOW',(0,len(data)-1),(-1,len(data)-1),0.5,RULE))
 for x in period:
  key=(x['date'],x.get('voucher') or '')
  if key!=grp['key']:
   close_group();grp.update(key=key,sum=0,n=0,start=len(data))
  grp['sum']+=sg(x);grp['n']+=1
  bal+=sg(x);adj=x['direction']=='adjustment'
  amt=P(('−' if adj else '')+money(x['amount']),S['tdRed'] if adj else S['tdR'])
  q=x.get('qty') or 1;q=int(q) if float(q).is_integer() else q
  discount=x.get('discount')
  detail=esc(x['description'])+rc(x)
  if discount:
   detail+="<br/><font size='6.8' color='#666666'>Gross "+money(discount['gross'])+" · Discount "+money(discount['discount'])+" · Net "+money(discount['net'])+"</font>"
  if isplot:
   row=[P(dshort(x['date']),S['tdM']),P(esc(x.get('voucher')) or '—',S['tdM']),P(detail,S['td']),P(esc(x['category'])+(' · '+esc(x['subcategory']) if x.get('subcategory') else ''),S['tdS']),P(f'{q:,}',S['tdR']),amt,P(money(bal),S['tdRB'])]
  else:
   row=[P(dshort(x['date']),S['tdM']),P(detail,S['td']),P(esc(x['category'])+(' · '+esc(x['subcategory']) if x.get('subcategory') else ''),S['tdS']),amt,P(money(bal),S['tdRB'])]
  data.append(row)
 close_group()
 if not period:
  data.append([P('No transactions in this period.',S['tdS'])]+['']*(len(head)-1));styles.append(('SPAN',(0,len(data)-1),(-1,len(data)-1)))
 tot=[P(lab_close,S['tot'])]+['']*(len(head)-3)+[P(money(net),S['totR']),P(money(closing),S['totR'])]
 data.append(tot)
 tt=Table(data,colWidths=cw,repeatRows=1)
 tt.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),3),('RIGHTPADDING',(0,0),(-1,-1),3),('LEFTPADDING',(0,0),(0,-1),0),('RIGHTPADDING',(-1,0),(-1,-1),0),
  ('TOPPADDING',(0,0),(-1,-1),4.4),('BOTTOMPADDING',(0,0),(-1,-1),4.4),('VALIGN',(0,0),(-1,-1),'TOP'),
  ('LINEBELOW',(0,0),(-1,0),0.6,INK),('LINEBELOW',(0,1),(-1,-3),0.4,HAIR),('LINEABOVE',(0,-1),(-1,-1),0.6,INK),('LINEBELOW',(0,-1),(-1,-1),0.6,INK),
  ('TOPPADDING',(0,-1),(-1,-1),7),('BOTTOMPADDING',(0,-1),(-1,-1),7),('SPAN',(0,-1),(len(head)-3,-1)),
  ('NOSPLIT',(0,max(1,len(data)-3)),(-1,-1))]+styles))   # the total row never sits alone on a new page
 E.append(tt)
 # -- closing notes and sign-off
 E.append(Spacer(1,9*mm))
 notes=('Amounts in Pakistani Rupees. Balance is cumulative and includes the current row. '
        +('The plot purchase price is carried as the opening amount of this register. ' if isplot and opening else '')
        +('Brought forward includes all entries dated before the statement period. ' if dfrom else ''))
 if brand.get('footer'):notes+=' '+esc(brand['footer'])
 if options.get('notes'):E+=[KeepTogether([P('Notes',S['h2']),Spacer(1,2*mm),P(esc(options['notes']).replace('\n','<br/>'),st('rn',fontSize=8.8,leading=12.5,textColor=INK2))]),Spacer(1,7*mm)]
 if options['signatures']:
  pb='PREPARED BY'+(' · '+esc(brand['prepared_by']).upper() if brand.get('prepared_by') else '');ab='APPROVED BY'+(' · '+esc(brand['approved_by']).upper() if brand.get('approved_by') else '')
  sign=Table([[P(notes,S['note']),'',''],['','',''],[P(pb,S['label']),'',P(ab,S['label'])]],colWidths=[CW*0.42,CW*0.16,CW*0.42],rowHeights=[None,16*mm,None])
  sign.setStyle(TableStyle([('SPAN',(0,0),(-1,0)),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0),('LINEABOVE',(0,2),(0,2),0.5,INK2),('LINEABOVE',(2,2),(2,2),0.5,INK2),('TOPPADDING',(0,2),(-1,2),5)]))
  E.append(KeepTogether([sign]))
 else:E.append(P(notes,S['note']))
 doc.build(E,canvasmaker=numbered_canvas(meta_info))
 return buf.getvalue()


def _finish_summary(doc,E,S,P,st,CW,period,sg,bf,net,closing,lab_close,isplot,opening,dfrom,brand,options,meta_info):
 """One-page executive summary: headline figures and category summary (above), then
 spending by month beside the largest expenses, notes and sign-off."""
 import collections
 months=collections.OrderedDict()
 for x in period:months[x['date'][:7]]=months.get(x['date'][:7],0)+sg(x)
 rows=list(months.items())[-options['_nmon']:];half=CW*0.48;gut=CW*0.04;iw=half-gut
 pad=[('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),3),('TOPPADDING',(0,0),(-1,-1),3.4),('BOTTOMPADDING',(0,0),(-1,-1),3.4),
      ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LINEBELOW',(0,0),(-1,0),0.6,INK),('LINEBELOW',(0,1),(-1,-1),0.4,HAIR)]
 left=[];right=[]
 if rows:
  mx=max(1,max(v for _,v in rows))
  data=[[P('MONTH',S['th']),P('SPENT (PKR)',S['thR']),'']]
  for k,v in rows:
   d=datetime.date.fromisoformat(k+'-01')
   data.append([P(d.strftime('%b %Y'),S['td']),P(money(v),S['tdR']),ShareBar(max(0,v)/mx,width=iw*0.34-8)])
  t=Table(data,colWidths=[iw*0.3,iw*0.36,iw*0.34]);t.setStyle(TableStyle(pad+[('LEFTPADDING',(2,0),(2,-1),8)]))
  left=[P('Spending by month'+(f" · last {options['_nmon']}" if len(months)>options['_nmon'] else ''),S['h2']),Spacer(1,3*mm),t]
 top=sorted([x for x in period if x['direction']=='expense'],key=lambda x:-x['amount'])[:options['_ntop']]
 if top:
  data=[[P('DESCRIPTION',S['th']),P('AMOUNT',S['thR'])]]
  for x in top:data.append([P(esc(x['description'])+f"<br/><font size='6.8' color='#86868b'>{dshort(x['date'])} · {esc(x['category'])}</font>",S['td']),P(money(x['amount']),S['tdRB'])])
  t=Table(data,colWidths=[(CW-half)*0.68,(CW-half)*0.32]);t.setStyle(TableStyle(pad))
  right=[P('Largest expenses',S['h2']),Spacer(1,3*mm),t]
 if left or right:
  two=Table([[left or '',right or '']],colWidths=[half,CW-half])
  two.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(0,0),gut),('RIGHTPADDING',(1,0),(1,0),0),('TOPPADDING',(0,0),(-1,-1),0)]))
  E+=[two,Spacer(1,6*mm)]
 if options.get('notes'):E+=[P('Notes',S['h2']),Spacer(1,2*mm),P(esc(options['notes']).replace('\n','<br/>'),st('rn2',fontSize=8.8,leading=12.5,textColor=INK2)),Spacer(1,6*mm)]
 note='Summary of '+str(len(period))+' entries. The full statement lists every transaction with a running balance.'+(' '+esc(brand['footer']) if brand.get('footer') else '')
 E.append(P(note,S['note']))
 if options['signatures']:
  pb='PREPARED BY'+(' · '+esc(brand['prepared_by']).upper() if brand.get('prepared_by') else '');ab='APPROVED BY'+(' · '+esc(brand['approved_by']).upper() if brand.get('approved_by') else '')
  sign=Table([['','',''],[P(pb,S['label']),'',P(ab,S['label'])]],colWidths=[CW*0.42,CW*0.16,CW*0.42],rowHeights=[10*mm,None])
  sign.setStyle(TableStyle([('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0),('LINEABOVE',(0,1),(0,1),0.5,INK2),('LINEABOVE',(2,1),(2,1),0.5,INK2),('TOPPADDING',(0,1),(-1,1),5)]))
  E.append(KeepTogether([sign]))
 doc.build(E,canvasmaker=numbered_canvas(meta_info))
 return doc.filename.getvalue() if hasattr(doc.filename,'getvalue') else None
