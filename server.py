from flask import Flask,request,jsonify,session,send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix
import os,secrets,time,io,qrcode,threading
app=Flask(__name__);app.wsgi_app=ProxyFix(app.wsgi_app,x_proto=1,x_host=1);app.secret_key=os.getenv('SECRET_KEY',secrets.token_hex(32));rooms={};lock=threading.RLock()
@app.get('/')
def home():return send_from_directory(app.root_path,'index.html')
@app.get('/qr/<pin>')
def qr(pin):
 b=io.BytesIO();qrcode.make(request.url_root+'?pin='+pin).save(b,format='PNG');return app.response_class(b.getvalue(),mimetype='image/png')
@app.post('/create')
def create():
 with lock:
  pin=str(secrets.randbelow(900000)+100000)
  while pin in rooms:pin=str(secrets.randbelow(900000)+100000)
  token=secrets.token_hex(24);session['host']=token;rooms[pin]=dict(host=token,phase='lobby',round=0,players={},start=0)
 return jsonify(pin=pin)
@app.route('/api/<pin>/<action>',methods=['GET','POST'])
def api(pin,action):
 with lock:
  r=rooms.get(pin);d=request.get_json(silent=True) or {}
  if not r:return jsonify(error='Room not found'),404
  host=session.get('host')==r['host'] and request.headers.get('X-Teacher')=='1';p=r['players'].get(session.get('player'));n=[3,6,6,3][r['round']]
  if action=='join' and request.method=='POST':
   name=str(d.get('name','')).strip()[:50]
   if not name or r['phase']!='lobby':return jsonify(error='Enter a name before the game starts'),400
   token=secrets.token_hex(20);session['player']=token;r['players'][token]=dict(name=name,score=0,elapsed=0,submitted=False,correct=0);return jsonify(ok=True)
  if action=='advance' and host and request.method=='POST':
   if r['phase'] in ('lobby','reveal'):
    if r['phase']=='reveal' and r['round']==3:r['phase']='winners'
    else:
     if r['phase']=='reveal':r['round']+=1
     r['phase']='play';r['start']=time.monotonic()
     for v in r['players'].values():v['submitted']=False;v['correct']=0
   elif r['phase']=='play':r['phase']='reveal'
   elif r['phase']=='winners':r['phase']='essay'
  if action=='submit' and request.method=='POST':
   order=d.get('order');
   if not p or p['submitted'] or r['phase']!='play' or d.get('round')!=r['round'] or not isinstance(order,list) or len(order)!=n or any(type(x)!=int for x in order) or sorted(order)!=list(range(n)):return jsonify(error='Submission unavailable'),400
   p['correct']=sum(i==x for i,x in enumerate(order));p['score']+=round(100*p['correct']/n);p['elapsed']+=time.monotonic()-r['start'];p['submitted']=True
  if action not in ('state','advance','submit'):return jsonify(error='Unavailable'),403
  players=sorted(r['players'].values(),key=lambda v:(-v['score'],v['elapsed']));return jsonify(host=host,phase=r['phase'],round=r['round'],me=p,players=[dict(name=v['name'],score=v['score'],submitted=v['submitted']) for v in players])
