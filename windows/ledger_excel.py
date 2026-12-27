"""The user's original Excel register layout — moved here verbatim from v1/v2.0.
DO NOT RESTYLE OR CHANGE. Tests compare every cell, formula, number format, font and
column width against the original v1 generator."""
import io,datetime
# openpyxl (and numpy behind it) takes ~0.5 s to import, so it is loaded on the first
# Excel export instead of at app start. The layout code below is unchanged.
def _openpyxl():
 global Workbook,Font,PatternFill,Alignment,Border,Side,get_column_letter
 from openpyxl import Workbook
 from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
 from openpyxl.utils import get_column_letter

def rows(c,ledger_id,query=None):
 import store
 q='SELECT * FROM expenses WHERE ledger_id=?';params=[ledger_id]
 if query:
  if query.get('from'):q+=' AND date>=?';params.append(query['from'])
  if query.get('to'):q+=' AND date<=?';params.append(query['to'])
  if query.get('q'):
   prefix=store.NOTE_PREFIX
   q+=' AND (description LIKE ? OR voucher LIKE ? OR category LIKE ? OR id IN (SELECT substr(key,length(?)+1) FROM app_meta WHERE key LIKE ? AND value LIKE ?))'
   params += ['%'+query['q']+'%']*3+[prefix,prefix+'%','%'+query['q']+'%']
 q+=' ORDER BY date,created_at,rowid'
 result=[dict(r) for r in c.execute(q,params).fetchall()]
 for x in result:
  x['supplier']=store.get_meta(c,store.SUPPLIER_PREFIX+x['id'])
  x['rate_basis']=store.expense_rate_basis(c,x['id'])
  x['note']=store.get_meta(c,store.NOTE_PREFIX+x['id']) or ''
 return result

def _safe_text(v):
 """Neutralize Excel formula injection on untrusted text cells."""
 if isinstance(v,str) and v and v[0] in('=','+','-','@','\t','\r'):return "'"+v
 return v

def sheet_bytes(ledger,items):
 """Export the user's original no-frills Excel register layout.

 Plot: title / 7 sample columns (opening plot purchase appears as a normal row).
 General: 4 sample columns, headers immediately in row 1.
 No dashboard, banner, categories, added footer, alternate ordering or colors.
 """
 _openpyxl()
 wb=Workbook();ws=wb.active;ws.title='Expense Ledger'
 isplot=ledger['type']=='plot'
 headers=(['Date','Voucher no.','Discription','Qty','Dr','Cr','Total Amount'] if isplot
          else ['DATE','DISCRIPTION','AMOUNT','TOTAL'])
 if isplot:
  heading=(ledger['name'] + (', '+ledger['address'] if ledger.get('address') else '')).strip()
  ws.cell(1,1,_safe_text(heading))
  ws.cell(1,1).font=Font(name='Calibri',size=11,bold=True)
  header_row=2
 else:
  header_row=1

 for col,label in enumerate(headers,1):
  cell=ws.cell(header_row,col,label)
  cell.font=Font(name='Calibri',size=11,bold=True)
  cell.alignment=Alignment(vertical='center')
 ws.row_dimensions[header_row].height=19

 row=header_row+1
 if isplot and int(ledger.get('opening') or 0):
  # This register stores purchase price as an opening amount, not a transaction;
  # export it as the first line, as in the user's original Plot 883 Excel.
  # There is no purchase-date field: use earliest expense date when present.
  purchase_date=min((x['date'] for x in items),default=datetime.date.today().isoformat())
  ws.cell(row,1,datetime.date.fromisoformat(purchase_date))
  ws.cell(row,3,'Plot')
  ws.cell(row,4,1)
  ws.cell(row,6,int(ledger['opening']))
  ws.cell(row,7,f'=SUM(F${header_row+1}:F{row})-SUM(E${header_row+1}:E{row})')
  row+=1

 for item in items:
  ws.cell(row,1,datetime.date.fromisoformat(item['date']))
  direction=item.get('direction','expense')
  amount=int(item['amount'])
  if isplot:
   ws.cell(row,2,_safe_text(item.get('voucher')) or None)
   ws.cell(row,3,_safe_text(item['description']))
   ws.cell(row,4,item.get('qty') or 1)
   if direction=='adjustment':ws.cell(row,5,amount)
   else:ws.cell(row,6,amount)
   # Formula includes the current row, unlike the user's lagging totals.
   ws.cell(row,7,f'=SUM(F${header_row+1}:F{row})-SUM(E${header_row+1}:E{row})')
  else:
   ws.cell(row,2,_safe_text(item['description']))
   ws.cell(row,3,amount if direction=='expense' else -amount)
   ws.cell(row,4,f'=SUM(C${header_row+1}:C{row})')
  row+=1

 for cells in ws.iter_rows(min_row=header_row+1,max_row=row-1,min_col=1,max_col=len(headers)):
  cells[0].number_format='dd/mm/yyyy'
  for cell in cells:
   cell.font=Font(name='Calibri',size=11)
   cell.alignment=Alignment(vertical='center')
   if cell.column>1 and (cell.data_type=='n' or cell.data_type=='f'):
    cell.number_format='0.##' if isplot and cell.column==4 else '0'

 widths=([16,17,48,12,16,16,20] if isplot else [16,62,18,20])
 for col,width in enumerate(widths,1):ws.column_dimensions[get_column_letter(col)].width=width
 ws.sheet_view.showGridLines=True
 ws.freeze_panes='A'+str(header_row+1)
 ws.print_options.horizontalCentered=False
 ws.page_setup.orientation='landscape' if isplot else 'portrait'
 ws.sheet_properties.pageSetUpPr.fitToPage=True
 ws.page_setup.fitToWidth=1
 write_rate_basis(ws,header_row,row-len(items),headers,items)
 output=io.BytesIO();wb.save(output);return output.getvalue()


