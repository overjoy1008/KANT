#!/usr/bin/env python3
"""Read the local robot password into OpenSSH's askpass pipe."""
import html
from pathlib import Path
import subprocess
import sys
prompt=sys.argv[1] if len(sys.argv)>1 else 'SSH 인증'
if any(word in prompt.lower() for word in ('yes/no','authenticity','fingerprint')):
    result=subprocess.run(['zenity','--question','--title=TurtleRider · SSH 호스트 확인','--width=560',
                           '--text='+html.escape(prompt),'--ok-label=확인 후 연결','--cancel-label=취소'])
    if result.returncode==0:print('yes')
    raise SystemExit(result.returncode)
password_file=Path(__file__).resolve().parent/'.ssh-password'
if 'password' in prompt.lower() and password_file.is_file():
    print(password_file.read_text().rstrip('\r\n'))
    raise SystemExit(0)
result=subprocess.run(['zenity','--password','--title=TurtleRider · 로봇 SSH 암호'],capture_output=True,text=True)
if result.returncode==0:print(result.stdout.strip())
raise SystemExit(result.returncode)
