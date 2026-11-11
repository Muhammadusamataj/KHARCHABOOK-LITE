"""Build a single-file, offline browser preview of the KharchaBook UI (in-memory demo data)."""
import base64,re,sys,pathlib
R=pathlib.Path(__file__).resolve().parent.parent;S=R/'static'
out=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else R/'dist'/'KharchaBook_Lite_Preview.html'
html=(S/'index.html').read_text(encoding='utf-8')
font=base64.b64encode((S/'fonts'/'InterVariable.woff2').read_bytes()).decode()
css=(S/'app.css').read_text(encoding='utf-8').replace('url("/static/fonts/InterVariable.woff2")',f'url(data:font/woff2;base64,{font})')
fav='data:image/svg+xml;base64,'+base64.b64encode((S/'favicon.svg').read_bytes()).decode()
js=(R/'packaging'/'preview_mock.js').read_text(encoding='utf-8')+'\n'+(S/'app.js').read_text(encoding='utf-8')+'\n'+(S/'features.js').read_text(encoding='utf-8')+'\n'+(S/'attach.js').read_text(encoding='utf-8')+'\n'+(S/'analysis.js').read_text(encoding='utf-8')
html=re.sub(r'<link rel="preload"[^>]*>\n?','',html)
html=re.sub(r'<link rel="manifest"[^>]*>\n?','',html)
html=html.replace('href="/favicon.svg"',f'href="{fav}"').replace('<title>KharchaBook</title>','<title>KharchaBook Lite — Preview</title>')
html=html.replace('<link rel="stylesheet" href="/static/app.css">','<style>\n'+css+'\n</style>')
html=html.replace('<script src="/static/app.js"></script>\n<script src="/static/features.js"></script>\n<script src="/static/attach.js"></script>\n<script src="/static/analysis.js"></script>','<script>\n'+js.replace('</script','<\\/script')+'\n</script>')
out.parent.mkdir(parents=True,exist_ok=True);out.write_text(html,encoding='utf-8');print('wrote',out,len(html)//1024,'KB')