def filtered_sheet_bytes(ledger,items,carry=None,carry_date=None,note='',carry_label='Brought forward'):
 """Filtered / period export in the SAME layout as sheet_bytes (same columns, headers, fonts,
 widths, number formats). Used only when a period or search is applied; the full-register
 export above is untouched.

 carry (period exports): the balance brought forward from before the period. It is written as a
   balance-only row ("Brought forward": no Qty, no Dr/Cr/AMOUNT) and the running totals continue
   from it, so the last Total equals the app's / PDF's closing balance. Summing the Dr/Cr or
   AMOUNT column still gives only the period's entries.
 carry=None (search exports): no opening or brought-forward row; the Total column is the running
   total of the matching entries only (it equals the app's "Filtered total").
 note: what was filtered, written to the right of the table (outside the original columns).
 """
 _openpyxl()
 wb=Workbook();ws=wb.active;ws.title='Expense Ledger'
 isplot=ledger['type']=='plot'
 headers=(['Date','Voucher no.','Discription','Qty','Dr','Cr','Total Amount'] if isplot
          else ['DATE','DISCRIPTION','AMOUNT','TOTAL'])
 if isplot:
  heading=(ledger['name'] + (', '+ledger['address'] if ledger.get('address') else '')).strip()
  ws.cell(1,1,_safe_text(heading));ws.cell(1,1).font=Font(name='Calibri',size=11,bold=True)
  header_row=2
 else:
  header_row=1
 for col,label in enumerate(headers,1):
  cell=ws.cell(header_row,col,label)
  cell.font=Font(name='Calibri',size=11,bold=True)
  cell.alignment=Alignment(vertical='center')
 ws.row_dimensions[header_row].height=19
 if note:
  # Leave the two optional rate-basis columns (written by write_rate_basis) free.
  gap=4 if any(x.get('rate_basis') is not None for x in items) else 2
  nc=ws.cell(header_row,len(headers)+gap,_safe_text(note));nc.font=Font(name='Calibri',size=10,italic=True,color='666666')
 row=header_row+1;first=row;base=None
 if carry is not None:
  ws.cell(row,1,datetime.date.fromisoformat(carry_date))
  ws.cell(row,3 if isplot else 2,_safe_text(carry_label))
  ws.cell(row,len(headers),int(carry))
  base=f'{get_column_letter(len(headers))}${row}';row+=1;first=row
 for item in items:
  ws.cell(row,1,datetime.date.fromisoformat(item['date']))
  direction=item.get('direction','expense');amount=int(item['amount'])
  if isplot:
   ws.cell(row,2,_safe_text(item.get('voucher')) or None)
   ws.cell(row,3,_safe_text(item['description']))
   ws.cell(row,4,item.get('qty') or 1)
   if direction=='adjustment':ws.cell(row,5,amount)
   else:ws.cell(row,6,amount)
   f=f'SUM(F${first}:F{row})-SUM(E${first}:E{row})'
   ws.cell(row,7,f'={base}+{f}' if base else f'={f}')
  else:
   ws.cell(row,2,_safe_text(item['description']))
   ws.cell(row,3,amount if direction=='expense' else -amount)
   f=f'SUM(C${first}:C{row})'
   ws.cell(row,4,f'={base}+{f}' if base else f'={f}')
  row+=1
 for cells in ws.iter_rows(min_row=header_row+1,max_row=row-1,min_col=1,max_col=len(headers)):
  cells[0].number_format='dd/mm/yyyy'
  for cell in cells:
   cell.font=Font(name='Calibri',size=11)
   cell.alignment=Alignment(vertical='center')
   if cell.column>1 and (cell.data_type=='n' or cell.data_type=='f'):
    cell.number_format='0.##' if isplot and cell.column==4 else '0'
 widths=([16,17,48,12,16,16,20] if isplot else [16,62,18,20])
 for col,width in enumerate(widths,1):ws.column_dimensions[get_column_letter(col)].width=width
 ws.sheet_view.showGridLines=True
 ws.freeze_panes='A'+str(header_row+1)
 ws.page_setup.orientation='landscape' if isplot else 'portrait'
 ws.sheet_properties.pageSetUpPr.fitToPage=True
 ws.page_setup.fitToWidth=1
 write_rate_basis(ws,header_row,row-len(items),headers,items)
 output=io.BytesIO();wb.save(output);return output.getvalue()


def write_rate_basis(ws,header_row,first,headers,items):
 """Append optional quote metadata without changing the original amount or running total columns."""
 _openpyxl()
 if not any(x.get('rate_basis') is not None for x in items):return
 column=len(headers)+1
 ws.cell(header_row,column,'Quoted rate')
 ws.cell(header_row,column+1,'Rate basis')
 for row,item in enumerate(items,first):
  if item.get('rate_basis') is not None:
   ws.cell(row,column,item.get('rate'))
   ws.cell(row,column+1,item['rate_basis'])
