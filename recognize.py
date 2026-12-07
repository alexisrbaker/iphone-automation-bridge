"""Offline screenshot analyzer. Produces a board preview; never sends input."""
import argparse,json
from PIL import Image,ImageDraw
import numpy as np
from match3 import moves

def analyze(im, threshold=0.14):
    im=im.convert("RGB")
    w,h=im.size
    samples=[]; cells=[]
    for y in range(8):
        for x in range(6):
            if (y,x) in ((0,0),(7,5)): continue
            cx=(55+73.5*x)/479*w; cy=(296+73.5*y)/1033*h
            crop=im.crop((int(cx-28/479*w),int(cy-29/1033*h),int(cx+28/479*w),int(cy+29/1033*h))).resize((24,24))
            a=np.asarray(crop,dtype=float)/255
            sat=a.max(2)-a.min(2)
            mask=np.clip((sat-0.12)*3,0,1)
            feature=np.concatenate([(a*mask[:,:,None]).ravel(),(mask*1.5).ravel(),(np.diff(mask,axis=0)*2).ravel(),(np.diff(mask,axis=1)*2).ravel()])
            samples.append(feature); cells.append((y,x,cx,cy))
    # Cluster each round independently, using average-link distances.
    # No icon templates or fixed palette are retained between captures.
    features=np.asarray(samples)
    distances=np.sqrt(np.mean((features[:,None,:]-features[None,:,:])**2,axis=2))
    clusters=[[i] for i in range(len(samples))]
    while len(clusters)>1:
        d,i,j=min((float(distances[np.ix_(a,b)].mean()),i,j)
                  for i,a in enumerate(clusters) for j,b in enumerate(clusters) if i<j)
        if d>threshold: break
        clusters[i].extend(clusters.pop(j))
    board=[[None]*6 for _ in range(8)]
    for k,cluster in enumerate(sorted(clusters,key=min)):
        for i in cluster:
            y,x,_,_=cells[i]
            board[y][x]=k
    draw=ImageDraw.Draw(im)
    for y,x,cx,cy in cells:
        draw.rectangle((cx-12,cy-12,cx+12,cy+12),fill="black")
        draw.text((cx-8,cy-8),str(board[y][x]),fill="white")
    return board,im

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("image"); p.add_argument("--threshold",type=float,default=0.14)
    p.add_argument("--preview",default="preview.png")
    a=p.parse_args()
    b,im=analyze(Image.open(a.image),a.threshold)
    im.save(a.preview)
    print(json.dumps({"board":b,"candidate_moves":moves(b)},indent=2))
