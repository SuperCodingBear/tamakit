"""Selectable native games sharing a bank-0 driver and a bank-1 frame routine."""
from . import Module
from ..minigame import ROUTINES, split

# Standard minigame scratch RAM. These games are mutually exclusive.
MODE, STATE, SCORE, POS, WIDTH, BASE, DIR, TIMER, BAR, RESULT, SPEED, KEY = (
    0x80,0x81,0x82,0x83,0x84,0x85,0x86,0x87,0x88,0x8d,0x8e,0x8f)


GAMES = ('fish','stack','rush')


def driver(family, games):
    r = ROUTINES[family]
    entries = []
    for name in games:
        entries += [('label','MG_'+name), ('LDI','A',GAMES.index(name)), ('JP','begin')]
    return entries[:-1] + [
        ('label','begin'), ('LDX',MODE), ('LD','MX','A'), ('CALL','MGStart'),
        ('CALZ',0xef), ('LDX',0x5e), ('LDI','MX',5), ('CALL',r['CHARSTATE']),
        ('CALZ',0x40), ('CALL','MGIntro'), ('CALZ',0xef),
        ('LDX',STATE), *[('LBPX',0)]*7, ('LDX',SPEED), ('LDI','MX',5),
        ('LDX',0x57), ('LDI','MX',15),
        ('label','loop'), ('CALZ',0x21), ('LDX',KEY), ('LD','MX','B'),
        ('FAN','MX',1), ('JPNZ','Quit'), ('FAN','MX',6), ('JPZ','idle'),
        ('LDX',0x57), ('LDI','MX',15), ('CALZ',0xbb),
        ('label','idle'), ('CALZ',0xef), ('LDX',0x57), ('CPI','MX',0), ('JPZ',r['EXIT']),
        ('CALZ',0x40), ('CALL','frame'), ('CALZ',0x56), ('CALZ',0xef),
        ('LDX',RESULT), ('CPI','MX',0), ('JPNZ','finish'),
        ('LDX',SPEED), ('LD','A','MX'), ('LDX',0), ('LDXL','A'), ('CALZ',0x3c), ('JP','loop'),
        ('label','frame'), ('PUSHF',), ('DI',), ('JP','tick'),
        ('label','finish'), ('LDX',20), ('CALZ',0x3c), ('CALZ',0xef),
        ('LDX',RESULT), ('CPI','MX',1), ('JPNZ','loss'),
        ('LDX',0x41), ('CALL',r['ADDHEART']), ('LDY',0x83), ('CALL','WinY'),
        ('CALL','Weight'), ('JP','MGEnd'),
        ('label','loss'), ('LDY',0x9e), ('CALL','LoseY'), ('JP','MGEnd')]


def pixels(*cols):
    return [('LBPX', x) for x in cols]


def sprite(*rows):
    assert len(rows) == 8 and len(set(map(len,rows))) == 1
    return pixels(*(sum((row[x]=='#') << y for y,row in enumerate(rows)) for x in range(len(rows[0]))))


def engine(back, floors, catches, games):
    def dispatch(labels):
        seq = []
        for name in games[:-1]:
            seq += [('CPI','MY',GAMES.index(name)), ('JPZ',labels[GAMES.index(name)])]
        return seq + [('JP',labels[GAMES.index(games[-1])])]

    # X addresses the cleared LCD buffer, Y the variables. Never wait in bank 1.
    return [
        ('label','tick'), ('RSTD',), ('LDI','A',0), ('LDYP','A'), ('LDY',MODE),
        *dispatch(GAMES),
        ('label','failed'), ('LDY',RESULT), ('LDI','MY',2), ('JP','paint'),
        ('label','won'), ('LDY',RESULT), ('LDI','MY',1),
        ('label','paint'), ('LDY',MODE), *dispatch(('water','tower','road')),
        # Right-hand progress rail, one pixel per catch step or floor.
        ('label','rail'), ('LDY',SCORE), ('LD','B','MY'), ('LDX',0xbe), ('LBPX',0),
        ('LDX',0xbe), ('CPI','B',0), ('JPZ','done'),
        ('label','mark'), ('SCF',), ('RLC','MX'), ('INCX',), ('RLC','MX'),
        ('LDX',0xbe), ('ADDI','B',15), ('JPNZ','mark'),
        ('label','done'), ('JP',back),
        # Convert a pair-of-columns position to a screen pointer. B is the band.
        ('label','seek'), ('LD','A','MY'), ('ADD','A','A'), ('RLC','B'),
        ('ADD','A','A'), ('RLC','B'), ('LDXH','B'), ('LDXL','A'), ('RET',),
        *(stack(floors) if 'stack' in games else []), *(fish(catches) if 'fish' in games else []),
        *(rush() if 'rush' in games else [])]


