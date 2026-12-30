"""Bounded bank-1 fast path for the original editable SLOTS program."""
import hashlib
import json
from .minigame import ROUTINES, split

# Only specialise the exact rules shipped in games/slots.json. Changes to
# control flow, variables or payouts must go through the normal compiler.
RULES = 'be81bead499bf811f87ee8d4f9e947a79c03e5df964b10f455857c075766adfe'


def matches(g):
    if g.get('name') != 'slots':
        return False
    rules = {k:v for k,v in g.items() if k not in ('pictures','about','title')}
    if hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest() != RULES:
        return False
    for name in ['frame_l','frame_m','frame_r', *['sym'+str(i) for i in range(5)]]:
        pic = g.get('pictures', {}).get(name, {})
        width = 8 if name.startswith('sym') else 4
        if set(pic) != {'rows'} or len(pic['rows']) != 16 or any(
                len(row) != width or set(row) - set('#.') for row in pic['rows']):
            return False
    return True


def driver(family):
    r = ROUTINES[family]
    heart = [('CALZ',0xef), ('LDX',0x41), ('CALL',r['ADDHEART'])]
    code = [('label','MG_slots'), ('CALL','MGStart')]
    for x in range(0x80,0x83):
        code += [('LDI','B',5), ('CALL','MGRnd'), ('LDX',x), ('LD','MX','A')]
    return code + [
        ('LDX',0x83), ('LBPX',0), ('CALZ',0x40), ('CALL','MGHearts'),
        ('CALL','openReels'), ('CALL','MGWipe'), ('CALZ',0xef), ('LDX',0x57), ('LDI','MX',15),
        ('label','spin'), ('CALL','advanceReels'), ('CALZ',0x56), ('LDX',1), ('CALZ',0x3c),
        ('CALZ',0x21), ('LDX',0x57), ('FAN','B',1), ('JPZ','active'), ('LDI','MX',0),
        ('label','active'), ('LDX',0x83), ('CPI','MX',3), ('JPZ','finishSpin'),
        ('INCX',), ('CPI','MX',0), ('JPNZ','spin'), ('LDX',0x57), ('CPI','MX',0),
        ('JPZ','kick'), ('FAN','B',2), ('JPZ','spin'), ('LDI','MX',15), ('CALZ',0xbb),
        ('label','kick'), ('LDI','B',8), ('CALL','MGRnd'), ('CPI','A',7), ('JPZ','longBrake'),
        ('LDI','B',2), ('CALL','MGRnd'), ('ADDI','A',1), ('JP','setBrake'),
        ('label','longBrake'), ('LDI','A',5),
        ('label','setBrake'), ('LDX',0x84), ('LD','MX','A'), ('JP','spin'),
        ('label','openReels'), ('PUSHF',), ('DI',), ('JP','opening'),
        ('label','advanceReels'), ('PUSHF',), ('DI',), ('JP','advance'),
        ('label','finishSpin'), ('LDX',32), ('CALZ',0x3c), ('CALZ',0xef),
        ('LDX',0x57), ('LD','A','MX'), ('PUSH','A'),
        ('LDX',0x86), ('LD','A','MX'), ('CPI','A',0), ('JPZ','miss'),
        ('CPI','A',4), ('JPZ','skulls'), ('CPI','A',5), ('JPZ','doom'),
        ('CPI','A',3), ('JPZ','jackpot'), ('CPI','A',1), ('JPZ','pair'),
        *heart, ('label','pair'), *heart, ('LDY',0x83), ('JP','wonSpin'),
        ('label','jackpot'), ('LDX',0x41), ('LDI','MX',12), ('CALL',r['ADDHEART']), ('LDY',0xae),
        ('label','wonSpin'), ('CALL','WinY'), ('JP','weigh'),
        ('label','skulls'), ('CALL','Lose1'),
        ('label','miss'), ('LDY',0x9e), ('JP','lostSpin'),
        ('label','doom'), ('LDX',0x41), ('LDI','MX',0), ('LDX',0x5c), ('LDI','MX',2), ('LDY',0xbf),
        ('label','lostSpin'), ('CALL','LoseY'),
        ('label','weigh'), ('CALL','Weight'), ('POP','A'), ('CPI','A',0), ('JPZ',r['EXIT']), ('JP','MGEnd')]


