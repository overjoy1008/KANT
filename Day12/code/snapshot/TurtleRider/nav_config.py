"""Transport and timing settings for live SLAM over the robot Wi-Fi link."""

TF_TOLERANCE = .5
TF_QOS = {'reliability': 'best_effort', 'history': 'keep_last', 'depth': 20}


def configure_navigation(data):
    def visit(value):
        if not isinstance(value, dict):return
        for key, child in value.items():
            if key=='ros__parameters':
                child.setdefault('qos_overrides', {}).setdefault('/tf', {})['subscription']=dict(TF_QOS)
            else:visit(child)
    visit(data)
    # Some TF listeners create a separate internal node in the same process.
    data.setdefault('/**',{}).setdefault('ros__parameters',{})['qos_overrides']={'/tf':{'subscription':dict(TF_QOS)}}
    # DWB also transforms the end pose using the local costmap tolerance, whose
    # default (0.3 s) was lower than FollowPath's already configured 0.5 s.
    data['local_costmap']['local_costmap']['ros__parameters']['transform_tolerance']=TF_TOLERANCE
    if 'collision_monitor' in data:
        data['collision_monitor']['ros__parameters']['cmd_vel_out_topic']='/turtlerider/cmd_vel_safe'
    return data


def manual_collision_config():
    from core import BOLD_SCAN_TIMEOUT
    footprint='[[0.175,0.17],[0.175,-0.17],[-0.175,-0.17],[-0.175,0.17]]'
    return {'turtlerider_manual_collision_monitor':{'ros__parameters':{
        'use_sim_time':False,'base_frame_id':'base_footprint','odom_frame_id':'odom',
        'cmd_vel_in_topic':'/turtlerider/cmd_vel_manual','cmd_vel_out_topic':'/turtlerider/cmd_vel_bold',
        'state_topic':'/turtlerider/manual_collision_state','enable_stamped_cmd_vel':True,
        'base_shift_correction':False,'transform_tolerance':.1,'source_timeout':BOLD_SCAN_TIMEOUT,'stop_pub_timeout':1.,
        'polygons':['BodyStop','Approach'],
        'BodyStop':{'type':'polygon','points':footprint,'action_type':'stop','min_points':1,'visualize':False,'enabled':True},
        'Approach':{'type':'polygon','points':footprint,'action_type':'approach','time_before_collision':.6,
                    'simulation_time_step':.02,'min_points':1,'visualize':False,'enabled':True},
        'observation_sources':['scan'],'scan':{'type':'scan','topic':'/scan','enabled':True,'source_timeout':BOLD_SCAN_TIMEOUT},
        'qos_overrides':{'/tf':{'subscription':dict(TF_QOS)}}}}}
