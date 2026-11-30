import pickle
from pathlib import Path
from tempfile import TemporaryDirectory

from pico2d import *
import game_world
import game_framework
import common
from ball import Ball
from boy import Boy
from ground import Ground
from zombie import Zombie


SAVE_FILE = Path(__file__).with_name('save.pkl')


class SaveReader(pickle.Unpickler):
    def find_class(self, module, name):
        for cls in (Boy, Zombie, Ball):
            if (module, name) == (cls.__module__, cls.__name__):
                return cls
        raise pickle.UnpicklingError('세이브에는 게임 데이터만 사용할 수 있음')


def set_world(ground, boy, zombies, balls):
    finish()
    common.boy = boy
    game_world.add_object(ground, 0)
    game_world.add_objects(balls)
    game_world.add_object(boy)
    game_world.add_objects(zombies)
    game_world.add_collision_pair('boy:ball', boy, None)
    for zombie in zombies:
        game_world.add_collision_pair('zombie:ball', zombie, None)
    for ball in balls:
        game_world.add_collision_pair('boy:ball', None, ball)
        game_world.add_collision_pair('zombie:ball', None, ball)


def save_game():
    data = {'boy': common.boy, 'zombies': [], 'balls': []}
    for layer in game_world.world:
        for obj in layer:
            if isinstance(obj, Zombie):
                data['zombies'].append(obj)
            elif isinstance(obj, Ball):
                data['balls'].append(obj)

    # 저장을 끝낸 뒤에만 이전 세이브를 교체한다.
    with TemporaryDirectory(dir=SAVE_FILE.parent) as folder:
        temp_file = Path(folder) / SAVE_FILE.name
        with temp_file.open('wb') as file:
            pickle.dump(data, file)
        temp_file.replace(SAVE_FILE)


def saved_object(value, cls):
    if isinstance(value, cls):
        return value
    # 이전 save.pkl은 객체 대신 상태 딕셔너리를 담고 있다.
    if not isinstance(value, dict):
        raise ValueError('잘못된 세이브 데이터')
    obj = cls.__new__(cls)
    obj.__setstate__(value)
    return obj


def load_saved_world():
    reader = None
    zombies = []
    try:
        with SAVE_FILE.open('rb') as file:
            reader = SaveReader(file)
            data = reader.load()
        ground = Ground()
        boy = saved_object(data['boy'], Boy)
        # 저장 당시 떼지 않았던 방향키로 소년이 혼자 달리지 않게 한다.
        if common.boy is not None:
            boy.pressed_keys.update(common.boy.pressed_keys)
        boy.update_direction()
        balls = [saved_object(ball, Ball) for ball in data['balls']]
        for value in data['zombies']:
            zombies.append(saved_object(value, Zombie))
    except FileNotFoundError:
        print('저장된 게임이 없음')
        return False
    except (OSError, EOFError, pickle.UnpicklingError, KeyError, TypeError, ValueError) as error:
        # 파일 뒷부분이 손상됐을 때 앞에서 복원한 좀비의 블랙보드도 해제한다.
        if reader is not None:
            zombies.extend(obj for obj in reader.memo.copy().values()
                           if isinstance(obj, Zombie) and hasattr(obj, 'bt'))
        for zombie in set(zombies):
            zombie.release_blackboard()
        print('게임 불러오기 실패:', error)
        return False

    set_world(ground, boy, zombies, balls)
    print('게임 불러오기 완료:', SAVE_FILE.name)
    return True


def handle_events():
    event_list = get_events()
    for event in event_list:
        if event.type == SDL_QUIT:
            game_framework.quit()
            return
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_s:
            try:
                save_game()
                print('게임 저장 완료:', SAVE_FILE.name)
            except OSError as error:
                print('게임 저장 실패:', error)
        elif event.type == SDL_KEYDOWN and event.key == SDLK_l:
            load_saved_world()
        else:
            common.boy.handle_event(event)


def init():
    pass


def pause():
    common.boy.pause()


def resume():
    pass


def finish():
    for layer in game_world.world:
        for obj in layer:
            if isinstance(obj, Zombie):
                obj.release_blackboard()
    game_world.clear()
    common.boy = None


def update():
    game_world.update()
    game_world.handle_collisions()  # 모든 객체를 움직인 다음 충돌을 검사한다.


def render():
    clear_canvas()
    game_world.render()
    update_canvas()
