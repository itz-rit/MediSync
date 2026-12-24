from pathlib import Path
import sys,sqlite3,zipfile,datetime
root=Path('.checkpoints')
root.mkdir(exist_ok=True)
file=root/(sys.argv[1]+'-'+datetime.datetime.now().strftime('%Y%m%d%H%M%S'))
with zipfile.ZipFile(file.with_suffix('.zip'),'x',zipfile.ZIP_DEFLATED) as z:
 for d in ['backend/app','backend/migrations','frontend/src','ml','docs','powerbi']:
    for f in Path(d).rglob('*'):
        if f.is_file() and f.suffix not in ['.pyc','.joblib']:z.write(f)
 for d in ['.','backend','frontend']:
    for f in Path(d).glob('*'):
        if f.is_file() and f.suffix in ['.md','.py','.mjs','.js','.json','.yaml','.example','.txt','.html','.ini']:z.write(f)
if sys.argv[1]=='01':
 with sqlite3.connect('backend/medisync_demo.db') as src,sqlite3.connect(str(file)+'.db') as dst:src.backup(dst)
with open('TASKS.md','a',encoding='utf8') as f:f.write('\n- '+sys.argv[1]+' · '+sys.argv[2]+'\n')

