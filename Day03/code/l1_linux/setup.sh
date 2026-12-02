#!/usr/bin/env bash
set -eu

destination=${1:-"$PWD/l1_linux-practice"}
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

if ! mkdir -- "$destination"; then
    printf '새 연습 폴더 경로를 지정하세요.\n' >&2
    exit 1
fi

mkdir -p -- "$destination"/{docs,logs,data,scripts,trash,answers,deep/a/b/c}
printf '리눅스 실습 폴더입니다.\n' > "$destination/docs/readme.txt"
for day in 1 2; do
    cat > "$destination/logs/robot_day$day.log" <<'LOG'
[INFO] robot start
[ERROR] motor 1 timeout
[INFO] battery 11.8V
[ERROR] lidar not found
[WARN] battery 11.1V
[ERROR] motor 2 timeout
LOG
done

printf 't,x,y\n0,0.0,0.0\n1,0.1,0.0\n2,0.2,0.1\n' > "$destination/data/old_name.csv"
touch "$destination/trash/tmp1.txt" "$destination/trash/tmp2.txt"
install -m 644 -- "$script_dir/hello.sh" "$script_dir/busy.py" "$destination/scripts/"
printf 'L1-PRACTICE-EXAMPLE\n' > "$destination/deep/a/b/c/secret_code.txt"
printf '생성 완료: %s\n' "$destination"
