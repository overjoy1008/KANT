"""A desktop return button; send a Nav2 goal only when the user clicks it."""

import argparse
import json
import math
import os
from pathlib import Path
import queue
import signal
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk


class ReturnPanel:
    def __init__(self, root, prefix):
        self.root = root
        self.prefix = prefix
        self.process = None
        self.closing = False
        self.stopping = False
        self.started_at = None
        self.messages = queue.Queue()
        pose = json.loads(Path(str(prefix) + "_recording.json").read_text())["pose"]
        root.title("TurtleBot · 출발 위치로 돌아가기")
        root.geometry("660x340")
        root.resizable(False, False)
        frame = ttk.Frame(root, padding=24)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="출발 위치로 복귀", font=("Sans", 21, "bold")).pack(pady=(0, 12))
        ttk.Label(frame, text=f"지도: {prefix.name} · 지도 작성을 마치고 자율주행을 시작했던 위치").pack()
        ttk.Label(frame, text=f"목표 x={pose['x']:.3f}m, y={pose['y']:.3f}m, 방향={math.degrees(pose['yaw']):.1f}°").pack(pady=(4, 14))
        self.status = tk.StringVar(value="버튼을 누르면 출발합니다. Nav2와 로봇 bringup은 유지하세요.")
        ttk.Label(frame, textvariable=self.status, wraplength=600).pack(pady=8)
        self.start = ttk.Button(frame, text="출발 위치로 돌아가기", command=self.depart)
        self.start.pack(fill="x", ipady=12, pady=6)
        self.stop = ttk.Button(frame, text="복귀 중단", command=self.interrupt, state="disabled")
        self.stop.pack(fill="x", ipady=5)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)
        root.lift()

    def depart(self):
        if self.process is not None:
            return
        self.stopping = False
        self.started_at = time.time()
        command = [sys.executable, str(Path(__file__).with_name("navigate_farthest.py")),
                   "--prefix", str(self.prefix), "--return-to-start", "--execute"]
        self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, bufsize=1, start_new_session=True)
        threading.Thread(target=self.read_output, args=(self.process,), daemon=True).start()
        self.start.configure(state="disabled")
        self.stop.configure(state="normal")
        self.status.set("복귀 요청 중… 센서와 Nav2를 확인합니다.")

    def read_output(self, process):
        for line in process.stdout:
            print(line, end="", flush=True)
            self.messages.put(line.strip())

    def interrupt(self):
        if self.process is None or self.process.poll() is not None or self.stopping:
            return
        self.stopping = True
        self.status.set("복귀 취소 요청 중…")
        try:
            os.killpg(self.process.pid, signal.SIGINT)
        except ProcessLookupError:
            pass

    def close(self):
        self.closing = True
        if self.process is None:
            self.root.destroy()
        else:
            self.interrupt()

    def poll(self):
        while not self.messages.empty():
            message = self.messages.get_nowait()
            if not self.stopping and message.startswith("Remaining "):
                self.status.set("복귀 중 · 남은 경로 " + message.split(" ;")[0].removeprefix("Remaining "))
        if self.process is not None and self.process.poll() is not None:
            code = self.process.returncode
            self.process = None
            self.stop.configure(state="disabled")
            self.start.configure(state="normal")
            result_path = Path(str(self.prefix) + "_return_result.json")
            result = {}
            if result_path.exists() and result_path.stat().st_mtime >= self.started_at:
                result = json.loads(result_path.read_text())
            if result.get("succeeded"):
                self.status.set("출발 위치 도착 완료 · Nav2 성공 확인")
            elif self.stopping:
                self.status.set("복귀 요청을 취소했습니다. 로봇의 정지를 확인하세요.")
            elif result.get("error_code") == 102:
                self.status.set("TF 지연(102)으로 중단됐습니다. 위치·통신 확인 후 같은 버튼으로 재시도하세요.")
            else:
                self.status.set(f"복귀가 완료되지 않았습니다(종료 코드 {code}). 터미널 로그를 확인하세요.")
            if self.closing:
                self.root.destroy()
                return
        self.root.after(100, self.poll)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prefix", required=True)
    args = parser.parse_args()
    root = tk.Tk()
    panel = ReturnPanel(root, Path(args.prefix).expanduser().resolve())
    while True:
        try:
            root.mainloop()
            break
        except KeyboardInterrupt:
            panel.close()


if __name__ == "__main__":
    main()
