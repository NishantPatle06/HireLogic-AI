import os
import glob
import json

def fix_file(path):
    with open(path, 'r') as f:
        content = f.read()
    
    # In auth.py we need to dumps the identity
    if 'auth.py' in path:
        if 'import json' not in content:
            content = "import json\n" + content
        content = content.replace("identity={'user_id'", "identity=json.dumps({'user_id'")
        content = content.replace("'ADMIN'})", "'ADMIN'}))")
        content = content.replace("'role': role})", "'role': role}))")
        
    
    # In all files, replace identity = get_jwt_identity() with identity = json.loads(get_jwt_identity())
    if 'identity = get_jwt_identity()' in content:
        if 'import json' not in content:
            content = "import json\n" + content
        content = content.replace("identity = get_jwt_identity()", "identity = json.loads(get_jwt_identity())")
        
    with open(path, 'w') as f:
        f.write(content)

for py_file in glob.glob('routes/*.py') + glob.glob('utils/*.py'):
    fix_file(py_file)