def layers():
    # Four two-pixel courses. Store the last three footprints as (width, left).
    out = []
    for i, width in enumerate((WIDTH, 0x87, 0x89, 0x8b)):
        label = 'course' + str(i)
        out += [('LDY',width), ('CPI','MY',0), ('JPZ','rail'),
                ('INCY',), ('LDI','B',2), ('CALL','seek'),
                ('LDY',width), ('LD','A','MY'), ('label',label)]
        for mask in (3, 1):
            out += [('ORI','MX',mask << (2*i)), ('INCX',), ('INCX',)] if i < 2 else [
                ('INCX',), ('ORI','MX',mask << (2*i-4)), ('INCX',)]
        out += [('ADDI','A',15), ('JPNZ',label)]
    return out


def remember():
    out = []
    for src, dest in [(0x89,0x8b),(0x87,0x89),(WIDTH,0x87)]:
        out += [('LDY',src), ('LD','A','MY'), ('INCY',), ('LD','B','MY'),
                ('LDY',dest), ('LDPY','MY','A'), ('LD','MY','B')]
    return out


def stack(floors):
    # The moving slab is [POS, POS+WIDTH). Only its intersection survives.
    return [
        ('label','stack'), ('LDY',STATE), ('CPI','MY',0), ('JPNZ','moving'),
        ('LDI','MY',1), ('LDY',BASE), ('LDI','MY',5), ('LDY',WIDTH), ('LDI','MY',5),
        ('JP','tower'),
        ('label','moving'), ('CPI','MY',2), ('JPZ','land'), ('LDY',KEY), ('FAN','MY',2), ('JPNZ','drop'),
        ('FAN','MY',4), ('JPZ','glide'), ('LDY',DIR), ('XORI','MY',1),
        ('label','glide'), ('LDY',POS), ('CPI','MY',0), ('JPZ','right'),
        ('CPI','MY',10), ('JPZ','left'), ('LDY',DIR), ('CPI','MY',0), ('JPZ','right'),
        ('label','left'), ('LDY',DIR), ('LDI','MY',1), ('LDY',POS), ('ADDI','MY',15), ('JP','tower'),
        ('label','right'), ('LDY',DIR), ('LDI','MY',0), ('LDY',POS), ('ADDI','MY',1), ('JP','tower'),
        ('label','drop'), ('LDY',STATE), ('LDI','MY',2), ('JP','tower'),
        ('label','land'), ('LDI','MY',1), *remember(), ('LDY',POS), ('LD','A','MY'), ('LDY',BASE), ('CP','A','MY'), ('JPC','overleft'),
        ('LD','B','A'), ('SUB','A','MY'), ('LDY',WIDTH), ('CP','A','MY'), ('JPNC','failed'),
        ('LDY',BASE), ('LD','MY','B'), ('JP','crop'),
        ('label','overleft'), ('LD','B','MY'), ('SUB','B','A'), ('LD','A','B'),
        ('label','crop'), ('LDY',WIDTH), ('CP','A','MY'), ('JPNC','failed'),
        ('SUB','MY','A'), ('LDY',SCORE), ('ADDI','MY',1), ('CPI','MY',floors), ('JPZ','won'),
        ('FAN','MY',1), ('JPNZ','spawn'), ('LDY',SPEED), ('ADDI','MY',15),
        ('label','spawn'), ('LDY',BASE), ('CPI','MY',5), ('JPC','fromRight'),
        ('LDY',POS), ('LDI','MY',0), ('JP','tower'),
        ('label','fromRight'), ('LDY',POS), ('LDI','MY',10), ('JP','tower'),
        ('label','tower'), ('LDY',POS), ('LDI','B',0), ('CALL','seek'),
        ('LDY',WIDTH), ('LD','A','MY'),
        ('LDY',STATE), ('CPI','MY',2), ('JPNZ','slab'),
        ('label','fall'), *pixels(0xe0,0xa0), ('ADDI','A',15), ('JPNZ','fall'), ('JP','base'),
        ('label','slab'), *pixels(0x3c,0x24), ('ADDI','A',15), ('JPNZ','slab'),
        ('label','base'), *layers(),
        ('JP','rail')]


