#!/usr/bin/env python3
"""Runs only on the user's Install click. Never requests radio playback."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import socket
import subprocess
import time


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--host',required=True);args=parser.parse_args()
    if socket.gethostname()!=args.host:raise RuntimeError('Robot identity mismatch')
    folder=Path(__file__).resolve().parent;manifest=json.loads((folder/'manifest.json').read_text())
    if manifest['protocol']!='turtlerider-radio-1' or manifest['model']!='waffle':raise RuntimeError('Wrong firmware model')
    for name,key in [('turtlerider_waffle_radio.opencr','sha256'),('opencr_ld','loader_sha256'),('waffle_stock_restore.opencr','restore_sha256')]:
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=manifest[key]:raise RuntimeError('Checksum mismatch: '+name)
    port=Path('/dev/ttyACM0')
    if not port.exists():raise RuntimeError('OpenCR /dev/ttyACM0 not found')
    def owners():
        found=[]
        for proc in Path('/proc').glob('[0-9]*'):
            try:
                for fd in (proc/'fd').iterdir():
                    try:
                        if fd.resolve()==port:found.append(proc.name)
                    except (FileNotFoundError,PermissionError):pass
            except (FileNotFoundError,PermissionError):pass
        return found
    until=time.monotonic()+5
    while owners() and time.monotonic()<until:time.sleep(.2)
    if owners():raise RuntimeError('OpenCR is in use; stop existing bringup first: '+','.join(owners()))
    from dynamixel_sdk import PortHandler,PacketHandler,COMM_SUCCESS
    if not Path('/lib/ld-linux-armhf.so.3').exists():raise RuntimeError('The ARM uploader runtime is missing; prepare libc6:armhf first')
    packet=PacketHandler(2.0);serial=PortHandler(str(port))
    try:
        if not serial.openPort() or not serial.setBaudRate(1000000):raise RuntimeError('Cannot open OpenCR')
        model,result,error=packet.read4ByteTxRx(serial,200,2)
        if result!=COMM_SUCCESS or error or model!=2:raise RuntimeError('Expected Waffle without manipulator; refusing to replace other firmware')
    finally:serial.closePort()
    backup=folder.parent/'rollback';backup.mkdir(exist_ok=True)
    shutil.copy2(folder/'waffle_stock_restore.opencr',backup/'waffle-official.opencr')
    for old in (Path.home()/'tb3_setup_logs').glob('**/waffle.opencr'):
        shutil.copy2(old,backup/'waffle-official.opencr');break
    loader=folder/'opencr_ld';loader.chmod(0o700)
    subprocess.run([str(loader),str(port),'115200',str(folder/manifest['binary']),'1'],check=True,timeout=45)
    verified=False
    for _ in range(30):
        serial=PortHandler(str(port))
        try:
            if serial.openPort() and serial.setBaudRate(1000000):
                value,result,error=packet.read4ByteTxRx(serial,200,400)
                if result==COMM_SUCCESS and error==0 and value==0x31525254:verified=True;break
        finally:serial.closePort()
        time.sleep(.5)
    if not verified:raise RuntimeError('Radio protocol readback failed; no radio was played')
    receipt={'protocol':manifest['protocol'],'sha256':manifest['sha256'],'verified':True,'installed_at':time.time()}
    destination=folder.parent/'installed.json';temp=destination.with_suffix('.tmp');temp.write_text(json.dumps(receipt));temp.chmod(0o600);os.replace(temp,destination)
    print('Verified protocol register 400. No radio playback requested.',flush=True)


if __name__=='__main__':main()
