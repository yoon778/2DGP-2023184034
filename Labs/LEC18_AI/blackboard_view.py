from pico2d import get_canvas_height, load_font, load_image
from py_trees.blackboard import Blackboard


class BlackboardView:
    def __init__(self):
        self.image = load_image('blackboard.png')
        self.title_font = load_font('ENCR10B.TTF', 24)
        self.font = load_font('ENCR10B.TTF', 20)
        self.x = 10 + self.image.w // 2
        self.y = get_canvas_height() - 10 - self.image.h // 2

    def update(self):
        pass

    def draw(self):
        self.image.draw(self.x, self.y)
        left = self.x - self.image.w // 2 + 25
        top = self.y + self.image.h // 2 - 35
        color = (240, 240, 225)
        self.title_font.draw(left, top, 'BLACKBOARD', color)
        for i, (key, value) in enumerate(sorted(Blackboard.storage.items())):
            self.font.draw(left, top - 39 - i * 26, f'{key}: {value}', color)
