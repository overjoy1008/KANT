"""Real Nav2 collision monitor + bridge + fake sensors; localhost only."""
import os
os.environ.update(ROS_DOMAIN_ID='222',ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',ROS_STATIC_PEERS='',RMW_IMPLEMENTATION='rmw_fastrtps_cpp')
import sys,time,math,tempfile,threading,subprocess,signal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import yaml,rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.executors import SingleThreadedExecutor
from geometry_msgs.msg import TwistStamped,TransformStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from tf2_ros import StaticTransformBroadcaster
from engine import Engine,ROOT
from robot import ROSBridge
from core import HARDWARE_LIMITS
from nav_config import manual_collision_config


with tempfile.TemporaryDirectory(prefix='turtlerider-manual-test-') as temp:
    params=Path(temp)/'manual.yaml';params.write_text(yaml.safe_dump(manual_collision_config()))
    log_path=Path(temp)/'manual.log';log=log_path.open('w')
    process=subprocess.Popen(['ros2','launch',str(ROOT/'manual.launch.py'),'params_file:='+str(params)],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    e=Engine(True,Path(temp)/'sessions');e.kind='robot';e.bridge=ROSBridge(e)
    rclpy.init();node=Node('manual_pipeline_fixture')
    scan=node.create_publisher(LaserScan,'/scan',qos_profile_sensor_data)
    odom=node.create_publisher(Odometry,'/odom',qos_profile_sensor_data)
    bad=node.create_publisher(TwistStamped,'/turtlerider/cmd_vel_bold',1)
    old=node.create_publisher(TwistStamped,'/turtlerider/cmd_vel_safe',1)
    samples=[];fixture={'obstacle':False,'scan':True,'inject':False}
    node.create_subscription(TwistStamped,'/cmd_vel',lambda m:samples.append((time.monotonic(),m.twist.linear.x,m.twist.angular.z)),10)
    tf=StaticTransformBroadcaster(node);t=TransformStamped();t.header.stamp=node.get_clock().now().to_msg();t.header.frame_id='base_footprint';t.child_frame_id='base_scan';t.transform.rotation.w=1.;tf.sendTransform(t)
    def publish():
        stamp=node.get_clock().now().to_msg()
        if fixture['scan']:
            s=LaserScan();s.header.stamp=stamp;s.header.frame_id='base_scan';s.angle_min=-math.pi;s.angle_increment=2*math.pi/360;s.range_min=.05;s.range_max=3.5;s.ranges=[2.]*360
            if fixture['obstacle']:s.ranges[180]=.1
            scan.publish(s)
        o=Odometry();o.header.stamp=stamp;o.header.frame_id='odom';odom.publish(o)
        if fixture['inject']:
            m=TwistStamped();m.header.stamp=stamp;m.twist.linear.x=-.2;bad.publish(m);old.publish(m)
    node.create_timer(.05,publish);executor=SingleThreadedExecutor();executor.add_node(node)
    thread=threading.Thread(target=executor.spin,daemon=True);thread.start();sequence=0
    def hold(seconds,keys=('w',)):
        global sequence
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            sequence+=1;e.input('pilot',list(keys),sequence,sent_at=time.time());time.sleep(.06)
    try:
        end=time.monotonic()+18
        while not e.bridge.manual_ready('bold') and time.monotonic()<end:time.sleep(.1)
        assert e.bridge.manual_ready('bold'),log_path.read_text()[-3500:]
        with e.lock:
            e.manual_profile='bold';e.drive.smooth_turns=True;e.limits=dict(HARDWARE_LIMITS);e.drive.set_limits(e.limits)
            e.phase='playing';e.mode='manual';e.pilot='pilot';e.brake_until=0.
        hold(2.);assert not e.blocked,e.blocked
        assert samples and samples[-1][1]>.1,(samples[-5:],e.snapshot())
        initial=samples[-1][1];hold(.3,());assert 0<samples[-1][1]<initial
        hold(1.3,());assert samples[-1][1]==0.
        hold(1.,('a',));initial_turn=samples[-1][2];assert initial_turn>1.
        hold(.15,());assert 0<samples[-1][2]<initial_turn
        hold(.7,());assert samples[-1][2]==0.
        hold(2.3)
        fixture['inject']=True;start=time.monotonic();hold(.8)
        assert all(v>.05 for at,v,w in samples if at>start+.15),samples[-10:]
        assert e.bridge.rejected_outputs>0
        fixture['inject']=False;fixture['obstacle']=True;hold(.7)
        assert e.bridge.collision_states['bold'][0]==1
        assert samples and all(v>.2 for at,v,w in samples if at>time.monotonic()-.2),samples[-10:]
        fixture['scan']=False;hold(1.1)
        assert e.bridge.ages()['scan']>.75 and not e.blocked
        assert samples[-1][1]>.2 and not e.bridge.output_reason,(samples[-5:],e.blocked)
        # Input loss still brakes; telemetry loss alone never wins over a held key.
        loss_at=time.monotonic();time.sleep(1.)
        assert any(0<v<.26 for at,v,w in samples if at>loss_at+.45),samples[-15:]
        assert samples[-1][1]==0. and '입력' in e.bridge.output_reason
        hold(.8);assert samples[-1][1]>.03 and not e.blocked
        e.stop('R · 즉시 정지',False);time.sleep(.1)
        assert samples[-1][1:]==(0.,0.)
        assert all(v>=0 for at,v,w in samples)
        print('PASS bold direct motor control despite real collision STOP and missing scan/TF, acceleration/coasting, input-loss braking and R stop',flush=True)
    finally:
        e.close(save=False);executor.shutdown(timeout_sec=2);node.destroy_node();rclpy.shutdown();thread.join(timeout=2)
        if process.poll() is None:os.killpg(process.pid,signal.SIGINT)
        try:process.wait(timeout=8)
        except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
        log.close()
