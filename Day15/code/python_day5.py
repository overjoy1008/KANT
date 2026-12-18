"""Python 18~21단원 복습. 오전에 기록한 센서 좌표로 연습한다."""

from collections import Counter
from pathlib import Path
import re
from tempfile import TemporaryDirectory


def palindrome(text):
    letters = ''.join(c for c in text.casefold() if c.isalnum())
    return letters == letters[::-1]


def ngrams(text, n):
    if n < 1:
        raise ValueError('n은 1 이상이어야 합니다.')
    return [text[i:i + n] for i in range(len(text) - n + 1)]


def main():
    log = Path(__file__).with_name('p34-sensor-log.txt')
    counts = {}
    points = []
    for line in log.read_text(encoding='utf-8').splitlines():
        match = re.search(r'\(([-.0-9]+), ([-.0-9]+)\)', line)
        if match is None:
            raise ValueError(f'좌표를 확인하세요. {line}')
        point = tuple(map(float, match.groups()))
        points.append(point)
        counts[point] = counts.get(point, 0) + 1

    unique = set(points)
    assert sum(counts.values()) == len(points) and unique == set(counts)
    print('출력 횟수', len(points), '서로 다른 표시 좌표', len(unique))
    print('가장 많이 보인 위치', max(counts, key=counts.get))
    print('연속으로 같은 좌표인 횟수', sum(a == b for a, b in zip(points, points[1:])))

    with TemporaryDirectory() as folder:
        path = Path(folder) / 'summary.txt'
        summary = '\n'.join(f'{p} {count}회' for p, count in counts.items())
        path.write_text(summary, encoding='utf-8')
        assert path.read_text(encoding='utf-8') == summary

    assert palindrome('기러기') and not palindrome('거북이')
    print('회문 검사', palindrome('기러기'))
    print('두 글자씩 묶은 결과', dict(Counter(ngrams('거북이거북이', 2))))


if __name__ == '__main__':
    main()
