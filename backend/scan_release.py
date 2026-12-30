"""Lightweight pattern check. Prints paths and categories only."""
import re,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
rules={
 'key material':r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
 'service token':r'(?:sb_secret_|AIza|github_pat_|ghp_|sk-proj-)[\w-]{24,}',
 'database password':r'postgres(?:ql)?(?:\+psycopg)?://[^\s/:]+:[a-zA-Z0-9_.%!-]{6,}@',
 'assigned secret':r'(?im)^\s*(?:SUPABASE_SERVICE_ROLE_KEY|GEMINI_API_KEY|N8N_WEBHOOK_SECRET|N8N_CALLBACK_SECRET|N8N_APPROVED_EVENTS|N8N_TEST_RECIPIENTS)[ \t]*=[ \t]*[^\s]{10,}',
 'backend setting in bundle':r'GEMINI_API_KEY|SUPABASE_SERVICE_ROLE_KEY|N8N_WEBHOOK_SECRET|N8N_CALLBACK_SECRET|N8N_APPROVED_EVENTS|N8N_TEST_RECIPIENTS|DATABASE_URL|Meridian!26-'
}
exclude={'.git','.venv','node_modules','.checkpoints','.npm-cache','.uv-cache','__pycache__','dist','.pytest_cache','.ruff_cache'}
def files():
 yield root/'n8n'/'medisync-automation.json'
 yield root/'n8n'/'medisync-cloud.json'
 for folder in [root/'backend',root/'frontend',root/'docs',root/'ml',root/'powerbi']:
    import os
    for base,dirs,items in os.walk(folder):
        dirs[:]=[d for d in dirs if d not in exclude]
        yield from (Path(base)/f for f in items)
 yield from (f for f in root.iterdir() if f.is_file())
def scan(paths,bundle=False):
 count=issues=0
 for f in paths:
    if not f.is_file() or f.suffix not in ['.py','.ts','.tsx','.js','.mjs','.md','.json','.yaml','.html','.example','.txt','.css','.sql']:continue
    data=f.read_text(encoding='utf8',errors='replace')
    count+=1
    for category,pattern in rules.items():
        if category=='backend setting in bundle' and not bundle:continue
        if re.search(pattern,data):
            print(f.name,category)
            issues+=1
 print('Scanned',count,'files. Findings',issues)
 return count>0 and not issues
ok=scan(files())
for folder in sys.argv[1:]:ok=scan(Path(folder).rglob('*'),True) and ok
sys.exit(0 if ok else 1)
