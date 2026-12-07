"""Pure board solver. None denotes a missing cell. No device input."""
def matches(board):
    found=set()
    h,w=len(board),len(board[0])
    for y in range(h):
        for x in range(w):
            v=board[y][x]
            if v is None: continue
            for dy,dx in ((0,1),(1,0)):
                run=[]
                yy,xx=y,x
                while yy<h and xx<w and board[yy][xx]==v:
                    run.append((yy,xx))
                    yy+=dy; xx+=dx
                if len(run)>=3: found.update(run)
    return found

def moves(board):
    baseline=matches(board)
    if baseline: return []
    out=[]
    for y,row in enumerate(board):
        for x,v in enumerate(row):
            if v is None: continue
            for dy,dx in ((0,1),(1,0)):
                yy,xx=y+dy,x+dx
                if yy>=len(board) or xx>=len(row): continue
                other=board[yy][xx]
                if other is None or other==v: continue
                b=[list(r) for r in board]
                b[y][x],b[yy][xx]=other,v
                hit=matches(b)
                if hit: out.append((len(hit),(y,x),(yy,xx)))
    return sorted(out,reverse=True)

if __name__=="__main__":
    import json,sys
    board=json.load(sys.stdin)
    print(json.dumps(moves(board)))
