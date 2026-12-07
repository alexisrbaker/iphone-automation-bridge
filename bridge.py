import argparse, urllib.request, json, base64, pathlib
class Bridge:
    def __init__(self,url): self.url=url.rstrip('/')
    def request(self,path,data=None):
        req=urllib.request.Request(self.url+path, data=None if data is None else json.dumps(data).encode(), headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=15) as r: return json.load(r)
    def session(self): return self.request('/session',{'capabilities':{'alwaysMatch':{'platformName':'iOS'}}})
    def screenshot(self,path): pathlib.Path(path).write_bytes(base64.b64decode(self.request('/screenshot')['value']))
    def swipe(self,x,y,x2,y2): return self.request('/wda/dragfromtoforduration',dict(fromX=x,fromY=y,toX=x2,toY=y2,duration=0.5))
    def launch(self,bundle): return self.request('/wda/apps/launch',{'bundleId':bundle})
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--url',default='http://127.0.0.1:8100'); s=p.add_subparsers(dest='cmd',required=True); s.add_parser('status'); s.add_parser('session'); a=s.add_parser('screen'); a.add_argument('path'); a=s.add_parser('swipe'); a.add_argument('coords',nargs=4,type=int); a=s.add_parser('launch'); a.add_argument('bundle'); a=p.parse_args(); b=Bridge(a.url)
    if a.cmd=='status': print(b.request('/status'))
    elif a.cmd=='session': print(b.session())
    elif a.cmd=='screen': b.screenshot(a.path)
    elif a.cmd=='swipe': print(b.swipe(*a.coords))
    elif a.cmd=='launch': print(b.launch(a.bundle))
