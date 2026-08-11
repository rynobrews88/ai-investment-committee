from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)


def font(size=28, bold=False):
    choices = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in choices:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def box(draw, xy, text, fill, outline=(30,30,30), radius=18, f=None):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=2)
    f = f or font(24, True)
    left, top, right, bottom = xy
    bbox = draw.multiline_textbbox((0,0), text, font=f, align="center")
    tw, th = bbox[2]-bbox[0], bbox[3]-bbox[1]
    draw.multiline_text(((left+right-tw)/2, (top+bottom-th)/2), text, font=f, fill=(20,20,20), align="center")


def arrow(draw, start, end, width=4):
    draw.line([start, end], fill=(60,60,60), width=width)
    import math
    angle = math.atan2(end[1]-start[1], end[0]-start[0])
    size = 12
    for delta in (2.55, -2.55):
        p=(end[0]+size*math.cos(angle+delta), end[1]+size*math.sin(angle+delta))
        draw.line([end,p], fill=(60,60,60), width=width)


def interactions():
    im=Image.new("RGB",(1500,900),(250,250,250)); d=ImageDraw.Draw(im)
    d.text((50,35),"AI Investment Committee: control boundaries",font=font(38,True),fill=(20,20,20))
    specs=[
        ((70,180,330,300),"Fundamental\nAgent",(232,241,255)),
        ((390,180,650,300),"Macro\nAgent",(232,241,255)),
        ((710,180,970,300),"News / Catalyst\nAgent",(232,241,255)),
        ((1030,180,1290,300),"Quant\nAgent",(232,241,255)),
        ((510,390,790,510),"Risk Officer\n(qualitative)",(255,242,214)),
        ((510,590,790,710),"Portfolio\nManager",(236,232,255)),
        ((960,590,1260,710),"Deterministic\nRisk Engine",(225,248,230)),
        ((960,770,1260,860),"Human Approval",(255,225,225)),
    ]
    for s in specs: box(d,*s)
    for x in (200,520,840,1160): arrow(d,(x,300),(650,390))
    arrow(d,(650,510),(650,590)); arrow(d,(790,650),(960,650)); arrow(d,(1110,710),(1110,770))
    d.text((80,775),"Agents research and recommend.\nCode constrains risk.\nA human authorizes execution.",font=font(27,True),fill=(25,25,25))
    im.save(DOCS/"agent-interactions.png")


def sequence():
    im=Image.new("RGB",(1500,900),(250,250,250)); d=ImageDraw.Draw(im)
    d.text((50,35),"One committee run",font=font(38,True),fill=(20,20,20))
    items=[
        ("Structured\nmarket snapshot",(70,145,330,255),(232,241,255)),
        ("4 analysts\nrun in parallel",(430,145,690,255),(232,241,255)),
        ("Risk\nreview",(790,145,1050,255),(255,242,214)),
        ("Portfolio\nproposal",(1150,145,1410,255),(236,232,255)),
        ("Hard risk\nrules",(1150,365,1410,475),(225,248,230)),
        ("SQLite\naudit trail",(790,365,1050,475),(240,240,240)),
        ("Pending human\napproval",(430,365,690,475),(255,225,225)),
        ("Paper\nfill",(70,365,330,475),(225,248,230)),
        ("Outcome +\nagent grading",(70,650,330,760),(240,240,240)),
    ]
    for text,xy,fill in items: box(d,xy,text,fill)
    for start,end in [((330,200),(430,200)),((690,200),(790,200)),((1050,200),(1150,200)),((1280,255),(1280,365)),((1150,420),(1050,420)),((790,420),(690,420)),((430,420),(330,420)),((200,475),(200,650))]: arrow(d,start,end)
    d.text((430,665),"No agent can skip the approval gate.\nNo live broker exists in v0.1.",font=font(30,True),fill=(25,25,25))
    im.save(DOCS/"agent-sequence.png")


if __name__ == "__main__":
    interactions(); sequence(); print("generated diagrams")