def columns(rows):
    return [('LBPX',sum((pixel == '#') << i for i,pixel in enumerate(col))) for col in zip(*rows)]


def engine(pics, back):
    # Only the frame columns left uncovered by the three windows need writes.
    frame = [['.'] * 32 for _ in range(16)]
    for side,x in [('l',0),('m',8),('m',20),('r',28)]:
        for row,src in zip(frame,pics['frame_'+side]['rows']):
            row[x:x+4] = src
    code = [('label','opening'), ('LDI','A',1), ('LDXP','A')]
    for y in (0,8):
        for x,n in [(0,3),(11,1),(20,1),(29,3)]:
            code += [('LDX',16*y+2*x), *columns([row[x:x+n] for row in frame[y:y+8]])]
    code += [('JP','paintReels'),
        ('label','advance'), ('RSTD',), ('LDI','A',0), ('LDXP','A'), ('LDYP','A'),
        ('LDX',0x83), ('LD','A','MX'), ('LDY',0x80), ('LDYL','A'),
        ('label','nextReel'), ('ADDI','MY',1), ('CPI','MY',5), ('JPNZ','rotated'), ('LDI','MY',0),
        ('label','rotated'), ('INCY',), ('CPYL',3), ('JPNZ','nextReel'),
        ('LDX',0x84), ('CPI','MX',0), ('JPZ','paintReels'), ('ADDI','MX',15), ('JPNZ','paintReels'),
        ('LDX',0x83), ('ADDI','MX',1), ('CPI','MX',3), ('JPNZ','paintReels'),
        # Classify the displayed combination once. No care routines in bank 1.
        ('LDX',0x80), ('LD','A','MX'), ('LDY',0x81), ('LDX',0x82),
        ('CP','A','MY'), ('JPZ','same'), ('CP','A','MX'), ('JPZ','two'),
        ('LD','A','MY'), ('CP','A','MX'), ('JPZ','two'), ('LDI','B',0), ('JP','saveWin'),
        ('label','same'), ('CP','A','MX'), ('JPNZ','two'),
        ('LDI','B',3), ('CPI','A',0), ('JPZ','saveWin'),
        ('LDI','B',5), ('CPI','A',2), ('JPZ','saveWin'), ('LDI','B',2), ('JP','saveWin'),
        ('label','two'), ('LDI','B',4), ('CPI','A',2), ('JPZ','saveWin'), ('LDI','B',1),
        ('label','saveWin'), ('LDX',0x86), ('LD','MX','B'),
        ('label','paintReels'), ('LDI','A',0), ('LDYP','A'), ('LDI','A',1), ('LDXP','A')]
    for i in range(3):
        code += [('LDY',0x80+i), ('LDX',6+18*i), ('CALL','symbol')]
    code += [('JP',back), ('label','symbol')]
    for i in range(4):
        code += [('CPI','MY',i), ('JPZ','symbol'+str(i))]
    for i in (4,0,1,2,3):
        rows = pics['sym'+str(i)]['rows']
        code += [('label','symbol'+str(i)), *columns(rows[:8]), ('RSTC',), ('ADCXH',7),
                 *columns(rows[8:]), ('RET',)]
    return code


def place(b, g):
    for bank,code in enumerate([driver(b.family), engine(g['pictures'], b.shared['table_return'])]):
        for i,part in enumerate(split(code, f'reel{bank}_', 36 if bank else 44)):
            b.block(f'reels{bank}_{i}', part, bank=bank)
