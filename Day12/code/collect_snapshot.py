"""Freeze Day12 source/evidence locally. No network, serial, or robot commands."""
from pathlib import Path
import gzip
import hashlib
import json
import re
import shutil
from urllib.parse import unquote

REPO = Path(__file__).resolve().parents[2]
DEST = Path(__file__).resolve().parent
SOURCE = REPO / 'TurtleRider'
SNAPSHOT = DEST / 'snapshot'


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def main():
    # Explicit source allowlist: never archive credentials, runtime config,
    # session recordings, caches, or build directories.
    for path in SOURCE.iterdir():
        if path.is_file() and not path.name.startswith('.') and (
            path.suffix in {'.py', '.sh'} or path.name in {
                'README.md', 'manipulator_config.json', 'robot_geometry.json', 'LICENSE'
            }
        ):
            copy(path, SNAPSHOT / 'TurtleRider' / path.name)
    suffixes = {'.py', '.sh', '.h', '.hpp', '.cpp', '.inc', '.patch', '.xml',
                '.rst', '.txt', '.md', '.html', '.css', '.js', '.cjs', '.json',
                '.opencr', '.bin'}
    for folder in ['web', 'tests', 'tools', 'firmware', 'manipulator_firmware',
                   'manipulator_hardware/turtlebot3_manipulation_hardware']:
        base = SOURCE / folder
        for path in base.rglob('*'):
            relative = path.relative_to(SOURCE)
            if not path.is_file() or any(part.startswith('.') or part == '__pycache__'
                                         for part in relative.parts):
                continue
            if folder == 'manipulator_firmware' and path.suffix == '.json' and path.name != 'manifest.json':
                continue
            if path.suffix in suffixes or path.name in {'opencr_ld', 'LICENSE'}:
                copy(path, SNAPSHOT / 'TurtleRider' / relative)
    # Keep the original relative layout required by the firmware builder.
    legacy = REPO / 'Day11/code/manipulator_joint1_zero'
    for name in ['build.py', 'add_gentle_release.py', 'gentle_release.cpp.inc',
                 'Joint1Zero.h', 'test_mapping.cpp', 'uploader_raw_serial.patch']:
        copy(legacy / name, SNAPSHOT / 'Day11/code/manipulator_joint1_zero' / name)
    evidence = DEST / 'evidence'
    selections = {
        'appendix_result.json': REPO / 'Day11/code/manipulator_appendix/result.json',
        'appendix_final_readback.json': REPO / 'Day11/code/manipulator_appendix/final_readback.json',
        'joint1_motion_result.json': legacy / 'motion_result.json',
        'joint1_status.json': legacy / 'status.json',
        'joint1_serial_crc_test.json': legacy / 'serial_crc_test.json',
        'manipulator_setup_status.json': REPO / 'Day11/code/manipulator_setup_status.json',
    }
    for name in ['manifest.json', 'installed.json', 'verification.json',
                 'physical_result.json', 'physical_linkloss.json', 'before_install_release.json']:
        selections['trarm4_' + name] = SOURCE / 'manipulator_firmware' / name
    for target, source in selections.items():
        copy(source, evidence / target)
    latest_build = SOURCE / 'manipulator_hardware/build_latest.log'
    if latest_build.exists():
        copy(latest_build, evidence / 'slider_build_latest.log')
    evidence.mkdir(parents=True, exist_ok=True)
    with (evidence / 'physical_trial.jsonl.gz').open('wb') as output:
        with gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0) as stream:
            stream.write((SOURCE / 'manipulator_firmware/physical_trial.jsonl').read_bytes())
    # Safe local unit checks already completed; never run a power script here.
    test = Path('/tmp/kant-day12-new-feature-tests.log')
    if test.exists():
        copy(test, evidence / 'local_feature_tests.log')
    for source, target in [
        ('/tmp/turtlerider-power-p9ufwbxi.log', 'power_earlier_accepted.log'),
        ('/tmp/turtlerider-power-0pwd2s89.log', 'power_later_auth_failure_1.log'),
        ('/tmp/turtlerider-power-yqtjrerb.log', 'power_later_auth_failure_2.log'),
    ]:
        if Path(source).exists():
            copy(Path(source), evidence / target)
    # Preserve local files linked by the original READMEs as well, so their
    # relative documentation/evidence links remain usable in the snapshot.
    pending = list(SNAPSHOT.rglob('*.md'))
    visited = set()
    while pending:
        path = pending.pop()
        if path in visited:
            continue
        visited.add(path)
        original = REPO / path.relative_to(SNAPSHOT)
        for target in re.findall(r'!?\[[^\]]*\]\(([^\s)]+)(?:\s+[^)]*)?\)', path.read_text()):
            target = unquote(target.split('#', 1)[0])
            if not target or '://' in target or target.startswith('/'):
                continue
            source = (original.parent / target).resolve()
            if not source.is_relative_to(REPO) or not source.is_file():
                continue
            relative = source.relative_to(REPO)
            if any(part.startswith('.') or part in {'sessions', '__pycache__'} for part in relative.parts):
                continue
            destination = SNAPSHOT / relative
            if not destination.exists():
                copy(source, destination)
                if destination.suffix == '.md':
                    pending.append(destination)
    files = []
    for path in sorted(SNAPSHOT.rglob('*')):
        if path.is_file():
            files.append({'path': str(path.relative_to(SNAPSHOT)), 'bytes': path.stat().st_size,
                          'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {
        'date': '2026-12-15', 'lesson': 'Day12', 'scope': 'local only',
        'maintained_source': '../../TurtleRider',
        'excluded': ['.ssh-password', 'config.json', 'controls.json', 'sessions', '__pycache__'],
        'files': files,
    }
    (DEST / 'source_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print('Source snapshot:', len(files), 'files;', sum(row['bytes'] for row in files), 'bytes')
    print('Local only. No git, SSH, firmware upload, or robot movement.')


if __name__ == '__main__':
    main()
