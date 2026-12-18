"""TwistStamped 형식 실습. 기본 속도와 회전은 모두 0이다."""

from l1_basics.param_circle import main as run_circle


def main(args=None):
    run_circle(args, stamped=True)


if __name__ == '__main__':
    main()
