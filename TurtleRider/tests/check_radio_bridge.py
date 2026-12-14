"""Fake /sound service, localhost domain 223. No robot or audio output."""
import os
os.environ.update(ROS_DOMAIN_ID='223',ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',ROS_STATIC_PEERS='',RMW_IMPLEMENTATION='rmw_fastrtps_cpp')
import sys,time,threading
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rclpy
from rclpy.context import Context
from rclpy.node import Node
from rclpy.executors import MultiThreadedExecutor
from rclpy.callback_groups import ReentrantCallbackGroup
from turtlebot3_msgs.srv import Sound
from radio import Radio,PLAY,STOP
from robot import ROSBridge
r=Radio();r.prepare(True);sink=SimpleNamespace(radio=r,lock=threading.RLock())
b=ROSBridge(sink);ctx=Context();rclpy.init(context=ctx);node=Node('radio_fixture',context=ctx);calls=[];release=threading.Event()
def sound(req,res):
 calls.append((req.value,time.monotonic()))
 if req.value==PLAY:release.wait(1.)
 res.success=True;res.message='fake device';return res
service=node.create_service(Sound,'/sound',sound,callback_group=ReentrantCallbackGroup())
executor=MultiThreadedExecutor(num_threads=2,context=ctx);executor.add_node(node);thread=threading.Thread(target=executor.spin,daemon=True);thread.start()
def wait(test,seconds=4):
 end=time.monotonic()+seconds
 while not test() and time.monotonic()<end:time.sleep(.01)
 assert test()
try:
 wait(lambda:r.ready);time.sleep(.2);assert calls==[]
 r.play();wait(lambda:any(v==PLAY for v,t in calls));at=time.monotonic();r.stop()
 wait(lambda:any(v==STOP for v,t in calls));assert next(t for v,t in calls if v==STOP)-at<.3
 wait(lambda:r.status=='정지');release.set();time.sleep(.3)
 assert r.status=='정지' and not r.desired and len([v for v,t in calls if v==PLAY])==1
 print('PASS actual Jazzy /sound transport to fake server, no startup play, STOP bypasses unanswered PLAY, late ACK cannot restart',flush=True)
finally:
 release.set();b.close();executor.shutdown(timeout_sec=2);node.destroy_node();ctx.try_shutdown();thread.join(timeout=2)
