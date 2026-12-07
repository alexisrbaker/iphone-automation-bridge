import argparse
from icescreentouch import Client

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("status")
    a=sub.add_parser("screen"); a.add_argument("path",default="screen.png",nargs="?")
    a=sub.add_parser("tap"); a.add_argument("xy",type=float,nargs=2)
    a=sub.add_parser("swipe"); a.add_argument("xy",type=float,nargs=4)
    a=sub.add_parser("home")
    args=p.parse_args()
    if hasattr(args,"xy") and not all(0<=v<=1 for v in args.xy): p.error("Coordinates must be 0..1")
    with Client() as phone:
        if args.command=="status": print(phone.get_status())
        elif args.command=="screen": phone.screenshot().save(args.path)
        elif args.command=="tap": phone.tap(*args.xy)
        elif args.command=="swipe": phone.swipe(tuple(args.xy[:2]),tuple(args.xy[2:]),duration_ms=300)
        elif args.command=="home": phone.home()

if __name__=="__main__": main()
