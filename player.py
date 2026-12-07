import tkinter as tk
from tkinter import ttk
import threading,queue,time
import numpy as np
from recognize import analyze, board_is_complete
from PIL import ImageTk
from match3 import moves,matches

def point(cell):
    y,x=cell
    return ((55+73.5*x)/479,(296+73.5*y)/1033)

def restart_round(phone,live,events):
    """Tap the game's labeled restart button only in live-control mode."""
    if not live:
        events.put("No legal moves. Enable live swipes to start a new round.")
        return False
    try:
        phone.tap_text("Start new round", select="unique")
    except Exception as exc:
        events.put(f"No moves found, but Start new round was not pressed: {exc}")
        return False
    events.put("No moves left. Started a new round.")
    return True

def new_round_ready(board,previous_board,restart_label_visible):
    """Accept a settled replacement board, even if the button label persists."""
    return (
        board_is_complete(board)
        and not matches(board)
        and (board != previous_board or not restart_label_visible)
    )

def restart_label_visible(phone):
    """Use the text match modes supported by the IceScreenTouch client."""
    return bool(phone.find_text("Start new round", match="contains"))


def worker(stop,events,live):
    try:
        from icescreentouch import Client
        with Client() as phone:
            previous=None
            rejected=set()
            last_move=None
            restart_pending=False
            restart_started=None
            restart_board=None
            for step in range(500):
                if stop.is_set(): break
                shot=phone.screenshot(max_size=997).to_pil()
                if not 0.43 < shot.width/shot.height < 0.53:
                    raise RuntimeError("Unexpected screen proportions")
                settled=False
                for attempt in range(20):
                    if stop.wait(0.35): return
                    next_shot=phone.screenshot(max_size=997).to_pil()
                    a=np.asarray(shot.convert('RGB').resize((240,520)),dtype=float)[125:435]
                    b=np.asarray(next_shot.convert('RGB').resize((240,520)),dtype=float)[125:435]
                    shot=next_shot
                    if np.mean(np.abs(a-b))<1.5:
                        settled=True; break
                if not settled:
                    events.put('Waiting for board animation'); continue
                board,preview=analyze(shot)
                events.put(preview.copy())
                if restart_pending:
                    # A new round replaces the board and resets the game's score.
                    # Board change is the primary signal; label disappearance also
                    # handles the unlikely case where the random board repeats.
                    label_visible=restart_label_visible(phone)
                    if new_round_ready(board,restart_board,label_visible):
                        restart_pending=False
                        restart_started=None
                        restart_board=None
                        previous=None
                        rejected.clear()
                        last_move=None
                    else:
                        if time.monotonic()-restart_started > 12:
                            events.put("New round did not produce a fresh board; stopped.")
                            break
                        if stop.wait(0.5): break
                        continue
                if not board_is_complete(board):
                    events.put("Waiting for every playable tile to settle")
                    if stop.wait(0.8): break
                    continue
                options=moves(board)
                preview.save("preview.png")
                if matches(board):
                    if stop.wait(0.7): break
                    continue
                if not options:
                    if restart_round(phone,live,events):
                        restart_pending=True
                        restart_started=time.monotonic()
                        restart_board=board
                        continue
                    break
                if board==previous:
                    rejected.add(last_move)
                else:
                    rejected.clear()
                options=[o for o in options if (o[1],o[2]) not in rejected]
                if not options:
                    events.put("All candidate moves rejected; stopped")
                    break
                score,a,b=options[0]
                events.put(f"Move {step+1}: {a} to {b}, {score} matched tiles")
                if not live: break
                if stop.wait(0.3): break
                check,_=analyze(phone.screenshot(max_size=997).to_pil())
                if check!=board: continue
                if stop.is_set(): break
                phone.swipe(point(a),point(b),duration_ms=300)
                last_move=(a,b)
                previous=board
                if stop.wait(1.2): break
    except Exception as e:
        events.put(str(e))
    finally:
        events.put(None)

def main():
    root=tk.Tk(); root.title("Enjoy Match 3")
    root.geometry("530x780")
    events=queue.Queue(); stop=threading.Event()
    status=tk.StringVar(value="Open an active Match 3 board before starting.")
    live=tk.BooleanVar(value=False)
    running=False
    def start():
        nonlocal running
        if running: return
        running=True; stop.clear()
        start_button.config(state="disabled")
        threading.Thread(target=worker,args=(stop,events,live.get()),daemon=True).start()
    def poll():
        nonlocal running
        try:
            while True:
                msg=events.get_nowait()
                if msg is None:
                    running=False; start_button.config(state="normal")
                elif isinstance(msg,str): status.set(msg)
                else:
                    msg.thumbnail((320,530))
                    picture.image=ImageTk.PhotoImage(msg)
                    picture.config(image=picture.image)
        except queue.Empty: pass
        root.after(100,poll)
    ttk.Label(root,text="Enjoy Match 3",font=("Segoe UI",18)).pack(pady=12)
    ttk.Checkbutton(root,text="Enable live controls (otherwise preview only)",variable=live).pack()
    ttk.Label(root,textvariable=status,wraplength=480).pack(pady=15)
    start_button=ttk.Button(root,text="Start",command=start); start_button.pack()
    ttk.Button(root,text="Stop",command=stop.set).pack(pady=5)
    root.protocol("WM_DELETE_WINDOW",lambda:(stop.set(),root.destroy()))
    picture=ttk.Label(root); picture.pack()
    poll(); root.mainloop()

if __name__=="__main__": main()

