"""Course-script discovery and the number-only connection profile."""
from pathlib import Path
import ipaddress
import re


def robot_number(host):
    match=re.fullmatch(r'tb3-(\d{1,3})(?:\.local)?',str(host))
    return int(match[1]) if match else None


def number_profile(number,previous=None):
    if not re.fullmatch(r'\d{1,3}',str(number).strip()):raise ValueError('로봇 번호를 숫자로 입력하세요.')
    number=int(str(number).strip())
    if not 1<=number<=202:raise ValueError('로봇 번호는 1~202 범위입니다. ROS 도메인은 30+번호를 사용합니다.')
    host=f'tb3-{number:02d}'
    ip=(previous or {}).get('ip','') if (previous or {}).get('host')==host else ''
    return {'host':host,'user':host,'ip':ip,'domain':30+number}


def discovery_script():
    for path in (Path.home()/'l1_materials/tb3_setup/find_robot.sh',Path(__file__).parent/'tools/find_robot.sh'):
        if path.is_file():return path
    return None


def parse_robot_rows(output,host):
    """Accept exact, complete table rows; never use another numbered robot."""
    rows=[]
    for line in output.splitlines():
        columns=line.split()
        if len(columns)<3 or columns[1].removesuffix('.local')!=host:continue
        try:address=str(ipaddress.IPv4Address(columns[0]))
        except ValueError:continue
        if not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}',columns[2]):continue
        if address not in [row['ip'] for row in rows]:rows.append({'ip':address,'name':host,'mac':columns[2].lower()})
    return rows


def prime_wifi_neighbours(cidr,probe):
    """Unprivileged ARP refresh when the environment forbids ICMP sockets."""
    from concurrent.futures import ThreadPoolExecutor
    interface=ipaddress.ip_interface(cidr)
    if interface.network.num_addresses>1024:raise ValueError('Wi-Fi 검색 대역이 너무 큽니다.')
    with ThreadPoolExecutor(max_workers=32) as pool:
        list(pool.map(probe,(str(ip) for ip in interface.network.hosts() if ip!=interface.ip)))
