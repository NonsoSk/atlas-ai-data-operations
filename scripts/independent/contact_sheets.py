import argparse
from pathlib import Path
from PIL import Image, ImageDraw

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('phase')
    args=ap.parse_args()
    base=Path('data/independent-audit-ui')/args.phase
    out=Path('evidence/independent/ui')/args.phase
    for width,tile in [(1440,400),(1280,360),(768,225),(390,145)]:
        files=sorted(base.glob(f'*-{width}.jpg'))
        if not files: continue
        size=Image.open(files[0]).size
        height=round(tile*size[1]/size[0])
        board=Image.new('RGB',(tile*5,(height+22)*3),'white')
        for index,src in enumerate(files):
            x,y=index%5*tile,index//5*(height+22)
            with Image.open(src) as im: board.paste(im.resize((tile,height),Image.Resampling.LANCZOS),(x,y+22))
            ImageDraw.Draw(board).text((x+4,y+3),src.stem,fill='black')
        board.save(out/f'contact-{width}.jpg',quality=85)
if __name__=='__main__':main()
