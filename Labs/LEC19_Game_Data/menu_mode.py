import tomllib
from pathlib import Path

from pico2d import *
import game_framework
import play_mode

from ground import Ground
from boy import Boy
from ball import Ball
from zombie import Zombie

menu = None


def init():
    global menu
    menu = load_image('menu.png')


def finish():
    global menu
    menu = None


def pause():
    pass


def resume():
    pass


# [N] 새 게임: 게임 월드를 새로 만든다.
def create_new_world():
    with Path(__file__).with_name('zombie_data.toml').open('rb') as file:
        zombies = [Zombie(**data) for data in tomllib.load(file)['zombies']]

    balls = [Ball() for _ in range(30)]
    play_mode.set_world(Ground(), Boy(), zombies, balls)


def handle_events():
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_n:
            print('Create New World!')
            create_new_world()
            game_framework.change_mode(play_mode)
            return  # 모드를 바꿨으므로 남은 이벤트는 처리하지 않는다.
        elif event.type == SDL_KEYDOWN and event.key == SDLK_l:
            if play_mode.load_saved_world():
                game_framework.change_mode(play_mode)
                return


def update():
    pass


def render():
    clear_canvas()
    menu.draw(get_canvas_width() // 2, get_canvas_height() // 2)
    update_canvas()
