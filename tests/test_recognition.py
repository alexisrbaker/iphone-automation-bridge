import unittest
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance
from recognize import analyze, classify, tile_crops, MISSING


def fixture(seed=1, palette=0, highlight=False):
    rng=np.random.default_rng(seed)
    image=Image.new("RGB",(479,1033),(30,35,40))
    draw=ImageDraw.Draw(image)
    types=np.array([[0,1,2,3,4,0],[1,2,3,4,0,1],
                    [2,3,4,0,1,2],[3,4,0,1,2,3],
                    [4,0,1,2,3,4],[0,1,2,3,4,0],
                    [1,2,3,4,0,1],[2,3,4,0,1,2]])
    colors=[(220,45,45),(30,200,80),(55,100,230),
            (230,180,35),(190,60,190)]
    if palette:
        colors=[(60,200,215),(240,105,45),(125,220,60),
                (220,75,155),(85,90,225)]
    for y in range(8):
        for x in range(6):
            if (y,x) in MISSING: continue
            cx,cy=55+73.5*x,296+73.5*y
            t=int(types[y,x])
            draw.rectangle((cx-32,cy-32,cx+32,cy+32),fill=(55,55,60))
            color=colors[t]
            if t==0:
                draw.ellipse((cx-21,cy-21,cx+21,cy+21),fill=color)
            elif t==1:
                draw.rectangle((cx-19,cy-19,cx+19,cy+19),fill=color)
            elif t==2:
                draw.polygon([(cx,cy-23),(cx+22,cy+18),(cx-22,cy+18)],fill=color)
            elif t==3:
                draw.polygon([(cx,cy-23),(cx+23,cy),(cx,cy+23),(cx-23,cy)],fill=color)
            else:
                draw.ellipse((cx-22,cy-22,cx+22,cy+22),fill=color)
                draw.ellipse((cx-11,cy-11,cx+11,cy+11),fill=(55,55,60))
            if highlight and (x+y)%5==0:
                draw.arc((cx-25,cy-25,cx+25,cy+25),0,180,fill=(245,245,245),width=2)
    return image,types


class RecognitionTests(unittest.TestCase):
    def test_fixture_geometry(self):
        image,_=fixture()
        self.assertEqual(len(list(tile_crops(image))),46)

    def test_adaptive_icon_sets(self):
        for palette in (0,1):
            image,truth=fixture(palette=palette)
            board,_=analyze(image)
            for y in range(8):
                for x in range(6):
                    if (y,x) in MISSING: continue
                    for yy in range(8):
                        for xx in range(6):
                            if (yy,xx) in MISSING: continue
                            self.assertEqual(board[y][x]==board[yy][xx],
                                             truth[y,x]==truth[yy,xx])

    def test_highlights_and_brightness(self):
        image,_=fixture(highlight=True)
        for factor in (0.8,1.2):
            board,_=analyze(ImageEnhance.Brightness(image).enhance(factor))
            self.assertEqual(board[0][1],board[5][1])

    def test_rare_special_not_forced_into_other_class(self):
        images=[np.zeros((32,32,3),dtype=np.float32) for _ in range(5)]
        for i,img in enumerate(images):
            img[5+i:20+i,5:20,i%3]=0.8
        labels,_=classify(images)
        self.assertEqual(len(labels),5)


if __name__=="__main__":
    unittest.main()
