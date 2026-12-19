from pathlib import Path as P
import difflib,re,sys
folder,co,permit=sys.argv[1:]
s=P('build_low.py').read_text()
s=s.replace('low.tar',folder+'.tar').replace("P('low')",'P(folder)').replace('bab86af8','a4685c9d').replace('eq_a4685c9d','eq_bab86af8').replace("['F161_F162','F177_F178','F163_F179']","['F164_F180','F165_F166','F125_F008','F128_F023','F143']")
s=s.replace("    for n in ['production_wave.py','driver.diff']:(d/n).write_bytes((P('low_drafts')/name/n).read_bytes())",'''    cfg={k:{'WIND':tuple(range(10)),'EQ':tuple(range(10)) if i<=2 else ()} for k in pair.split('_')}
    total=sum(len(v) for c in cfg.values() for v in c.values()); original=base.read_text()
    text=re.sub('^KEYS = .*$', 'KEYS = '+repr(cfg), original,flags=re.M)
    text=text.replace('attempted!=40 or written!=40',f'attempted!={total} or written!={total}')
    if i>2:text=text.replace("loader_seen!={'WIND', 'EQ'}","loader_seen!={'WIND'}")
    (d/'production_wave.py').write_text(text)
    (d/'driver.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),text.splitlines(True),'off.py','production_wave.py')))
    assert all(k in (d/'geometry_manifest.csv').read_text() for k in cfg)
''').replace("k=='F179'",'i<=2').replace('hours=4 if i==3 else 3','hours=[6,6,5,5,3][i-1]').replace('两框架各十风','每框架十风').replace("'另加F179十震' if i==3","'各加十震' if i<=2").replace('CO-32bd9fbd #2cd09f93-', '{co} {permit}-')
exec(compile(s,'adapted','exec'))
