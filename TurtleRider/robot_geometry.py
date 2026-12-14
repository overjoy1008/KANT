"""Per-robot LiDAR mounting calibration, shared by setup and TurtleRider."""
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import sys


def geometry_for(host):
    values = json.loads(Path(__file__).with_suffix('.json').read_text())
    return values.get(host.removesuffix('.local'))


def patch_scan_origin(text, x):
    """Change only base_scan's X; retain mounting height, rotation and comments."""
    if not math.isfinite(x) or abs(x) > 0.5:
        raise ValueError('LiDAR X offset must be a finite value in metres.')
    count = 0

    def joint(match):
        nonlocal count
        block = match.group()
        if not re.search(r'<child\s+link="[^"\n]*base_scan"\s*/>', block):
            return block
        origin = re.search(r'(<origin\s+xyz=")([^"\n]+)(")', block)
        if origin is None:
            raise ValueError('base_scan joint has no XYZ origin.')
        xyz = origin[2].split()
        if len(xyz) != 3:
            raise ValueError('Invalid base_scan XYZ origin.')
        xyz[0] = format(x, '.9g')
        count += 1
        return block[:origin.start(2)] + ' '.join(xyz) + block[origin.end(2):]

    patched = re.sub(r'<joint\b[^>]*>.*?</joint>', joint, text, flags=re.S)
    if count != 1:
        raise ValueError(f'Expected one base_scan joint, found {count}.')
    return patched


def apply_on_robot(calibration):
    root = Path.home() / 'turtlebot3_ws'
    candidates = [
        root / 'src/turtlebot3/turtlebot3_description/urdf/turtlebot3_waffle_pi.urdf',
        root / 'install/turtlebot3_description/share/turtlebot3_description/urdf/turtlebot3_waffle_pi.urdf',
        root / 'src/turtlebot3_manipulation_description/urdf/turtlebot3_waffle_pi.urdf.xacro',
        root / 'install/turtlebot3_manipulation_description/share/turtlebot3_manipulation_description/urdf/turtlebot3_waffle_pi.urdf.xacro',
    ]
    paths = sorted({p.resolve() for p in candidates if p.exists()})
    if not paths:
        raise RuntimeError('TurtleBot3 description files were not found.')
    backup = Path.home() / 'tb3_geometry_backups'
    backup.mkdir(exist_ok=True)
    results = []
    # Validate every target before writing either model.
    plans = [(p, p.read_text()) for p in paths]
    plans = [(p, old, patch_scan_origin(old, calibration['lidar_x_m'])) for p, old in plans]
    for path, old, new in plans:
        if old != new:
            digest = hashlib.sha256(old.encode()).hexdigest()[:12]
            saved = backup / (path.name + '.' + digest)
            if not saved.exists():
                saved.write_text(old)
            path.write_text(new)
        results.append({'path': str(path), 'changed': old != new})
    (backup / 'applied.json').write_text(json.dumps(calibration, indent=2) + '\n')
    return results


def apply_remote_geometry(ssh, host):
    calibration = geometry_for(host)
    if calibration is None:
        return None
    command = 'python3 -c ' + shlex.quote(Path(__file__).read_text())
    command += ' --apply ' + shlex.quote(json.dumps(calibration))
    result = ssh.execute(command, 15)
    if result.returncode:
        raise RuntimeError('LiDAR 위치 보정 실패: ' + result.stderr[-400:])
    return calibration


def scan_clearance(ranges, angle_min, angle_increment, range_min, range_max, x=0., y=0., yaw=0.):
    sectors = {'front': [], 'back': [], 'near': []}
    for index, distance in enumerate(ranges):
        if not math.isfinite(distance) or not range_min < distance < range_max:
            continue
        angle = angle_min + index * angle_increment + yaw
        px, py = x + distance * math.cos(angle), y + distance * math.sin(angle)
        distance, angle = math.hypot(px, py), math.atan2(py, px)
        sectors['near'].append(distance)
        if abs(angle) < .5:
            sectors['front'].append(distance)
        if abs(abs(angle) - math.pi) < .5:
            sectors['back'].append(distance)
    return {name: min(values, default=99.) for name, values in sectors.items()}


if __name__ == '__main__' and len(sys.argv) == 3 and sys.argv[1] == '--apply':
    print(json.dumps(apply_on_robot(json.loads(sys.argv[2]))))
