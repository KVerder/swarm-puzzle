"""Write a closed height-field solid with optional through slots, in millimetres."""
import struct
from collections import Counter
from math import hypot
from pathlib import Path

def write_ski(path, start, end, lanes, profile, omit):
    faces = []
    boundary = {}
    def quad(a, b, c, d):
        faces.extend(((a, b, c), (a, c, d)))
    for x in range(start, end):
        for i in range(len(lanes)-1):
            if omit(x, (lanes[i]+lanes[i+1])/2):
                continue
            corners = ((x,i),(x+1,i),(x+1,i+1),(x,i+1))
            points = [profile(s, lanes[j]) for s,j in corners]
            quad(*(p[1] for p in points))
            quad(*(p[0] for p in reversed(points)))
            for a,b in zip(corners,corners[1:]+corners[:1]):
                if (b,a) in boundary:
                    del boundary[b,a]
                else:
                    boundary[a,b] = True
    for a,b in boundary:
        lo,hi = profile(a[0], lanes[a[1]])
        low,high = profile(b[0], lanes[b[1]])
        quad(lo,low,high,hi)
    edges = Counter((a,b) for t in faces for a,b in zip(t,t[1:]+t[:1]))
    assert all(v==1 and edges[b,a]==1 for (a,b),v in edges.items())
    with Path(path).open('wb') as f:
        f.write(bytes(80)+struct.pack('<I',len(faces)))
        for a,b,c in faces:
            u=[j-i for i,j in zip(a,b)]
            v=[j-i for i,j in zip(a,c)]
            n=[u[(k+1)%3]*v[(k+2)%3]-u[(k+2)%3]*v[(k+1)%3] for k in range(3)]
            f.write(struct.pack('<12fH',*(q/hypot(*n) for q in n),*a,*b,*c,0))
