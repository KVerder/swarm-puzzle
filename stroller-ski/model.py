"""Generate millimetre STL files for a stationary wheel-fit mock-up."""
from pathlib import Path
from math import sqrt
from mesh import write_ski

WHEEL_WIDTH = 45  # Provisional. Replace with measured front tyre width in mm.
WHEEL_DIAMETER = 250  # Published approximate mono4 pneumatic front wheel OD.
CLEARANCE = 2
OUT = Path(__file__).parent

def section(x):
    # Tip at x=390. Leave a flat middle for printing.
    width = 64 - 43 * (max(0, (x-310)/80, (55-x)/55) ** 2)
    lift = 30 * max(0, (x-292)/98)**2 + 9 * max(0, (48-x)/48)**2
    radius = WHEEL_DIAMETER / 2
    offset = abs(x-235)
    seat = max(0, radius-sqrt(max(0, radius**2-min(offset,60)**2)))
    taper = max(0, min(1, (80-offset)/20))
    gap = (WHEEL_WIDTH+CLEARANCE)/2
    # Collapse the guide profile vertically toward the ends.
    ys = [-width, -0.72*width, -0.69*width, -0.61*width, -0.58*width,
          0, 0.58*width, 0.61*width, 0.69*width, 0.72*width, width]
    inner = min(gap, width*0.67)
    top_y = [-width,-inner-5,-inner-2,-inner,0,inner,inner+2,inner+5,width]
    top_z = [0,0,15*taper,0,0,0,15*taper,0,0]
    return ([(x,y,lift+d) for y,d in zip(ys,[0,0,1.4,1.4,0,0,0,1.4,1.4,0,0])] +
            [(x,y,lift+5+taper*seat+h) for y,h in reversed(list(zip(top_y,top_z)))])

# Each lane follows a feature around the ski as the nose and tail narrow.
LANES = list(range(-10,11))
STRAPS = [(201,224), (246,269)]

def surface(x, lane):
    ring = section(x)
    width = ring[10][1]
    inner = ring[-4][1] * -1
    # Merge the cradle, tracking grooves, and webbing slot edges in one grid.
    positions = [0,inner,inner+2,inner+5,.58*width,.61*width,.69*width,
                 .72*width,.80*width,.88*width,width]
    # Past the cradle the guides flatten, allowing a narrower dummy grid.
    if abs(x-235)>=80:
        positions[1:4] = [.2*width,.3*width,.4*width]
    if not all(a<b for a,b in zip(positions,positions[1:])):
        raise ValueError("Wheel width exceeds the binding layout")
    y = positions[abs(lane)] * (-1 if lane<0 else 1)
    def height(points):
        for (_,a,h),(_,b,k) in zip(points,points[1:]):
            if a<=y<=b:
                return h+(k-h)*(y-a)/(b-a)
        raise ValueError(y)
    bottom = height(ring[:11])
    top = height(ring[11:][::-1])
    return (x,y,bottom),(x,y,top)

def export(name,start,end):
    def slot(x,lane):
        return 8 < abs(lane) < 9 and any(a<=x<b for a,b in STRAPS)
    write_ski(OUT/(name+'.stl'),start,end,LANES,surface,slot)

if __name__=='__main__':
    export('full-ski',0,390)
    export('tail',0,195)
    export('nose',195,390)
    export("cradle-fit-sample",175,295)
