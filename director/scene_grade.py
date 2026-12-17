"""Build original display-referred RGB LUTs for SDR footage, before captions."""
import argparse
import math
from pathlib import Path

# saturation, contrast, exposure bias, toe, shadow hue, highlight hue
LOOKS = {
    'ward': (.78, .19, .003, .014, (-.038,.013,.033), (-.021,.005,.016)),
    'memory': (.972,.070,.047,.041, (.018,.008,-.023), (.082,.033,-.069)),
    'daylight': (.946,.175,.011,.012, (-.035,.013,.023), (.024,.007,-.016)),
    'deception': (.91,.237,-.012,.009, (-.039,.009,.041), (.037,.006,-.022)),
    'pressure': (.85,.218,-.012,.015, (-.047,.012,.040), (-.003,.003,.013)),
    'flash': (.62,.31,-.025,.012, (-.049,.009,.054), (-.041,.003,.026)),
    'screen': (.975,.06,0,.004, (-.006,.002,.006), (0,0,0)),
}


def clamp(x):
    return min(1., max(0., x))


def grade(name, r, g, b, strength=1.):
    if not 0 <= strength <= 1:
        raise ValueError('strength must be in [0,1]')
    sat, slope, lift, toe, low, high = LOOKS[name]
    # Smooth hue weight protects warm midtones, not a face detector.
    y = .2126*r+.7152*g+.0722*b
    warm = clamp((r-b)*7)*math.exp(-((g-b-.32*(r-b))/.095)**2)
    shield = warm*clamp((y-.10)*4)*clamp((.995-y)*5)
    shadows = (1-y)**2 * (.2+4.9*y)
    lights = y*y * (.12+4.55*(1-y))
    contrast = (y-.448)*slope*4*y*(1-y)
    mid = y + contrast*(1-.52*shield) + lift*4*y*(1-y)
    mid += toe*(1-y)**4 - .014*y**5
    out=[]
    for c, lo, hi in zip((r,g,b),low,high):
        offset = (lo*shadows + hi*lights)*(1-.81*shield)
        val = mid + (c-y)*(sat+(.998-sat)*shield*.83) + offset
        if val>.91:
            val=.91+.09*math.tanh((val-.91)/.09)
        if val<.031:
            val=.031+.031*math.tanh((val-.031)/.031)
        out.append(clamp(c+strength*(val-c)))
    return tuple(out)


def write_cube(dst, name, size=33, strength=1.):
    if not 2 <= size <= 65 or name not in LOOKS or not 0 <= strength <= 1:
        raise ValueError('invalid LUT size, strength or preset')
    levels=[i/(size-1) for i in range(size)]
    with Path(dst).open('w',encoding='ascii') as f:
        print(f'TITLE "LAYAR {name}"', file=f)
        print('LUT_3D_SIZE',size,file=f)
        for b in levels:
            for g in levels:
                for r in levels:
                    print('%.7f %.7f %.7f' % grade(name,r,g,b,strength),file=f)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('preset',choices=LOOKS)
    ap.add_argument('output',type=Path)
    ap.add_argument('--strength',type=float,default=1.)
    args=ap.parse_args()
    write_cube(args.output,args.preset,strength=args.strength)
