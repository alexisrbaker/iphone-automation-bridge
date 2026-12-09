import tkinter as tk
from tkinter import ttk, filedialog
import threading,queue,time
import numpy as np
from recognize import analyze, board_is_complete
from PIL import ImageTk
from match3 import moves,matches
from launcher import start_companions, save_companion_path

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


def touch_link_ready(phone):
    """Return whether IceScreen currently has a subscribed BLE touch device."""
    get_status = getattr(phone, "get_status", None)
    if not callable(get_status):
        # Keep compatibility with older IceScreen clients and lightweight fakes.
        return True
    status = get_status()
    return any(device.subscribed for device in status.devices)


def worker(stop,events,live,phone=None):
    """Play using an existing IceScreen client, or own one for direct callers."""
    if phone is None:
        from icescreentouch import Client
        with Client() as phone:
            _run_session(stop, events, live, phone)
        return
    _run_session(stop, events, live, phone)


def _run_session(stop,events,live,phone):
        previous=None
        rejected=set()
        last_move=None
        restart_pending=False
        restart_started=None
        restart_board=None
        step = 0
        unchanged_after_swipe = 0
        last_link_notice = 0.0
        while not stop.is_set():
            step += 1
            if stop.is_set(): break
            if live and not touch_link_ready(phone):
                now = time.monotonic()
                if now - last_link_notice >= 5:
                    events.put("Waiting for the iPhone touch link; it will resume automatically")
                    last_link_notice = now
                previous=None
                rejected.clear()
                last_move=None
                unchanged_after_swipe=0
                if stop.wait(1): break
                continue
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
                unchanged_after_swipe += 1
                # A screenshot can briefly repeat while the app is still
                # animating or the capture service is returning a cached
                # frame. Do not reject a move on the first unchanged read.
                if unchanged_after_swipe < 3:
                    events.put("Waiting for the board to update after the swipe")
                    if stop.wait(0.8): break
                    continue
                rejected.add(last_move)
            else:
                rejected.clear()
                unchanged_after_swipe = 0
            options=[o for o in options if (o[1],o[2]) not in rejected]
            if not options:
                # Keep watching for an updated board instead of declaring
                # a dead board from a potentially stale capture.
                events.put("No move confirmed yet; refreshing the board")
                rejected.clear()
                previous=None
                last_move=None
                unchanged_after_swipe=0
                if stop.wait(1.0): break
                continue
            score,a,b=options[0]
            events.put(f"Move {step}: {a} to {b}, {score} matched tiles")
            if not live: break
            if stop.wait(0.3): break
            check,_=analyze(phone.screenshot(max_size=997).to_pil())
            if check!=board: continue
            if stop.is_set(): break
            phone.swipe(point(a),point(b),duration_ms=300)
            last_move=(a,b)
            previous=board
            unchanged_after_swipe=0
            if stop.wait(1.2): break

def connect_and_play(stop,events,live):
    """Keep one API client for the run and recover temporary service failures."""
    try:
        from icescreentouch import Client
        retry_delay=1
        while not stop.is_set():
            try:
                with Client() as phone:
                    shot=phone.screenshot(max_size=997).to_pil()
                    if not 0.43 < shot.width/shot.height < 0.53:
                        raise RuntimeError("the phone screenshot has unexpected proportions")
                    events.put("Connected to IceScreen; waiting for the game board")
                    worker(stop,events,live,phone)
                return
            except Exception as exc:
                if stop.is_set():
                    break
                # Avoid displaying raw API exceptions, which can contain request
                # details. The useful action is that recovery is automatic.
                events.put("IceScreen session interrupted; reconnecting automatically")
                for note in start_companions():
                    events.put(note)
                if stop.wait(retry_delay):
                    break
                retry_delay=min(retry_delay*2,10)
                continue
            retry_delay=1
        
    except Exception as exc:
        if not stop.is_set():
            events.put(f"Could not start the IceScreen client: {exc}")
    finally:
        events.put(None)

def main():
    root=tk.Tk(); root.title("Enjoy Match 3")
    root.geometry("530x830")
    events=queue.Queue(); stop=threading.Event()
    status=tk.StringVar(value="Open an active Match 3 board before starting.")
    live=tk.BooleanVar(value=False)
    running=False
    def start():
        nonlocal running
        if running: return
        running=True; stop.clear()
        status.set("Connecting to the iPhone.")
        start_button.config(state="disabled")
        threading.Thread(target=connect_and_play,args=(stop,events,live.get()),daemon=True).start()
    def configure_apps():
        choices=(
            ("IceScreen Touch", "icescreentouch"),
            ("AirPlay receiver (5KPlayer)", "airplay_receiver"),
        )
        for label,key in choices:
            selected=filedialog.askopenfilename(
                parent=root,title=f"Choose {label}",
                filetypes=(("Windows application", "*.exe"),("All files", "*.*")),
            )
            if not selected:
                status.set("Setup cancelled; existing app paths were kept")
                return
            try:
                save_companion_path(key,selected)
            except OSError as exc:
                status.set(f"Could not save app path: {exc}")
                return
        status.set("Connection app paths saved; use Connect + Start")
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
    ttk.Button(root,text="Set up connection apps",command=configure_apps).pack(pady=3)
    start_button=ttk.Button(root,text="Connect + Start",command=start); start_button.pack()
    ttk.Button(root,text="Stop",command=stop.set).pack(pady=5)
    root.protocol("WM_DELETE_WINDOW",lambda:(stop.set(),root.destroy()))
    picture=ttk.Label(root); picture.pack()
    poll(); root.mainloop()

if __name__=="__main__": main()

