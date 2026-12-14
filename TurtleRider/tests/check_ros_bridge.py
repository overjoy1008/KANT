import sys,threading,time,io,math,os
from pathlib import Path
os.environ.update(ROS_DOMAIN_ID='221', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST', ROS_STATIC_PEERS='', RMW_IMPLEMENTATION='rmw_fastrtps_cpp')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rclpy
from rclpy.context import Context
from rclpy.node import Node
from rclpy.executors import MultiThreadedExecutor
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.action import ActionServer,CancelResponse
from rclpy.qos import QoSProfile,DurabilityPolicy,qos_profile_sensor_data
from geometry_msgs.msg import TransformStamped,TwistStamped
from tf2_ros import TransformBroadcaster
from nav_msgs.msg import OccupancyGrid,Odometry
from sensor_msgs.msg import LaserScan,CompressedImage
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from PIL import Image
from robot import ROSBridge
class Sink:
 def __init__(self):
  self.lock=threading.RLock();self.results=[];self.grid=None;self.pose=None;self.jpeg=b'';self.camera_fps=0;self.navigation={};self.path=[];self.actual={};self.clearance={}
 def set_map(self,g,png=None):self.grid=g
 def nav_result(self,success,message,error_code=0):self.results.append((success,message))
sink=Sink();bridge=ROSBridge(sink)
ctx=Context();rclpy.init(context=ctx);node=Node('turtlerider_local_fixture',context=ctx)
map_pub=node.create_publisher(OccupancyGrid,'/map',QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL))
odom_pub=node.create_publisher(Odometry,'/odom',qos_profile_sensor_data);scan_pub=node.create_publisher(LaserScan,'/scan',qos_profile_sensor_data);image_pub=node.create_publisher(CompressedImage,'/camera/image_raw/compressed',qos_profile_sensor_data)
commands=[];brakes=[]
node.create_subscription(TwistStamped,'/cmd_vel_nav',lambda m:commands.append((m.twist.linear.x,m.twist.angular.z)),10)
node.create_subscription(TwistStamped,'/cmd_vel',lambda m:brakes.append((m.twist.linear.x,m.twist.angular.z)),10)
services=[]
def state(req,res):res.current_state.id=3;res.current_state.label='active';return res
for key in ('bt_navigator','collision_monitor'):services.append(node.create_service(GetState,'/'+key+'/get_state',state))
tf=TransformBroadcaster(node)
blob=io.BytesIO();Image.new('RGB',(32,24),(33,66,77)).save(blob,'JPEG')
def messages():
 stamp=node.get_clock().now().to_msg()
 m=OccupancyGrid();m.header.stamp=stamp;m.header.frame_id='map';m.info.width=20;m.info.height=20;m.info.resolution=.5;m.info.origin.position.x=-5.;m.info.origin.position.y=-5.;m.info.origin.orientation.w=1.;m.data=[0]*400;map_pub.publish(m)
 o=Odometry();o.header.stamp=stamp;o.header.frame_id='odom';o.twist.twist.linear.x=.1;odom_pub.publish(o)
 s=LaserScan();s.header.stamp=stamp;s.header.frame_id='base_scan';s.angle_min=-3.14;s.angle_increment=.04;s.range_min=.05;s.range_max=5.;s.ranges=[1.0]*157;scan_pub.publish(s)
 c=CompressedImage();c.header.stamp=stamp;c.format='jpeg';c.data=blob.getvalue();image_pub.publish(c)
 transforms=[]
 for parent,child,x,y in [('map','odom',0.,0.),('odom','base_footprint',1.2,.3)]:
  t=TransformStamped();t.header.stamp=stamp;t.header.frame_id=parent;t.child_frame_id=child;t.transform.translation.x=x;t.transform.translation.y=y;t.transform.rotation.w=1.;transforms.append(t)
 tf.sendTransform(transforms)
node.create_timer(.08,messages)
def execute(handle):
 if handle.request.pose.pose.position.x>8:
  until=time.monotonic()+4
  while time.monotonic()<until:
   if handle.is_cancel_requested:handle.canceled();return NavigateToPose.Result()
   time.sleep(.03)
 handle.succeed();r=NavigateToPose.Result();r.error_code=0;return r
server=ActionServer(node,NavigateToPose,'/navigate_to_pose',execute,callback_group=ReentrantCallbackGroup(),cancel_callback=lambda h:CancelResponse.ACCEPT)
executor=MultiThreadedExecutor(num_threads=3,context=ctx);executor.add_node(node);thread=threading.Thread(target=executor.spin,daemon=True);thread.start()
limit_nodes=[]
for name,params in [('velocity_smoother',{'max_velocity':[.26,0.,1.82],'min_velocity':[-.26,0.,-1.82]}),('controller_server',{'FollowPath.max_vel_x':.26,'FollowPath.max_speed_xy':.26,'FollowPath.max_vel_theta':1.82})]:
 control=Node(name,context=ctx)
 for key,value in params.items():control.declare_parameter(key,value)
 limit_nodes.append(control);executor.add_node(control)
def wait(fn,seconds=5):
 end=time.monotonic()+seconds
 while not fn() and time.monotonic()<end:time.sleep(.03)
 assert fn(),'ROS fixture assertion timed out'
try:
 wait(lambda:sink.grid is not None and sink.pose is not None and sink.jpeg and bridge.ready())
 assert not any(s.node_name=='turtlerider_bridge' for s in node.get_subscriptions_info_by_topic('/camera/image_raw'))
 assert sink.grid.data.shape==(20,20);assert abs(sink.pose['x']-1.2)<1e-6;assert sink.actual['linear']==.1
 assert bridge.ages()['scan']<.5;assert bridge.ages()['camera']<.5
 wait(lambda:all(c.services_are_ready() for c in bridge.limit_clients.values()))
 bridge.update_limits({'forward':.12,'backward':.08,'left':.4,'right':.7})
 wait(lambda:bridge.ready())
 assert list(limit_nodes[0].get_parameter('max_velocity').value)==[.12,0.,.4]
 assert list(limit_nodes[0].get_parameter('min_velocity').value)==[-.08,0.,-.7]
 assert limit_nodes[1].get_parameter('FollowPath.max_vel_x').value==.12
 bridge.command(.12,-.2);wait(lambda:(.12,-.2) in commands)
 bridge.command(0,0,True);wait(lambda:(0.,0.) in brakes)
 bridge.navigate({'x':.5,'y':.2,'yaw':1.0});wait(lambda:len(sink.results)>=1);assert sink.results[-1][0]
 bridge.navigate({'x':9.,'y':.2,'yaw':1.0});bridge.cancel();wait(lambda:len(sink.results)>=2);assert not sink.results[-1][0]
 print('PASS Jazzy sensors, TF, camera, lifecycle, live speed parameters, action goal and pending-goal cancellation',flush=True)
finally:
 bridge.close();server.destroy();executor.shutdown(timeout_sec=2)
 for control in limit_nodes:control.destroy_node()
 node.destroy_node();ctx.try_shutdown();thread.join(timeout=2)
