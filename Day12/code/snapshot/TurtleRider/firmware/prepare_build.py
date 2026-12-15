#!/usr/bin/env python3
"""Prepare verified build tools in /tmp. No upload, serial or sound operations."""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,os,subprocess,tarfile,urllib.request
ROOT=Path(__file__).resolve().parent
ASSETS=[
 ('core153','opencr-1.5.3.tar.bz2','https://github.com/ROBOTIS-GIT/OpenCR/releases/download/1.5.3/opencr.tar.bz2','418656e5e6d99d45d187ffdb28dece0f450c6707da3f6db56769f3ecafdc413c'),
 ('opencr_gcc','gcc-arm-none-eabi-5_4-2016q2-20160622-linux.tar.bz2','https://launchpad.net/gcc-arm-embedded/5.0/5-2016-q2-update/+download/gcc-arm-none-eabi-5_4-2016q2-20160622-linux.tar.bz2','9910b6b5df12efe564dbb3856bf1599d4c16178a6f28bd8a23c9e5c3edc219e4'),
 ('opencr_tools','opencr_tools_1.0.0.tar.bz2','https://github.com/ROBOTIS-GIT/OpenCR/releases/download/1.0.0/opencr_tools_1.0.0.tar.bz2','86b547dc98e07c90f17e0a6c45b207153ee8b4344da841f26956f495295a3a6a'),
 ('cli','arduino-cli_1.6.0_Linux_64bit.tar.gz','https://github.com/arduino/arduino-cli/releases/download/v1.6.0/arduino-cli_1.6.0_Linux_64bit.tar.gz','321ee249f44c78053234fec0f36101092bc6021bf24939e15e0cc2449c5ed250')]
def fetch(url):
 with urllib.request.urlopen(url,timeout=180) as response:return response.read()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--arduino-root',type=Path,default=Path('/tmp/turtlerider-arduino'));args=parser.parse_args();root=args.arduino_root;root.mkdir(exist_ok=True)
 def tool(item):
  folder,name,url,sha=item;path=root/name
  if not path.exists():path.write_bytes(fetch(url))
  if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise RuntimeError('Checksum mismatch: '+name)
  destination=root/folder;destination.mkdir(exist_ok=True)
  with tarfile.open(path) as archive:archive.extractall(destination,filter='data')
  print('Ready:',folder,flush=True)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(tool,ASSETS))
 source=json.loads((ROOT/'upstream_sources.json').read_text());lib=root/'core153/opencr/libraries/turtlebot3_ros2'
 def source_file(item):
  path,sha=item;url='https://raw.githubusercontent.com/ROBOTIS-GIT/OpenCR/'+source['commit']+'/arduino/opencr_arduino/opencr/libraries/turtlebot3_ros2/'+path;data=fetch(url)
  if hashlib.sha256(data).hexdigest()!=sha:raise RuntimeError('Upstream checksum mismatch: '+path)
  (lib/path).write_bytes(data)
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(source_file,source['files'].items()))
 for name in ('data','user','downloads'):(root/name).mkdir(exist_ok=True)
 config=root/'config.yaml';config.write_text('directories:\n  data: '+str(root/'data')+'\n  downloads: '+str(root/'downloads')+'\n  user: '+str(root/'user')+'\n')
 env=os.environ.copy();env['ARDUINO_DIRECTORIES_DATA']=str(root/'data')
 cli=[str(root/'cli/arduino-cli'),'--config-file',str(config)]
 subprocess.run(cli+['core','update-index'],env=env,check=True)
 subprocess.run(cli+['lib','install','Dynamixel2Arduino@0.6.0'],env=env,check=True)
 print('Build tools ready. No upload or sound command was run.',flush=True)
if __name__=='__main__':main()
