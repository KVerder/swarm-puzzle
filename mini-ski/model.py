"""Hamax-inspired display miniature, millimetres. Print the plate and runner flat."""
from math import cos, pi, sqrt
from pathlib import Path
from mesh import write_ski

OUT = Path(__file__).parent
MOUNT_Z = 3.2
STRAP_SLOTS = ((82,92),(122,132))

def ease(t):
    return .5-.5*cos(pi*max(0,min(1,t)))

def runner(x,lane):
    u=lane/20
    # Sidecut with spatula and tail blended into elliptical end caps.
    half=18.8-1.8*ease(x/74)+4.8*ease((x-125)/55)
    if x<14:
        half*=sqrt(1-((14-x)/14.04)**2)
    if x>192:
        half*=sqrt(1-((x-192)/18.04)**2)
    rocker=16*max(0,(x-163)/47)**2+3*max(0,(24-x)/24)**2
    edge=.85*ease((abs(u)-.85)/.15)
    groove=.65*(1-ease(abs(u)/.12))
    rib=ease((abs(x-102)-50)/15)*(1-ease(abs(abs(u)-.45)/.16))
    return (x,half*u,rocker+groove),(x,half*u,rocker+MOUNT_Z-edge+rib)

def footbed(x,lane):
    u=lane/20
    # Move the rear wall forwards at the cheeks; round the toe in plan view.
    s=x+7*u*u*(1-ease((x-60)/22))-6*u*u*ease((x-131)/14)
    half=13.8+2.5*ease((x-72)/12)+.5*ease((x-110)/12)
    side=ease((abs(u)-.70)/.17)
    heel=1-ease((x-62)/2)
    cheek=1-ease((x-63)/23)
    rim=1-ease((abs(u)-.93)/.07)*.22
    h=4+17*max(heel,side*cheek)*rim
    if x<62:
        h-=1.2*(1-ease((x-60)/2))
    # Arched passages under the footbed allow threading after assembly.
    relief=max(min(ease((x-a+3)/3),ease((b+3-x)/3)) for a,b in STRAP_SLOTS)
    return (s,half*u,2.1*relief),(s,half*u,h)

def slot(x,lane):
    return 15<abs(lane)<19 and any(a<=x<b for a,b in STRAP_SLOTS)

if __name__=='__main__':
    write_ski(OUT/'mini-ski.stl',0,210,list(range(-20,21)),runner,lambda x,y:False)
    write_ski(OUT/'heel-cup-footbed.stl',60,144,list(range(-20,21)),footbed,slot)
def pole(x,lane):
    # Flat-backed grip, shaft, basket and blunt tip print in one piece.
    profile = [(0,1.4),(2,2),(9,2),(10,9),(12,9),(15,2.4),
               (103,2.4),(106,4.4),(126,4.4),(128,3)]
    for (a,r),(b,s) in zip(profile,profile[1:]):
        if a<=x<=b:
            radius = r+(s-r)*(x-a)/(b-a)
            break
    y = radius*lane
    height = min(6,1.5+radius)*(1-.50*abs(lane))
    return (x,y,0),(x,y,height)

if __name__=='__main__':
    write_ski(Path(__file__).with_name('mini-pole.stl'),0,128,[-1,0,1],pole,
              lambda x,lane: False)
