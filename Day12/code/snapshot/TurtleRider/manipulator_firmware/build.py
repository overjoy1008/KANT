"""Offline build only. Upload/restart always requires fresh user approval."""
from pathlib import Path
import hashlib
import importlib.util,json,sys
ROOT=Path(__file__).resolve().parent
LEGACY=ROOT.parents[1]/'Day11/code/manipulator_joint1_zero'
sys.path.insert(0,str(LEGACY))
spec=importlib.util.spec_from_file_location('joint1_common_build',LEGACY/'build.py');common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
spec=importlib.util.spec_from_file_location('arm_prepare',ROOT/'prepare.py');variant=importlib.util.module_from_spec(spec);spec.loader.exec_module(variant)
common.main(destination=ROOT,prepare_variant=variant.prepare,version='TRARM4',work_dir='/tmp/turtlerider-arm-build')
p=ROOT/'manifest.json';m=json.loads(p.read_text());m.update(name='turtlerider_manipulator',version='TRARM4',protocol_magic=0x345A314A,protocol_control_items=109,torque_ramp_ms=4000,lease_timeout_ms=1200,default_boot='preserve measured pose; no automatic torque enable',commands={'enable':166,'release':165,'hold':90},registers={'command':410,'state':411,'progress':412,'lease':413,'ack':414,'result':415},board_restart_requires_explicit_permission=True)
m.update(protocol_control_items=112,torque_header_sha256=hashlib.sha256((ROOT/'ArmTorque.h').read_bytes()).hexdigest(),max_scheduler_ramp_step_ms=100)
p.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