def fish(goal):
    # State 0 cast, 1 waiting, 2 strike window, 3 fighting the fish.
    return [
        ('label','fish'), ('LDY',TIMER), ('ADDI','MY',1), ('LDY',STATE),
        ('CPI','MY',3), ('JPZ','fight'), ('CPI','MY',2), ('JPZ','bite'),
        ('CPI','MY',1), ('JPZ','waiting'), ('LDY',KEY), ('FAN','MY',2), ('JPZ','water'),
        ('LDY',STATE), ('LDI','MY',1), ('LDY',0x5a), ('LD','A','MY'), ('ANDI','A',7),
        ('ADDI','A',5), ('LDY',WIDTH), ('LD','MY','A'), ('JP','water'),
        ('label','waiting'), ('LDY',KEY), ('FAN','MY',2), ('JPNZ','failed'),
        ('LDY',WIDTH), ('ADDI','MY',15), ('JPNZ','water'),
        ('LDY',STATE), ('LDI','MY',2), ('LDY',WIDTH), ('LDI','MY',5), ('JP','water'),
        ('label','bite'), ('LDY',KEY), ('FAN','MY',2), ('JPNZ','hook'),
        ('LDY',WIDTH), ('ADDI','MY',15), ('JPZ','failed'), ('JP','water'),
        ('label','hook'), ('LDY',STATE), ('LDI','MY',3), ('LDY',BAR), ('LDI','MY',5),
        ('LDY',TIMER), ('LDI','MY',0), ('JP','water'),
        ('label','fight'), ('LDY',KEY), ('FAN','MY',4), ('JPNZ','ease'),
        ('FAN','MY',2), ('JPNZ','reel'), ('LDY',TIMER), ('FAN','MY',1), ('JPNZ','water'),
        ('FAN','MY',4), ('JPZ','pull'), ('LDY',BAR), ('ADDI','MY',15), ('JPZ','failed'), ('JP','water'),
        ('label','pull'), ('LDY',BAR), ('ADDI','MY',1), ('JP','check'),
        ('label','ease'), ('LDY',BAR), ('CPI','MY',4), ('JPC','failed'), ('ADDI','MY',13), ('JP','water'),
        ('label','reel'), ('LDY',BAR), ('ADDI','MY',3), ('CPI','MY',10), ('JPNC','check'),
        ('CPI','MY',5), ('JPC','water'), ('LDY',SCORE), ('ADDI','MY',1), ('CPI','MY',goal),
        ('JPZ','won'), ('JP','water'),
        ('label','check'), ('CPI','MY',12), ('JPNC','failed'), ('JP','water'),
        ('label','water'), ('LDX',0),
        *sprite('......###','.....#..#','....#...#','...#....#','..#.....#','.#......#','##......#','#.......#'),
        ('LDY',STATE), ('CPI','MY',0), ('JPZ','ready'), ('CPI','MY',3), ('JPZ','gauge'),
        ('CPI','MY',2), ('JPNZ','swim'), ('LDX',32), *pixels(15,95,15), ('JP','swim'),
        ('label','ready'), ('LDX',36), *sprite('.......','..###..','..#..#.','..###..','..#..#.','..#..#.','..###..','.......'), ('JP','swim'),
        ('label','gauge'), ('LDX',32), ('LDY',BAR), ('LD','A','MY'),
        ('LDI','B',0), ('label','meter'), ('CP','B','A'), ('JPZ','needle'),
        ('CPI','B',5), ('JPC','edge'), ('CPI','B',10), ('JPNC','edge'),
        *pixels(0x22), ('JP','next'), ('label','edge'), *pixels(0x08), ('JP','next'),
        ('label','needle'), *pixels(0x7f), ('label','next'), ('ADDI','B',1), ('CPI','B',13), ('JPC','meter'),
        ('label','swim'), ('LDX',0x80), *pixels(1,2,2,1,1,2,0x30,0x40,0x7f,0x20),
        ('LDY',STATE), ('CPI','MY',2), ('JPNC','near'),
        ('LDY',TIMER), ('LD','A','MY'), ('FAN','A',8), ('JPZ','outbound'), ('XORI','A',15),
        ('label','outbound'), ('ANDI','A',7), ('CPI','A',5), ('JPC','offset'),
        ('LDI','A',5), ('label','offset'), ('ADDI','A',6),
        ('LDY',POS), ('LD','MY','A'), ('LDI','B',2), ('CALL','seek'), ('JP','body'),
        ('label','near'), ('LDX',0x94),
        ('label','body'), *sprite('........','..###...','.#####.#','##.#####','########','.#####.#','..###...','........'),
        ('JP','rail')]


