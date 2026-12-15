"""Real Jazzy DDS, fake arm services, localhost/domain218. No SSH/serial/robot."""
import json,os,sys,threading,time
from pathlib import Path
os.environ.update(ROS_DOMAIN_ID='218',ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',ROS_LOCALHOST_ONLY='1',ROS_LOG_DIR='/tmp/turtlerider-arm-fake-ros-logs')
os.environ.pop('ROS_STATIC_PEERS',None)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rclpy
from rclpy.context import Context
from rclpy.node import Node
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
from std_msgs.msg import String,UInt64
from std_srvs.srv import Trigger,SetBool
from engine import Engine
from robot import ROSBridge
from manipulator import PROTOCOL

ctx=Context();rclpy.init(context=ctx);node=Node('fake_manipulator_hardware',context=ctx)
calls=[];data={'protocol':PROTOCOL,'managed':True,'valid':True,'ready':True,'phase':'off','torque':0,'progress':100,'lease_alive':False}
last_lease=0.;received_leases=[]
publisher=node.create_publisher(String,'/turtlerider/manipulator/state',QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.TRANSIENT_LOCAL))
def lease(m):
 global last_lease
 last_lease=time.monotonic();received_leases.append(m.data)
node.create_subscription(UInt64,'/turtlerider/manipulator/lease',lease,10)
def command(name,request,response):
 calls.append(name);response.success=True;response.message='fake hardware only'
 if name=='on':data.update(phase='on',torque=1)
 elif name=='hold' and data['torque']:data['phase']='holding'
 elif name=='off':data.update(phase='off',torque=0)
 return response
node.create_service(Trigger,'/turtlerider/manipulator/on',lambda q,r:command('on',q,r))
node.create_service(Trigger,'/turtlerider/manipulator/hold',lambda q,r:command('hold',q,r))
node.create_service(SetBool,'/turtlerider/manipulator/off',lambda q,r:command('off',q,r))
def telemetry():
 alive=time.monotonic()-last_lease<.6;data['lease_alive']=alive
 if not alive and data['torque']:data['phase']='holding'
 m=String();m.data=json.dumps(data);publisher.publish(m)
node.create_timer(.05,telemetry)
executor=SingleThreadedExecutor(context=ctx);executor.add_node(node);alive=threading.Event();alive.set()
def spin():
 while alive.is_set():executor.spin_once(timeout_sec=.03)
thread=threading.Thread(target=spin);thread.start()
e=Engine(False,Path('/tmp/turtlerider-arm-fake-sessions'));sequence=0
try:
 with e.lock:e.phase='playing';e.pilot='fake-pilot';e.manual_profile='bold';e.mode='paused'
 e.bridge=ROSBridge(e)
 def wait(predicate,seconds=6,heartbeat=True):
  global sequence
  deadline=time.monotonic()+seconds
  while time.monotonic()<deadline:
   if heartbeat:
    sequence+=1;e.input('fake-pilot',[],sequence,time.time())
   if predicate():return
   time.sleep(.04)
  raise RuntimeError('Fake bridge condition timed out: '+str((calls,e.manipulator.snapshot())))
 wait(lambda:e.manipulator.available and e.bridge.arm_services['on'].service_is_ready())
 e.set_manipulator('fake-pilot',True)
 wait(lambda:'on' in calls and e.manipulator.phase=='on')
 try:e.set_manipulator('fake-pilot',False,False)
 except ValueError:pass
 else:raise RuntimeError('Unsupported Off request was accepted')
 assert 'off' not in calls
 # Stop browser heartbeats. The bridge must stop leasing and hold, never Off.
 wait(lambda:data['phase']=='holding' and not data['lease_alive'],seconds=4,heartbeat=False)
 assert data['torque']==1 and 'off' not in calls
 count=len(received_leases);time.sleep(.35);assert len(received_leases)==count
 e.close(save=False)
 time.sleep(.2);assert 'off' not in calls and data['torque']==1
 result={'passed':True,'calls':calls,'torque_after_disconnect_and_close':data['torque'],'lease_publishing_stopped':True,'domain':218,'physical_robot_connected':False}
 Path('/tmp/turtlerider-arm-fake-ros-result.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result),flush=True)
finally:
 e.close(save=False);alive.clear();thread.join(timeout=2);executor.shutdown(timeout_sec=1);node.destroy_node();ctx.try_shutdown()
