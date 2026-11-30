import random
import math

import py_trees
from pico2d import load_image, load_font, draw_rectangle, get_canvas_width, get_canvas_height

import common
import game_framework

# 좀비 달리기 속력: km/h -> 픽셀/초
PIXEL_PER_METER = (10.0 / 0.3)  # 10 pixel 30 cm
RUN_SPEED_KMPH = 10.0  # Km / Hour
RUN_SPEED_MPM = (RUN_SPEED_KMPH * 1000.0 / 60.0)
RUN_SPEED_MPS = (RUN_SPEED_MPM / 60.0)
RUN_SPEED_PPS = (RUN_SPEED_MPS * PIXEL_PER_METER)
CHASE_DISTANCE_PX = 7.0 * PIXEL_PER_METER

PATROL_LOCATIONS = (
    (43, 274), (1118, 274), (1050, 494), (575, 804),
    (235, 991), (575, 804), (1050, 494), (1118, 274),
)

# 좀비 애니메이션 속도: 0.5초에 10프레임
TIME_PER_ACTION = 0.5
ACTION_PER_TIME = 1.0 / TIME_PER_ACTION
FRAMES_PER_ACTION = 10

ANIMATION_NAMES = ['Walk', 'Idle']


class SetTargetLocation(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super().__init__(name)
        self.blackboard = self.attach_blackboard_client()
        self.blackboard.register_key(key='target', access=py_trees.common.Access.WRITE)

    def get_target(self):
        return 1000, 1000

    def update(self):
        self.blackboard.target = self.get_target()
        return py_trees.common.Status.SUCCESS


class SetRandomLocation(SetTargetLocation):
    def get_target(self):
        return (
            random.randint(100, get_canvas_width() - 100),
            random.randint(100, get_canvas_height() - 100),
        )


class SetPatrolLocation(SetTargetLocation):
    def __init__(self, name, zombie):
        super().__init__(name)
        self.zombie = zombie

    def get_target(self):
        return PATROL_LOCATIONS[self.zombie.loc_no]


class MoveTo(py_trees.behaviour.Behaviour):
    def __init__(self, name, zombie):
        super().__init__(name)
        self.zombie = zombie
        self.blackboard = self.attach_blackboard_client()
        self.blackboard.register_key(key='target', access=py_trees.common.Access.READ)

    def update(self):
        zombie = self.zombie
        tx, ty = self.blackboard.target
        dx, dy = tx - zombie.x, ty - zombie.y
        distance = math.hypot(dx, dy)
        step = RUN_SPEED_PPS * game_framework.frame_time

        if distance <= step:
            zombie.x, zombie.y = tx, ty
            zombie.state = 'Idle'
            return py_trees.common.Status.SUCCESS

        zombie.state = 'Walk'
        zombie.dir = math.atan2(dy, dx)
        zombie.x += step * math.cos(zombie.dir)
        zombie.y += step * math.sin(zombie.dir)
        return py_trees.common.Status.RUNNING


class MoveToPatrol(MoveTo):
    def update(self):
        status = super().update()
        if status == py_trees.common.Status.SUCCESS:
            # 순찰 지점에 도착했을 때만 번호를 넘긴다.
            self.zombie.loc_no = (self.zombie.loc_no + 1) % len(PATROL_LOCATIONS)
        return status


class IsBoyNearby(py_trees.behaviour.Behaviour):
    def __init__(self, name, zombie):
        super().__init__(name)
        self.zombie = zombie

    def update(self):
        boy = common.boy
        if boy is not None and math.hypot(boy.x - self.zombie.x, boy.y - self.zombie.y) < CHASE_DISTANCE_PX:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class MoveToBoy(MoveTo):
    def __init__(self, name, zombie):
        super().__init__(name, zombie)
        self.blackboard.register_key(key='target', access=py_trees.common.Access.WRITE)

    def update(self):
        boy = common.boy
        self.blackboard.target = (int(boy.x), int(boy.y))
        return super().update()

    def terminate(self, new_status):
        if new_status == py_trees.common.Status.INVALID:
            self.zombie.state = 'Idle'


class Zombie:
    images = None
    font = None
    marker_image = None

    def load_images(self):
        if Zombie.images is None:
            Zombie.images = {
                name: [load_image(f'./zombie/{name} ({i}).png') for i in range(1, 11)]
                for name in ANIMATION_NAMES
            }
            Zombie.font = load_font('ENCR10B.TTF', 40)
            Zombie.marker_image = load_image('hand_arrow.png')

    def __init__(self, x=None, y=None, behavior='chase_or_patrol'):
        self.load_images()
        self.x = x if x is not None else random.randint(100, get_canvas_width() - 100)
        self.y = y if y is not None else random.randint(100, get_canvas_height() - 100)
        self.dir = 0.0  # 이동 방향 (라디안)
        self.speed = 0.0
        self.frame = random.randint(0, 9)
        self.state = 'Idle'
        self.ball_count = 0  # 주운 공의 개수
        self.loc_no = 0  # 지금 가는 순찰 지점의 번호
        self.behavior = behavior

        self.blackboard = py_trees.blackboard.Client(name='Zombie')
        self.blackboard.register_key(key='target', access=py_trees.common.Access.READ)
        self.bt = py_trees.trees.BehaviourTree(self.build_behavior_tree(behavior))
        self.bt_snapshot = ''

    def build_chase_tree(self):
        return py_trees.composites.Sequence('Chase', memory=False, children=[
            IsBoyNearby('Is Boy Nearby', self),
            MoveToBoy('Move To Boy', self),
        ])

    def build_behavior_tree(self, behavior):
        match behavior:
            case 'move_to_target':
                root = py_trees.composites.Sequence('Move To Target', memory=True, children=[
                    SetTargetLocation('Set Target Location'),
                    MoveTo('Move To', self),
                ])
            case 'wander' | 'chase_or_wander':
                root = py_trees.composites.Sequence('Wander', memory=True, children=[
                    SetRandomLocation('Set Random Location'),
                    MoveTo('Move To', self),
                ])
            case 'chase':
                root = self.build_chase_tree()
            case 'patrol' | 'chase_or_patrol':
                root = py_trees.composites.Sequence('Patrol', memory=True, children=[
                    SetPatrolLocation('Set Patrol Location', self),
                    MoveToPatrol('Move To', self),
                ])
            case _:
                raise ValueError(f'Unknown behavior: {behavior}')

        if behavior in ('chase_or_wander', 'chase_or_patrol'):
            root = py_trees.composites.Selector(f'Chase or {root.name}', memory=False, children=[
                self.build_chase_tree(),
                root,
            ])
        return root

    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION
        if self.behavior == 'move_to_target' and self.bt.root.status == py_trees.common.Status.SUCCESS:
            return

        self.bt.tick()
        snapshot = py_trees.display.ascii_tree(self.bt.root, show_status=True)
        if snapshot != self.bt_snapshot:
            print(snapshot)
            self.bt_snapshot = snapshot

    def draw(self):
        image = Zombie.images[self.state][int(self.frame)]
        if math.cos(self.dir) < 0:  # 왼쪽을 향하고 있으면 좌우 반전
            image.composite_draw(0, 'h', self.x, self.y, 100, 100)
        else:
            image.draw(self.x, self.y, 100, 100)
        Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
        if self.blackboard.exists('target'):
            tx, ty = self.blackboard.target
            Zombie.marker_image.draw(tx + 25, ty - 25)  # 목표 위치 표시
        draw_rectangle(*self.get_bb())

    # 바운딩 박스: (left, bottom, right, top)
    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

    def handle_collision(self, group, other):
        if group == 'zombie:ball':
            self.ball_count += 1