def rush():
    # POS and BASE are the player and opening in two-column units (1,6,11).
    # Five frames per wave. Test the collision as traffic reaches the car.
    out = [
        ('label','rush'), ('LDY',STATE), ('CPI','MY',0), ('JPNZ','steer'),
        ('LDY',POS), ('LDI','MY',6), ('LDY',BASE), ('LDI','MY',6), ('JP','wave'),
        ('label','steer'), ('CPI','MY',5), ('JPZ','wave'),
        ('LDY',KEY), ('LD','A','MY'), ('LDY',POS),
        ('FAN','A',4), ('JPZ','east'), ('CPI','MY',1), ('JPZ','drive'),
        ('ADDI','MY',11), ('JP','drive'),
        ('label','east'), ('FAN','A',2), ('JPZ','drive'), ('CPI','MY',11), ('JPZ','drive'),
        ('ADDI','MY',5),
        ('label','drive'), ('LDY',STATE), ('ADDI','MY',1), ('CPI','MY',5), ('JPNZ','road'),
        ('LDY',POS), ('LD','A','MY'), ('LDY',BASE), ('CP','A','MY'), ('JPNZ','failed'),
        ('LDY',SCORE), ('ADDI','MY',1), ('CPI','MY',8), ('JPZ','won'),
        ('FAN','MY',1), ('JPNZ','road'), ('LDY',SPEED), ('ADDI','MY',15), ('JP','road'),
        # Choose one of the two other lanes using the free-running timer.
        ('label','wave'), ('LDY',STATE), ('LDI','MY',1), ('LDY',0x5a), ('LD','A','MY'),
        ('LDY',BASE), ('FAN','A',4), ('JPZ','forward'),
        ('CPI','MY',1), ('JPNZ','prev'), ('LDI','MY',11), ('JP','road'),
        ('label','prev'), ('ADDI','MY',11), ('JP','road'),
        ('label','forward'), ('CPI','MY',11), ('JPNZ','nextLane'), ('LDI','MY',1), ('JP','road'),
        ('label','nextLane'), ('ADDI','MY',5),
        ('label','road'), ('LDY',POS), ('LDI','B',2), ('CALL','seek'),
        *sprite('..##..','.####.','##..##','.####.','.####.','##..##','#.##.#','.####.'),
        ('LDY',STATE), ('FAN','MY',1), ('JPZ','lines2')]
    for j,mask in enumerate((0x33,0xcc)):
        if j: out += [('label','lines2')]
        for x in (9,19):
            for y in (0,128):
                out += [('LDX',2*x+y), ('LBPX',mask)]
        out += [('JP','traffic')]
    out += [('label','traffic'), ('LDY',BASE)]
    for i in range(3):
        out += [('CPI','MY',1+5*i), ('JPZ',f'gap{i}'), ('LDX',4+20*i),
                ('CALL','truck'), ('label',f'gap{i}')]
    out += [('JP','rail'), ('label','truck'), ('LDY',STATE), ('LD','A','MY'), ('LDY',BASE),
            ('CPI','A',1), ('JPZ','far'), ('CPI','A',2), ('JPZ','mid'),
            ('CPI','A',3), ('JPZ','close'), ('RSTC',), ('ADCXH',8),
            ('CPI','A',4), ('JPZ','far'), ('JP','close')]
    for i,label in enumerate(('far','mid','close')):
        out += [('label',label), *pixels(*(x << (2*i) for x in (5,15,11,11,15,5))), ('RET',)]
    return out


class FishStack(Module):
    title = 'FISH, STACK and RUSH'
    description = 'Shared frame loop for fishing, precision stacking and lane racing.'
    requires = ('bank1_tables','game_menu')
    params = {'floors': 6, 'catches': 5, 'games': ['fish','stack']}

    def plan(self, b, p):
        from .minigame import shared_code
        games = p['games']
        if not games or len(set(games)) != len(games) or not set(games) <= set(GAMES):
            raise ValueError('Select distinct games from fish, stack and rush')
        if any(type(p[k]) != int or not 3 <= p[k] <= 8 for k in ('floors','catches')):
            raise ValueError('Choose targets between 3 and 8')
        shared_code(b)
        for name in games:
            b.export('MG_'+name)
        for bank, code in enumerate([driver(b.family,games), engine(b.shared['table_return'], **p)]):
            for i, part in enumerate(split(code, f'arc{bank}_', 32 if bank and 'rush' in games else 54)):
                b.block(f'frame{bank}_{i}', part, bank=bank)
