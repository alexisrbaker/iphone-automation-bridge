import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

from recognize import MISSING, analyze, board_is_complete, classify, tile_crops


def fixture(palette=0, highlight=False, animate=False):
    image = Image.new("RGB", (479, 1033), (30, 35, 40))
    draw = ImageDraw.Draw(image)
    types = np.array([
        [0,1,2,3,4,0], [1,2,3,4,0,1], [2,3,4,0,1,2],
        [3,4,0,1,2,3], [4,0,1,2,3,4], [0,1,2,3,4,0],
        [1,2,3,4,0,1], [2,3,4,0,1,2],
    ])
    colors = ([(220,45,45),(30,200,80),(55,100,230),(230,180,35),(190,60,190)]
              if not palette else
              [(60,200,215),(240,105,45),(125,220,60),(220,75,155),(85,90,225)])
    for y in range(8):
        for x in range(6):
            if (y, x) in MISSING:
                continue
            cx, cy = 55 + 73.5*x, 296 + 73.5*y
            tile, bg = int(types[y, x]), 55 + (x*7 + y*11) % 18
            fill = (bg, bg, bg+4)
            draw.rounded_rectangle((cx-32,cy-32,cx+32,cy+32), radius=8, fill=fill)
            color = colors[tile]
            if not palette:
                if tile == 0:
                    draw.ellipse((cx-21,cy-21,cx+21,cy+21), fill=color)
                elif tile == 1:
                    draw.rounded_rectangle((cx-19,cy-19,cx+19,cy+19), radius=5, fill=color)
                elif tile == 2:
                    draw.polygon([(cx,cy-23),(cx+22,cy+18),(cx-22,cy+18)], fill=color)
                elif tile == 3:
                    draw.polygon([(cx,cy-23),(cx+23,cy),(cx,cy+23),(cx-23,cy)], fill=color)
                else:
                    draw.ellipse((cx-22,cy-22,cx+22,cy+22), fill=color)
                    draw.ellipse((cx-11,cy-11,cx+11,cy+11), fill=fill)
            elif tile == 0:
                draw.polygon([(cx-18,cy-20),(cx+12,cy-22),(cx+23,cy),(cx+12,cy+22),(cx-18,cy+20),(cx-23,cy)], fill=color)
            elif tile == 1:
                draw.ellipse((cx-21,cy-21,cx+21,cy+21), fill=color)
                draw.ellipse((cx-8,cy-8,cx+8,cy+8), fill=fill)
            elif tile == 2:
                draw.polygon([(cx,cy-23),(cx+6,cy-8),(cx+22,cy-7),(cx+10,cy+3),(cx+14,cy+20),(cx,cy+10),(cx-14,cy+20),(cx-10,cy+3),(cx-22,cy-7),(cx-6,cy-8)], fill=color)
            elif tile == 3:
                draw.rectangle((cx-7,cy-22,cx+7,cy+22), fill=color)
                draw.rectangle((cx-22,cy-7,cx+22,cy+7), fill=color)
            else:
                draw.polygon([(cx,cy-23),(cx+21,cy-8),(cx+13,cy+20),(cx-13,cy+20),(cx-21,cy-8)], fill=color)
            if highlight and (x+y) % 4 == 0:
                draw.ellipse((cx-28,cy-28,cx+28,cy+28), outline=(245,245,255), width=4)
                draw.line((cx-5,cy-20,cx+7,cy-9), fill=(255,255,255), width=3)
            if animate and (x+y) % 7 == 0:
                draw.line((cx-9,cy-4,cx+10,cy+4), fill=(255,255,255), width=4)
    return image, types


class RecognitionTests(unittest.TestCase):
    def assert_same_classes(self, board, truth):
        for y in range(8):
            for x in range(6):
                if (y, x) in MISSING:
                    continue
                for yy in range(8):
                    for xx in range(6):
                        if (yy, xx) in MISSING:
                            continue
                        self.assertEqual(board[y][x] == board[yy][xx],
                                         truth[y, x] == truth[yy, xx])

    def test_fixture_geometry_and_playable_cells(self):
        image, _ = fixture()
        self.assertEqual(len(list(tile_crops(image))), 46)
        board, _ = analyze(image)
        self.assertTrue(board_is_complete(board))
        self.assertIsNone(board[0][0])
        self.assertIsNone(board[7][5])

    def test_board_completeness_does_not_assume_icon_count(self):
        board = [[y*6+x for x in range(6)] for y in range(8)]
        board[0][0] = board[7][5] = None
        self.assertTrue(board_is_complete(board))
        board[2][3] = None
        self.assertFalse(board_is_complete(board))

    def test_icon_sets_are_learned_per_round(self):
        for palette in (0, 1):
            image, truth = fixture(palette=palette)
            self.assert_same_classes(analyze(image)[0], truth)

    def test_highlights_animations_and_brightness(self):
        image, truth = fixture(highlight=True, animate=True)
        for factor in (0.8, 1.2):
            changed = ImageEnhance.Brightness(image).enhance(factor)
            self.assert_same_classes(analyze(changed)[0], truth)

    def test_rare_special_tiles_are_not_forced_into_other_classes(self):
        crops = [np.zeros((48,48,3),dtype=np.float32) for _ in range(5)]
        for i, crop in enumerate(crops):
            crop[5+i:20+i,5:20,i%3] = 0.8
        labels, _ = classify(crops)
        self.assertEqual(len(set(labels)), 5)

    def test_supplied_screenshots_recognize_repeated_icons(self):
        fixtures = Path(__file__).parent / "fixtures"
        for filename in ("board_real_1.png", "board_real_2.png"):
            with self.subTest(filename=filename):
                board, _ = analyze(Image.open(fixtures / filename))
                self.assertTrue(board_is_complete(board))
                classes = {board[y][x] for y in range(8) for x in range(6)
                           if (y, x) not in MISSING}
                self.assertGreaterEqual(len(classes), 4)
                self.assertLessEqual(len(classes), 12)

        # The first row of the second screenshot has three copies of the same
        # cocktail icon, including one with a selection highlight over it.
        board, _ = analyze(Image.open(fixtures / "board_real_2.png"))
        self.assertEqual(board[0][1], board[0][2])
        self.assertEqual(board[0][1], board[0][4])

    def test_board_can_have_more_than_twelve_icon_classes(self):
        board = [[y*6+x for x in range(6)] for y in range(8)]
        board[0][0] = board[7][5] = None
        self.assertGreater(len({board[y][x] for y in range(8) for x in range(6)
                                if (y,x) not in MISSING}), 12)
        self.assertTrue(board_is_complete(board))


if __name__ == "__main__":
    unittest.main()




